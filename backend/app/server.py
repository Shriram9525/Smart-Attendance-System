import os
import io
import time
import json
import base64
import csv
from datetime import datetime
from typing import List, Optional, Dict

import cv2
import numpy as np
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Depends, HTTPException, status, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, Response, JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from app.db import init_db, get_db, SessionLocal, User, Teacher, Student, SessionModel, AttendanceRecord, BehaviourEvent, AuditLog, EmailLog
from app.auth import hash_password, verify_password, create_access_token, get_current_user, get_current_teacher, get_current_admin, seed_default_teacher, validate_password_policy
from app.detector import YuNetSFaceEngine, SingleSlotFrameQueue
from app.behaviour import DrowsinessDetector, PhoneDetector
from app.posture_worker import PostureWorker
from app.exam_monitor import ExamMonitor
from app import email_service
from app.email_service import load_env_file

load_env_file()

from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

app = FastAPI(
    title="Smart Attendance & Behaviour Monitoring System",
    description="Real-time live classroom camera analysis, face recognition, phone detection, and drowsiness monitoring.",
    version="1.0.0"
)

# Photo uploads directory (photos are deleted after embedding extraction for privacy)
uploads_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "uploads")
os.makedirs(uploads_dir, exist_ok=True)
# NOTE: No public static mount — photos served via authenticated API only

# CORS setup for Vite React frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Paper PDF download endpoint
PAPER_PDF_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Classroom_Behaviour_and_Attendance_Monitoring_Paper.pdf")

@app.get("/api/download/paper")
def download_paper():
    if not os.path.exists(PAPER_PDF_PATH):
        raise HTTPException(status_code=404, detail="Paper PDF not found")
    return FileResponse(
        PAPER_PDF_PATH,
        media_type="application/pdf",
        filename="Classroom_Behaviour_and_Attendance_Monitoring_Paper.pdf"
    )

# Global engine singletons
engine: Optional[YuNetSFaceEngine] = None
drowsiness_detector = DrowsinessDetector(ear_threshold=0.20, required_seconds=3.0)
phone_detector = PhoneDetector()
posture_worker = PostureWorker(posture_interval=5, required_seconds=5.0, cooldown_seconds=15.0)
exam_monitor = ExamMonitor(strictness="standard")
frame_queue = SingleSlotFrameQueue()

# Interleaved frame prediction cache to maximize speed
last_detection_results = []
last_phone_results = []
frame_counter = 0

# Track currently active session
active_session_id: Optional[int] = None


@app.on_event("startup")
def startup_event():
    global engine, active_session_id
    init_db()
    
    db = SessionLocal()
    try:
        seed_default_teacher(db)
        
        # Load YuNet & SFace Engine
        engine = YuNetSFaceEngine()
        
        # Reload student embeddings into in-memory roster cache
        students = db.query(Student).all()
        roster_data = []
        for s in students:
            roster_data.append({
                "id": s.id,
                "name": s.name,
                "usn": s.usn,
                "embedding": s.get_embedding()
            })
        engine.update_roster_cache(roster_data)

        # Check for any lingering unfinalized sessions and mark them inactive
        active_sess = db.query(SessionModel).filter(SessionModel.is_active == True).first()
        if active_sess:
            active_session_id = active_sess.id
    finally:
        db.close()


# ---------------------------------------------------------------------------
# AUTHENTICATION ENDPOINTS
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# AUTHENTICATION ENDPOINTS
# ---------------------------------------------------------------------------

@app.post("/api/auth/login")
def login(login_data: dict, db: Session = Depends(get_db)):
    username = login_data.get("username", "").strip()
    password = login_data.get("password", "").strip()

    if not username or not password:
        raise HTTPException(status_code=400, detail="Invalid username or password.")

    # 1. Check User table (Admin or Teacher)
    user = db.query(User).filter(User.username == username).first()
    if user and verify_password(password, user.password_hash):
        access_token = create_access_token(data={
            "sub": user.username,
            "role": user.role,
            "usn": user.usn
        })
        return {
            "access_token": access_token,
            "token_type": "bearer",
            "username": user.username,
            "role": user.role
        }

    # 2. Check Student table (Student USN or Name)
    student = db.query(Student).filter(
        (Student.usn == username) | (Student.name.ilike(username))
    ).first()

    if student:
        if student.password_hash:
            is_valid = verify_password(password, student.password_hash)
        else:
            is_valid = (password == "Student@12345" or password == "student123" or password == student.usn)
            if is_valid:
                # Upgrade legacy password to hashed Student@12345
                student.password_hash = hash_password("Student@12345")
                db.commit()

        if is_valid:
            access_token = create_access_token(data={
                "sub": student.name,
                "role": "student",
                "usn": student.usn,
                "student_id": student.id
            })
            return {
                "access_token": access_token,
                "token_type": "bearer",
                "username": student.name,
                "role": "student",
                "usn": student.usn
            }

    raise HTTPException(status_code=401, detail="Invalid username or password.")


@app.post("/api/auth/change-password")
def change_password(
    payload: dict,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    current_password = payload.get("current_password", "").strip()
    new_password = payload.get("new_password", "").strip()
    confirm_password = payload.get("confirm_password", "").strip()

    if not current_password or not new_password or not confirm_password:
        raise HTTPException(status_code=400, detail="All password fields are required.")

    if new_password != confirm_password:
        raise HTTPException(status_code=400, detail="New password and confirm password do not match.")

    # Validate new password policy
    is_valid, msg = validate_password_policy(new_password)
    if not is_valid:
        raise HTTPException(status_code=400, detail=msg)

    role = current_user.get("role")
    username = current_user.get("username")

    if role in ["admin", "teacher"]:
        user = db.query(User).filter(User.username == username).first()
        if not user or not verify_password(current_password, user.password_hash):
            raise HTTPException(status_code=400, detail="Current password is incorrect.")
        user.password_hash = hash_password(new_password)
        db.commit()
    elif role == "student":
        usn = current_user.get("usn")
        student = db.query(Student).filter(Student.usn == usn).first()
        if not student:
            raise HTTPException(status_code=404, detail="Student account not found.")
        if student.password_hash:
            if not verify_password(current_password, student.password_hash):
                raise HTTPException(status_code=400, detail="Current password is incorrect.")
        else:
            if current_password not in ["Student@12345", "student123", usn]:
                raise HTTPException(status_code=400, detail="Current password is incorrect.")
        student.password_hash = hash_password(new_password)
        db.commit()

    return {"message": "Password changed successfully."}


@app.post("/api/admin/reset-password")
def admin_reset_password(
    payload: dict,
    db: Session = Depends(get_db),
    current_admin: dict = Depends(get_current_admin)
):
    target_type = payload.get("target_type", "student")  # "student" | "user"
    target_id = payload.get("target_id")
    new_password = payload.get("new_password", "").strip()

    if not target_id or not new_password:
        raise HTTPException(status_code=400, detail="Target ID and new password are required.")

    is_valid, msg = validate_password_policy(new_password)
    if not is_valid:
        raise HTTPException(status_code=400, detail=msg)

    if target_type == "student":
        student = db.query(Student).filter(Student.id == target_id).first()
        if not student:
            raise HTTPException(status_code=404, detail="Student not found.")
        student.password_hash = hash_password(new_password)
        db.commit()
    else:
        user = db.query(User).filter(User.id == target_id).first()
        if not user:
            raise HTTPException(status_code=404, detail="User not found.")
        user.password_hash = hash_password(new_password)
        db.commit()

    return {"message": "Password reset successfully."}


@app.get("/api/auth/me")
def get_me(current_user: dict = Depends(get_current_user)):
    return current_user


@app.get("/api/student/dashboard")
def get_student_dashboard(
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    usn = current_user.get("usn")
    if not usn:
        # Fallback to first student if admin/teacher calls it
        first_st = db.query(Student).first()
        if first_st:
            usn = first_st.usn
        else:
            raise HTTPException(status_code=400, detail="No student enrolled yet")

    student = db.query(Student).filter(Student.usn == usn).first()
    if not student:
        raise HTTPException(status_code=404, detail=f"Student with USN '{usn}' not found")

    # Fetch all sessions
    all_sessions = db.query(SessionModel).order_by(SessionModel.start_time.desc()).all()
    total_sessions_count = len(all_sessions)

    # Fetch present attendance records for student
    present_att_records = db.query(AttendanceRecord).filter(
        AttendanceRecord.usn == usn,
        AttendanceRecord.status == "present"
    ).all()
    attended_sessions_count = len(present_att_records)
    missed_sessions_count = max(0, total_sessions_count - attended_sessions_count)

    attendance_pct = round((attended_sessions_count / max(1, total_sessions_count)) * 100.0, 1) if total_sessions_count > 0 else 100.0

    # Group sessions and attendance by subject
    subject_map = {}
    present_session_ids = {a.session_id for a in present_att_records}

    for sess in all_sessions:
        subj = sess.subject or "General Class"
        if subj not in subject_map:
            subject_map[subj] = {"subject": subj, "total_classes": 0, "attended_classes": 0}
        subject_map[subj]["total_classes"] += 1
        if sess.id in present_session_ids:
            subject_map[subj]["attended_classes"] += 1

    subject_wise_attendance = []
    for subj, data in subject_map.items():
        tot = data["total_classes"]
        att = data["attended_classes"]
        pct = round((att / max(1, tot)) * 100.0, 1)
        subject_wise_attendance.append({
            "subject": subj,
            "total_classes": tot,
            "attended_classes": att,
            "missed_classes": max(0, tot - att),
            "attendance_pct": pct
        })

    # Filter confirmed behaviour events (exclude dismissed)
    events = db.query(BehaviourEvent).filter(
        BehaviourEvent.usn == usn,
        (BehaviourEvent.status == "confirmed") | (BehaviourEvent.status == None)
    ).order_by(BehaviourEvent.timestamp.desc()).all()

    events_data = [
        {
            "id": e.id,
            "session_id": e.session_id,
            "subject": e.subject,
            "section": e.section,
            "event_type": e.event_type,
            "timestamp": e.timestamp.strftime("%Y-%m-%d %H:%M:%S") if e.timestamp else "",
            "details": e.details,
            "status": e.status or "confirmed"
        }
        for e in events
    ]

    # Full attendance history log for student across sessions
    history_data = []
    for sess in all_sessions:
        is_pres = sess.id in present_session_ids
        att_rec = next((a for a in present_att_records if a.session_id == sess.id), None)
        timestamp_str = att_rec.first_seen_at.strftime("%Y-%m-%d %H:%M:%S") if (att_rec and att_rec.first_seen_at) else (sess.start_time.strftime("%Y-%m-%d %H:%M:%S") if sess.start_time else "")

        history_data.append({
            "id": att_rec.id if att_rec else f"absent-{sess.id}",
            "session_id": sess.id,
            "session_name": sess.session_name,
            "subject": sess.subject or "General Class",
            "section": sess.section or "CSE-A",
            "date": sess.start_time.strftime("%Y-%m-%d") if sess.start_time else "",
            "time": sess.start_time.strftime("%I:%M %p") if sess.start_time else "",
            "first_seen_at": timestamp_str,
            "status": "Present" if is_pres else "Absent"
        })

    return {
        "student": {
            "id": student.id,
            "name": student.name,
            "usn": student.usn,
            "photo_path": student.photo_path
        },
        "stats": {
            "total_sessions": total_sessions_count,
            "attended_sessions": attended_sessions_count,
            "missed_sessions": missed_sessions_count,
            "attendance_pct": attendance_pct,
            "warning_count": len(events_data)
        },
        "subject_wise": subject_wise_attendance,
        "warnings": events_data,
        "history": history_data
    }


# ---------------------------------------------------------------------------
# STUDENT MANAGEMENT & ENROLLMENT ENDPOINTS
# ---------------------------------------------------------------------------

@app.get("/api/students")
def list_students(db: Session = Depends(get_db), current_teacher: Teacher = Depends(get_current_teacher)):
    students = db.query(Student).order_by(Student.name.asc()).all()
    return [
        {
            "id": s.id,
            "name": s.name,
            "usn": s.usn,
            "photo_path": s.photo_path,
            "student_email": s.student_email,
            "parent_email": s.parent_email,
            "created_at": s.created_at.isoformat() if s.created_at else None
        }
        for s in students
    ]


@app.put("/api/students/{student_id}/contact")
def update_student_contact(
    student_id: int,
    payload: dict,
    db: Session = Depends(get_db),
    current_teacher: Teacher = Depends(get_current_teacher)
):
    """Update a student's own & parent/guardian email addresses used for
    automated attendance & behaviour report delivery."""
    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    def _clean_email(val):
        if val is None:
            return None
        val = str(val).strip()
        return val or None

    if "student_email" in payload:
        val = _clean_email(payload.get("student_email"))
        if val and "@" not in val:
            raise HTTPException(status_code=400, detail="Invalid student email address")
        student.student_email = val
    if "parent_email" in payload:
        val = _clean_email(payload.get("parent_email"))
        if val and "@" not in val:
            raise HTTPException(status_code=400, detail="Invalid parent/guardian email address")
        student.parent_email = val

    db.commit()
    db.refresh(student)
    return {
        "message": "Contact details updated",
        "student": {
            "id": student.id,
            "name": student.name,
            "usn": student.usn,
            "student_email": student.student_email,
            "parent_email": student.parent_email
        }
    }


@app.post("/api/students/enroll")
async def enroll_student(
    name: str = Form(...),
    usn: str = Form(...),
    password: Optional[str] = Form(None),
    student_email: Optional[str] = Form(None),
    parent_email: Optional[str] = Form(None),
    photo: Optional[UploadFile] = File(None),
    photo_base64: Optional[str] = Form(None),
    db: Session = Depends(get_db),
    current_teacher: Teacher = Depends(get_current_teacher)
):
    global engine
    
    existing = db.query(Student).filter(Student.usn == usn.strip()).first()
    if existing:
        raise HTTPException(status_code=400, detail=f"Student with USN '{usn}' is already enrolled.")

    student_email = student_email.strip() if student_email else None
    parent_email = parent_email.strip() if parent_email else None
    if student_email and "@" not in student_email:
        raise HTTPException(status_code=400, detail="Invalid student email address")
    if parent_email and "@" not in parent_email:
        raise HTTPException(status_code=400, detail="Invalid parent/guardian email address")

    if password and password.strip():
        is_valid, pwd_msg = validate_password_policy(password.strip())
        if not is_valid:
            raise HTTPException(status_code=400, detail=pwd_msg)
        final_password_hash = hash_password(password.strip())
    else:
        final_password_hash = hash_password("Student@12345")

    image_bytes = None
    if photo:
        image_bytes = await photo.read()
    elif photo_base64:
        if "," in photo_base64:
            photo_base64 = photo_base64.split(",")[1]
        image_bytes = base64.b64decode(photo_base64)

    if not image_bytes:
        raise HTTPException(status_code=400, detail="Photo is required for enrollment")

    np_arr = np.frombuffer(image_bytes, np.uint8)
    image_bgr = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)

    if image_bgr is None:
        raise HTTPException(status_code=400, detail="Invalid image format")

    success, embedding, msg, bbox = engine.extract_embedding_from_photo(image_bgr)
    if not success:
        raise HTTPException(status_code=400, detail=msg)

    # Save photo temporarily for thumbnail generation, then delete for privacy
    uploads_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "uploads")
    os.makedirs(uploads_dir, exist_ok=True)
    filename = f"{usn.strip().replace(' ', '_')}_{int(time.time())}.jpg"
    photo_path = os.path.join(uploads_dir, filename)

    # Generate a small 80x80 thumbnail for UI display (keeps ~3KB vs full photo)
    thumb_h = 80
    aspect = image_bgr.shape[1] / image_bgr.shape[0]
    thumb_w = int(thumb_h * aspect)
    thumbnail = cv2.resize(image_bgr, (thumb_w, thumb_h), interpolation=cv2.INTER_AREA)
    _, thumb_buf = cv2.imencode('.jpg', thumbnail, [cv2.IMWRITE_JPEG_QUALITY, 60])
    thumb_b64 = f"data:image/jpeg;base64,{base64.b64encode(thumb_buf).decode('ascii')}"

    # Do NOT save the full-resolution photo to disk — only the thumbnail is kept in DB
    new_student = Student(
        name=name.strip(),
        usn=usn.strip(),
        password_hash=final_password_hash,
        photo_path=thumb_b64,  # Tiny inline thumbnail, no file on disk
        student_email=student_email,
        parent_email=parent_email
    )
    new_student.set_embedding(embedding)  # AES-256 encrypted at rest
    db.add(new_student)
    db.commit()
    db.refresh(new_student)

    # Reload in-memory roster cache
    students = db.query(Student).all()
    roster_data = [{"id": s.id, "name": s.name, "usn": s.usn, "embedding": s.get_embedding()} for s in students]
    engine.update_roster_cache(roster_data)

    return {
        "message": "Student enrolled securely (photo not stored on disk)",
        "student": {
            "id": new_student.id,
            "name": new_student.name,
            "usn": new_student.usn,
            "photo_path": new_student.photo_path,
            "student_email": new_student.student_email,
            "parent_email": new_student.parent_email
        }
    }


@app.delete("/api/students/{student_id}")
def delete_student(student_id: int, db: Session = Depends(get_db), current_teacher: Teacher = Depends(get_current_teacher)):
    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    db.delete(student)
    db.commit()

    # Refresh roster cache
    students = db.query(Student).all()
    roster_data = [{"id": s.id, "name": s.name, "usn": s.usn, "embedding": s.get_embedding()} for s in students]
    engine.update_roster_cache(roster_data)

    return {"message": "Student deleted successfully"}


# ---------------------------------------------------------------------------
# SESSION MANAGEMENT & MANUAL OVERRIDE ENDPOINTS
# ---------------------------------------------------------------------------

@app.get("/api/sessions/options")
def get_session_options():
    return {
        "subjects": [
            "Machine Learning",
            "Computer Networks",
            "DBMS",
            "Software Engineering",
            "Data Structures & Algorithms"
        ],
        "sections": [
            "CSE-A",
            "CSE-B",
            "CSE-C",
            "ISE-A",
            "ECE-A"
        ],
        "session_types": [
            "Regular Class",
            "Lab Session",
            "Revision Class",
            "Tutorial",
            "Exam / Test"
        ]
    }


@app.get("/api/sessions/active")
def get_active_session(db: Session = Depends(get_db)):
    global active_session_id
    sess = None
    if active_session_id:
        sess = db.query(SessionModel).filter(SessionModel.id == active_session_id, SessionModel.is_active == True).first()
    if not sess:
        sess = db.query(SessionModel).filter(SessionModel.is_active == True).order_by(SessionModel.start_time.desc()).first()

    if not sess:
        return {"active": False, "session": None}

    present_count = db.query(AttendanceRecord).filter(AttendanceRecord.session_id == sess.id, AttendanceRecord.status == "present").count()
    alert_count = db.query(BehaviourEvent).filter(BehaviourEvent.session_id == sess.id, (BehaviourEvent.status == "confirmed") | (BehaviourEvent.status == None)).count()

    return {
        "active": True,
        "session": {
            "id": sess.id,
            "session_name": sess.session_name,
            "subject": sess.subject,
            "section": sess.section,
            "session_type": sess.session_type,
            "teacher_username": sess.teacher_username,
            "start_time": sess.start_time.isoformat() if sess.start_time else None,
            "total_enrolled": sess.total_enrolled,
            "present_count": present_count,
            "alert_count": alert_count
        }
    }


@app.post("/api/sessions/start")
def start_session(payload: dict, db: Session = Depends(get_db), current_teacher: Teacher = Depends(get_current_teacher)):
    global active_session_id
    
    subject = payload.get("subject", "").strip()
    section = payload.get("section", "").strip()
    session_type = payload.get("session_type", "Regular Class").strip()
    session_name = payload.get("session_name", "").strip()

    if not subject or not section:
        raise HTTPException(status_code=400, detail="Subject and Section selection are required to start class.")

    if not session_name:
        session_name = f"{subject} - {section} ({datetime.now().strftime('%b %d, %H:%M')})"

    # End any existing active session first
    existing = db.query(SessionModel).filter(SessionModel.is_active == True).all()
    for s in existing:
        s.is_active = False
        s.end_time = datetime.utcnow()

    total_enrolled = db.query(Student).count()

    is_exam = bool(payload.get("is_exam_mode", False) or session_type.lower() == "exam mode" or "exam" in session_type.lower())

    new_session = SessionModel(
        session_name=session_name,
        subject=subject,
        section=section,
        session_type="Exam Mode" if is_exam else session_type,
        teacher_username=current_teacher.get("username", "teacher"),
        start_time=datetime.utcnow(),
        is_active=True,
        total_enrolled=total_enrolled,
        present_count=0,
        alert_count=0,
        is_exam_mode=is_exam,
        exam_code=payload.get("exam_code", f"EXAM-{subject[:4].upper()}"),
        exam_strictness=payload.get("strictness", "standard"),
        room_number=payload.get("room_number", section)
    )
    db.add(new_session)
    db.commit()
    db.refresh(new_session)

    active_session_id = new_session.id
    return {
        "message": "Class session started",
        "session": {
            "id": new_session.id,
            "session_name": new_session.session_name,
            "subject": new_session.subject,
            "section": new_session.section,
            "session_type": new_session.session_type,
            "teacher_username": new_session.teacher_username,
            "start_time": new_session.start_time.isoformat(),
            "total_enrolled": new_session.total_enrolled
        }
    }


@app.post("/api/sessions/end")
def end_session(db: Session = Depends(get_db), current_teacher: Teacher = Depends(get_current_teacher)):
    global active_session_id
    
    if not active_session_id:
        active_sess = db.query(SessionModel).filter(SessionModel.is_active == True).first()
        if active_sess:
            active_session_id = active_sess.id

    if not active_session_id:
        raise HTTPException(status_code=400, detail="No active class session to end")

    session_obj = db.query(SessionModel).filter(SessionModel.id == active_session_id).first()
    summary_data = {
        "attendance_pct": 0.0,
        "phone_free_pct": 100.0,
        "overall_engagement": 0.0
    }

    if session_obj:
        session_obj.is_active = False
        session_obj.end_time = datetime.utcnow()
        
        # Calculate final attendance & alert statistics (only confirmed & present)
        present_count = db.query(AttendanceRecord).filter(
            AttendanceRecord.session_id == session_obj.id,
            AttendanceRecord.status == "present"
        ).count()
        alert_count = db.query(BehaviourEvent).filter(
            BehaviourEvent.session_id == session_obj.id,
            (BehaviourEvent.status == "confirmed") | (BehaviourEvent.status == None)
        ).count()
        
        total_enrolled = session_obj.total_enrolled or db.query(Student).count()
        attendance_pct = round((present_count / max(1, total_enrolled)) * 100.0, 1)

        # Count unique students with confirmed phone alerts in current session
        phone_alert_events = db.query(BehaviourEvent).filter(
            BehaviourEvent.session_id == session_obj.id,
            BehaviourEvent.event_type == "phone_usage",
            (BehaviourEvent.status == "confirmed") | (BehaviourEvent.status == None)
        ).all()
        phone_alert_usns = {e.usn for e in phone_alert_events if e.usn}

        monitored_count = present_count if present_count > 0 else max(1, total_enrolled)
        phone_free_count = max(0, monitored_count - len(phone_alert_usns))
        phone_free_pct = round((phone_free_count / max(1, monitored_count)) * 100.0, 1)

        overall_engagement = round((attendance_pct + phone_free_pct) / 2.0, 1)

        session_obj.present_count = present_count
        session_obj.alert_count = alert_count
        session_obj.attendance_pct = attendance_pct
        session_obj.phone_free_pct = phone_free_pct
        session_obj.engagement_score = overall_engagement

        # Generate comprehensive post-class pedagogical analysis
        teaching_analysis = None
        try:
            from app.teaching_analytics import generate_teaching_analysis
            teaching_analysis = generate_teaching_analysis(session_obj, db)
            session_obj.teaching_analysis_json = json.dumps(teaching_analysis)
        except Exception as e:
            print(f"[X] Error generating teaching analysis: {e}")

        db.commit()

        summary_data = {
            "attendance_pct": attendance_pct,
            "phone_free_pct": phone_free_pct,
            "overall_engagement": overall_engagement,
            "teaching_analysis": teaching_analysis
        }

    finished_id = active_session_id
    active_session_id = None

    return {
        "message": "Class session ended successfully",
        "session_id": finished_id,
        "summary": summary_data,
        "teaching_analysis": teaching_analysis
    }


@app.get("/api/sessions/{session_id}/teaching-analysis")
def get_teaching_analysis_endpoint(
    session_id: int,
    db: Session = Depends(get_db),
    current_teacher: Teacher = Depends(get_current_teacher)
):
    """
    Returns AI post-class pedagogical analysis & teaching improvement feedback for a session.
    """
    session_obj = db.query(SessionModel).filter(SessionModel.id == session_id).first()
    if not session_obj:
        raise HTTPException(status_code=404, detail="Session not found")

    if session_obj.teaching_analysis_json:
        try:
            return json.loads(session_obj.teaching_analysis_json)
        except Exception:
            pass

    from app.teaching_analytics import generate_teaching_analysis
    analysis = generate_teaching_analysis(session_obj, db)
    session_obj.teaching_analysis_json = json.dumps(analysis)
    db.commit()
    return analysis


# ---------------------------------------------------------------------------
# EXAM PROCTORING & MALPRACTICE MONITORING ENDPOINTS
# ---------------------------------------------------------------------------

@app.get("/api/exam/sessions/active")
def get_active_exam_session(db: Session = Depends(get_db)):
    global active_session_id
    sess = None
    if active_session_id:
        sess = db.query(SessionModel).filter(SessionModel.id == active_session_id, SessionModel.is_active == True, SessionModel.is_exam_mode == True).first()
    if not sess:
        sess = db.query(SessionModel).filter(SessionModel.is_active == True, SessionModel.is_exam_mode == True).order_by(SessionModel.start_time.desc()).first()

    if not sess:
        return {"active": False, "session": None}

    present_count = db.query(AttendanceRecord).filter(AttendanceRecord.session_id == sess.id, AttendanceRecord.status == "present").count()
    incidents = db.query(BehaviourEvent).filter(BehaviourEvent.session_id == sess.id).all()
    crit_count = len([e for e in incidents if e.severity == "critical" and e.status != "dismissed"])
    warn_count = len([e for e in incidents if e.severity == "warning" and e.status != "dismissed"])
    integrity_score = max(0.0, round(100.0 - (crit_count * 5.0 + warn_count * 2.0), 1))

    return {
        "active": True,
        "session": {
            "id": sess.id,
            "session_name": sess.session_name,
            "subject": sess.subject,
            "section": sess.section,
            "exam_code": sess.exam_code or "EXAM-101",
            "room_number": sess.room_number or "Hall-1",
            "exam_strictness": sess.exam_strictness or "standard",
            "teacher_username": sess.teacher_username,
            "start_time": sess.start_time.isoformat() if sess.start_time else None,
            "total_enrolled": sess.total_enrolled,
            "present_count": present_count,
            "alert_count": len(incidents),
            "exam_incidents_count": len(incidents),
            "integrity_score": integrity_score,
            "critical_count": crit_count,
            "warning_count": warn_count
        }
    }


@app.post("/api/exam/sessions/start")
def start_exam_session(payload: dict, db: Session = Depends(get_db), current_teacher: Teacher = Depends(get_current_teacher)):
    global active_session_id, exam_monitor
    
    subject = payload.get("subject", "").strip() or "Computer Science Examination"
    section = payload.get("section", "").strip() or "Exam Hall A"
    exam_code = payload.get("exam_code", "").strip() or f"EXAM-{datetime.now().strftime('%y%m%d')}"
    room_number = payload.get("room_number", "").strip() or "Hall-1"
    strictness = payload.get("strictness", "standard").strip().lower()
    if strictness not in ["lenient", "standard", "strict"]:
        strictness = "standard"
    exam_monitor.set_strictness(strictness)
    exam_monitor.reset_session()

    session_name = payload.get("session_name", "").strip()
    if not session_name:
        session_name = f"Exam: {subject} [{exam_code}] ({datetime.now().strftime('%b %d, %H:%M')})"

    # End any existing active session
    existing = db.query(SessionModel).filter(SessionModel.is_active == True).all()
    for s in existing:
        s.is_active = False
        s.end_time = datetime.utcnow()

    total_enrolled = db.query(Student).count()

    new_session = SessionModel(
        session_name=session_name,
        subject=subject,
        section=section,
        session_type="Exam",
        is_exam_mode=True,
        exam_code=exam_code,
        room_number=room_number,
        exam_strictness=strictness,
        teacher_username=current_teacher.get("username", "proctor"),
        start_time=datetime.utcnow(),
        is_active=True,
        total_enrolled=total_enrolled,
        present_count=0,
        alert_count=0,
        exam_incidents_count=0,
        integrity_score=100.0
    )
    db.add(new_session)
    db.commit()
    db.refresh(new_session)

    active_session_id = new_session.id
    return {
        "message": "Exam proctoring session started successfully",
        "session": {
            "id": new_session.id,
            "session_name": new_session.session_name,
            "subject": new_session.subject,
            "section": new_session.section,
            "exam_code": new_session.exam_code,
            "room_number": new_session.room_number,
            "exam_strictness": new_session.exam_strictness,
            "start_time": new_session.start_time.isoformat(),
            "total_enrolled": new_session.total_enrolled,
            "integrity_score": 100.0
        }
    }


@app.post("/api/exam/sessions/end")
def end_exam_session(db: Session = Depends(get_db), current_teacher: Teacher = Depends(get_current_teacher)):
    global active_session_id
    
    sess = None
    if active_session_id:
        sess = db.query(SessionModel).filter(SessionModel.id == active_session_id).first()
    if not sess:
        sess = db.query(SessionModel).filter(SessionModel.is_active == True, SessionModel.is_exam_mode == True).first()

    if not sess:
        raise HTTPException(status_code=400, detail="No active exam session to end")

    sess.is_active = False
    sess.end_time = datetime.utcnow()

    incidents = db.query(BehaviourEvent).filter(BehaviourEvent.session_id == sess.id).all()
    crit_count = len([e for e in incidents if e.severity == "critical" and e.status != "dismissed"])
    warn_count = len([e for e in incidents if e.severity == "warning" and e.status != "dismissed"])
    final_integrity = max(0.0, round(100.0 - (crit_count * 5.0 + warn_count * 2.0), 1))
    sess.integrity_score = final_integrity
    sess.exam_incidents_count = len(incidents)

    total_enrolled = sess.total_enrolled or db.query(Student).count()
    present_count = db.query(AttendanceRecord).filter(AttendanceRecord.session_id == sess.id, AttendanceRecord.status == "present").count()
    attendance_pct = round((present_count / max(1, total_enrolled)) * 100.0, 1)
    sess.attendance_pct = attendance_pct
    sess.present_count = present_count

    db.commit()

    finished_id = sess.id
    active_session_id = None

    return {
        "message": "Exam session concluded successfully",
        "session_id": finished_id,
        "summary": {
            "total_enrolled": total_enrolled,
            "present_count": present_count,
            "attendance_pct": attendance_pct,
            "integrity_score": final_integrity,
            "total_incidents": len(incidents),
            "critical_violations": crit_count,
            "suspicious_warnings": warn_count
        }
    }


@app.get("/api/exam/sessions/{session_id}/incidents")
def get_exam_incidents(session_id: int, db: Session = Depends(get_db), current_teacher: Teacher = Depends(get_current_teacher)):
    sess = db.query(SessionModel).filter(SessionModel.id == session_id).first()
    if not sess:
        raise HTTPException(status_code=404, detail="Exam session not found")

    events = db.query(BehaviourEvent).filter(BehaviourEvent.session_id == session_id).order_by(BehaviourEvent.timestamp.desc()).all()
    
    return [
        {
            "id": e.id,
            "session_id": e.session_id,
            "student_id": e.student_id,
            "usn": e.usn,
            "student_name": e.student_name,
            "event_type": e.event_type,
            "severity": e.severity or "warning",
            "yaw": e.yaw,
            "pitch": e.pitch,
            "roll": e.roll,
            "duration": e.duration,
            "details": e.details,
            "status": e.status or "confirmed",
            "timestamp": e.timestamp.strftime("%H:%M:%S") if e.timestamp else ""
        }
        for e in events
    ]


@app.put("/api/exam/incidents/{incident_id}/action")
def update_incident_action(incident_id: int, payload: dict, db: Session = Depends(get_db), current_teacher: Teacher = Depends(get_current_teacher)):
    evt = db.query(BehaviourEvent).filter(BehaviourEvent.id == incident_id).first()
    if not evt:
        raise HTTPException(status_code=404, detail="Incident not found")

    action = payload.get("action", "confirmed")  # "confirmed" | "dismissed" | "warning_issued"
    evt.status = action
    if payload.get("details"):
        evt.details = payload.get("details")

    # Recalculate session integrity score
    sess = db.query(SessionModel).filter(SessionModel.id == evt.session_id).first()
    if sess:
        incidents = db.query(BehaviourEvent).filter(BehaviourEvent.session_id == sess.id).all()
        crit_count = len([e for e in incidents if e.severity == "critical" and e.status != "dismissed"])
        warn_count = len([e for e in incidents if e.severity == "warning" and e.status != "dismissed"])
        sess.integrity_score = max(0.0, round(100.0 - (crit_count * 5.0 + warn_count * 2.0), 1))

    db.commit()
    db.refresh(evt)
    return {"message": "Incident updated", "id": evt.id, "status": evt.status}


@app.post("/api/exam/strictness")
def set_exam_strictness(payload: dict, current_teacher: Teacher = Depends(get_current_teacher)):
    strictness = payload.get("strictness", "standard").strip().lower()
    exam_monitor.set_strictness(strictness)
    return {"message": f"Strictness updated to {strictness}", "strictness": exam_monitor.strictness}


@app.get("/api/exam/sessions/{session_id}/report/pdf")
def export_exam_pdf(session_id: int, db: Session = Depends(get_db)):
    sess = db.query(SessionModel).filter(SessionModel.id == session_id).first()
    if not sess:
        raise HTTPException(status_code=404, detail="Exam session not found")

    attendance = db.query(AttendanceRecord).filter(AttendanceRecord.session_id == session_id).all()
    incidents = db.query(BehaviourEvent).filter(BehaviourEvent.session_id == session_id).order_by(BehaviourEvent.timestamp.asc()).all()
    students = db.query(Student).all()

    att_map = {a.student_id: a.status for a in attendance if a.student_id}
    present_count = len([st for st in students if att_map.get(st.id) == "present"])

    crit_incidents = [e for e in incidents if e.severity == "critical" and e.status != "dismissed"]
    warn_incidents = [e for e in incidents if e.severity == "warning" and e.status != "dismissed"]
    integrity_score = max(0.0, round(100.0 - (len(crit_incidents) * 5.0 + len(warn_incidents) * 2.0), 1))

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle('ExamTitle', parent=styles['Heading1'], fontSize=18, textColor=colors.HexColor('#4338CA'), spaceAfter=8)
    sub_style = ParagraphStyle('ExamSub', parent=styles['Normal'], fontSize=9.5, textColor=colors.HexColor('#475569'), spaceAfter=14)
    h2_style = ParagraphStyle('ExamH2', parent=styles['Heading2'], fontSize=12, textColor=colors.HexColor('#1E1B4B'), spaceBefore=10, spaceAfter=6)

    elements = []

    # Title
    elements.append(Paragraph(f"OFFICIAL EXAM PROCTORING AUDIT REPORT", title_style))
    start_str = sess.start_time.strftime('%Y-%m-%d %H:%M:%S') if sess.start_time else 'N/A'
    end_str = sess.end_time.strftime('%Y-%m-%d %H:%M:%S') if sess.end_time else 'In Progress'

    meta_html = f"<b>Exam Code:</b> {sess.exam_code or 'EXAM-101'} &nbsp;&nbsp;|&nbsp;&nbsp; <b>Subject:</b> {sess.subject} &nbsp;&nbsp;|&nbsp;&nbsp; <b>Section/Hall:</b> {sess.section} ({sess.room_number or 'Hall-1'})<br/>" \
                f"<b>Proctor:</b> {sess.teacher_username or 'Chief Proctor'} &nbsp;&nbsp;|&nbsp;&nbsp; <b>Strictness Preset:</b> {str(sess.exam_strictness or 'standard').upper()}<br/>" \
                f"<b>Period:</b> {start_str} to {end_str}"
    elements.append(Paragraph(meta_html, sub_style))

    # Executive Integrity Scorecard Table
    scorecard_data = [
        ["Overall Integrity Score", "Examinees Present", "Suspicious Flags", "Critical Violations", "Integrity Rating"],
        [
            f"{integrity_score}%",
            f"{present_count} / {len(students)}",
            f"{len(warn_incidents)}",
            f"{len(crit_incidents)}",
            "HIGH INTEGRITY" if integrity_score >= 85 else ("MODERATE RISK" if integrity_score >= 70 else "CRITICAL BREACH")
        ]
    ]
    sc_table = Table(scorecard_data, colWidths=[115, 105, 105, 105, 110])
    sc_color = colors.HexColor('#10B981') if integrity_score >= 85 else (colors.HexColor('#F59E0B') if integrity_score >= 70 else colors.HexColor('#EF4444'))
    sc_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#1E1B4B')),
        ('TEXTCOLOR', (0,0), (-1,0), colors.white),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('BACKGROUND', (0,1), (-1,1), colors.HexColor('#EEF2FF')),
        ('TEXTCOLOR', (0,1), (0,1), sc_color),
        ('FONTNAME', (0,1), (-1,1), 'Helvetica-Bold'),
        ('FONTSIZE', (0,1), (-1,1), 11),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#CBD5E1')),
        ('TOPPADDING', (0,0), (-1,-1), 6),
        ('BOTTOMPADDING', (0,0), (-1,-1), 6),
    ]))
    elements.append(sc_table)
    elements.append(Spacer(1, 14))

    # Examinee Roster & Violation Count Table
    elements.append(Paragraph("Examinee Attendance & Malpractice Summary", h2_style))
    st_table_data = [["#", "USN", "Examinee Name", "Attendance", "Incidents", "Exam Status"]]
    for idx, st in enumerate(students, 1):
        st_incidents = [e for e in incidents if e.student_id == st.id or e.usn == st.usn]
        is_pres = att_map.get(st.id) == "present"
        st_status = "CLEAN" if len(st_incidents) == 0 else (f"{len(st_incidents)} FLAG(S)")
        st_table_data.append([
            str(idx),
            st.usn,
            st.name,
            "PRESENT" if is_pres else "ABSENT",
            str(len(st_incidents)),
            st_status
        ])

    st_table = Table(st_table_data, colWidths=[25, 95, 180, 75, 75, 90])
    st_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#4338CA')),
        ('TEXTCOLOR', (0,0), (-1,0), colors.white),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#CBD5E1')),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#F8FAFC')]),
        ('ALIGN', (3,0), (-1,-1), 'CENTER'),
    ]))
    elements.append(st_table)
    elements.append(Spacer(1, 14))

    # Detailed Malpractice Incident Log
    elements.append(Paragraph("Timestamped Proctoring Malpractice Incident Log", h2_style))
    if incidents:
        inc_data = [["Time", "USN", "Student", "Violation Type", "Details", "Severity", "Review"]]
        for inc in incidents:
            t_str = inc.timestamp.strftime('%H:%M:%S') if inc.timestamp else 'N/A'
            v_type = inc.event_type.replace("exam_", "").replace("_", " ").upper()
            inc_data.append([
                t_str,
                inc.usn,
                inc.student_name,
                v_type,
                inc.details or f"Yaw: {inc.yaw}°, Pitch: {inc.pitch}°",
                inc.severity.upper() if inc.severity else "WARN",
                inc.status.upper() if inc.status else "CONFIRMED"
            ])

        inc_table = Table(inc_data, colWidths=[55, 75, 110, 100, 110, 45, 45])
        inc_table.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#991B1B')),
            ('TEXTCOLOR', (0,0), (-1,0), colors.white),
            ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
            ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#CBD5E1')),
            ('ALIGN', (0,0), (0,-1), 'CENTER'),
            ('ALIGN', (5,0), (-1,-1), 'CENTER'),
            ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#FFF1F2')]),
        ]))
        elements.append(inc_table)
    else:
        elements.append(Paragraph("No suspicious head turns or malpractice incidents detected during this exam session.", sub_style))

    doc.build(elements)
    buffer.seek(0)
    filename = f"Exam_Report_{sess.exam_code or 'Audit'}_{sess.id}.pdf"
    return StreamingResponse(buffer, media_type="application/pdf", headers={"Content-Disposition": f"attachment; filename={filename}"})


@app.get("/api/exam/sessions/{session_id}/report/csv")
def export_exam_csv(session_id: int, db: Session = Depends(get_db)):
    sess = db.query(SessionModel).filter(SessionModel.id == session_id).first()
    if not sess:
        raise HTTPException(status_code=404, detail="Exam session not found")

    incidents = db.query(BehaviourEvent).filter(BehaviourEvent.session_id == session_id).order_by(BehaviourEvent.timestamp.asc()).all()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Incident ID", "Session ID", "Exam Code", "Subject", "Timestamp",
        "USN", "Student Name", "Violation Type", "Severity",
        "Yaw Angle (Deg)", "Pitch Angle (Deg)", "Duration (s)", "Details", "Review Status"
    ])

    for inc in incidents:
        t_str = inc.timestamp.strftime('%Y-%m-%d %H:%M:%S') if inc.timestamp else ''
        writer.writerow([
            inc.id, inc.session_id, sess.exam_code or '', sess.subject, t_str,
            inc.usn, inc.student_name, inc.event_type, inc.severity or 'warning',
            inc.yaw or 0.0, inc.pitch or 0.0, inc.duration or 0.0, inc.details or '', inc.status or 'confirmed'
        ])

    output.seek(0)
    filename = f"Exam_Incidents_{sess.exam_code or 'Audit'}_{sess.id}.csv"
    return Response(
        content=output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )


@app.get("/api/sessions")
def list_sessions(
    subject: Optional[str] = None,
    section: Optional[str] = None,
    teacher: Optional[str] = None,
    date: Optional[str] = None,
    db: Session = Depends(get_db),
    current_teacher: Teacher = Depends(get_current_teacher)
):
    query = db.query(SessionModel)
    
    if subject and subject.strip():
        query = query.filter(SessionModel.subject == subject.strip())
    if section and section.strip():
        query = query.filter(SessionModel.section == section.strip())
    if teacher and teacher.strip():
        query = query.filter(SessionModel.teacher_username == teacher.strip())

    sessions = query.order_by(SessionModel.start_time.desc()).all()
    
    # Optional date string filtering (YYYY-MM-DD)
    if date and date.strip():
        sessions = [s for s in sessions if s.start_time and s.start_time.strftime('%Y-%m-%d') == date.strip()]

    res = []
    for s in sessions:
        pres_count = db.query(AttendanceRecord).filter(AttendanceRecord.session_id == s.id, AttendanceRecord.status == "present").count()
        al_count = db.query(BehaviourEvent).filter(BehaviourEvent.session_id == s.id, (BehaviourEvent.status == "confirmed") | (BehaviourEvent.status == None)).count()
        
        attentiveness_score = None
        if s.teaching_analysis_json:
            try:
                att_data = json.loads(s.teaching_analysis_json)
                attentiveness_score = att_data.get("attentiveness_score")
            except Exception:
                pass
        if attentiveness_score is None:
            attentiveness_score = s.engagement_score

        res.append({
            "id": s.id,
            "session_name": s.session_name,
            "subject": s.subject,
            "section": s.section or "CSE-A",
            "session_type": s.session_type or "Regular Class",
            "teacher_username": s.teacher_username or "teacher",
            "start_time": s.start_time.isoformat() if s.start_time else None,
            "end_time": s.end_time.isoformat() if s.end_time else None,
            "is_active": s.is_active,
            "total_enrolled": s.total_enrolled,
            "present_count": pres_count,
            "alert_count": al_count,
            "attendance_percentage": round((pres_count / s.total_enrolled * 100), 1) if s.total_enrolled > 0 else 0.0,
            "attentiveness_score": attentiveness_score,
            "engagement_score": s.engagement_score
        })
    return res


@app.get("/api/sessions/{session_id}")
def get_session_detail(session_id: int, db: Session = Depends(get_db), current_teacher: Teacher = Depends(get_current_teacher)):
    sess = db.query(SessionModel).filter(SessionModel.id == session_id).first()
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found")

    attendance = db.query(AttendanceRecord).filter(AttendanceRecord.session_id == session_id).all()
    events = db.query(BehaviourEvent).filter(BehaviourEvent.session_id == session_id).order_by(BehaviourEvent.timestamp.desc()).all()
    audit_logs = db.query(AuditLog).filter(AuditLog.session_id == session_id).order_by(AuditLog.timestamp.desc()).all()
    all_students = db.query(Student).all()

    att_map = {a.student_id: a.status for a in attendance if a.student_id}

    roster_status = []
    for st in all_students:
        st_status = att_map.get(st.id, "absent")
        roster_status.append({
            "id": st.id,
            "name": st.name,
            "usn": st.usn,
            "status": st_status
        })

    confirmed_events = [e for e in events if (e.status == "confirmed" or e.status is None)]

    # Fetch or generate comprehensive teaching analysis
    teaching_analysis = None
    if sess.teaching_analysis_json:
        try:
            teaching_analysis = json.loads(sess.teaching_analysis_json)
        except Exception:
            pass
    if not teaching_analysis:
        try:
            from app.teaching_analytics import generate_teaching_analysis
            teaching_analysis = generate_teaching_analysis(sess, db)
            sess.teaching_analysis_json = json.dumps(teaching_analysis)
            db.commit()
        except Exception as e:
            print(f"[!] Error generating teaching analysis for session {session_id}: {e}")

    return {
        "id": sess.id,
        "session_name": sess.session_name,
        "subject": sess.subject,
        "section": sess.section or "CSE-A",
        "session_type": sess.session_type or "Regular Class",
        "teacher_username": sess.teacher_username or "teacher",
        "start_time": sess.start_time.isoformat() if sess.start_time else None,
        "end_time": sess.end_time.isoformat() if sess.end_time else None,
        "is_active": sess.is_active,
        "total_enrolled": sess.total_enrolled,
        "present_count": len([r for r in roster_status if r["status"] == "present"]),
        "alert_count": len(confirmed_events),
        "teaching_analysis": teaching_analysis,
        "roster": roster_status,
        "events": [
            {
                "id": e.id,
                "usn": e.usn,
                "student_name": e.student_name,
                "event_type": e.event_type,
                "confidence": e.confidence,
                "timestamp": e.timestamp.isoformat() if e.timestamp else None,
                "details": e.details,
                "status": e.status or "confirmed"
            }
            for e in events
        ],
        "audit_logs": [
            {
                "id": a.id,
                "teacher_username": a.teacher_username,
                "student_name": a.student_name,
                "usn": a.usn,
                "action_type": a.action_type,
                "previous_value": a.previous_value,
                "new_value": a.new_value,
                "reason": a.reason,
                "timestamp": a.timestamp.isoformat() if a.timestamp else None
            }
            for a in audit_logs
        ]
    }


@app.post("/api/sessions/{session_id}/send-reports")
def send_session_reports(
    session_id: int,
    db: Session = Depends(get_db),
    current_teacher: Teacher = Depends(get_current_teacher)
):
    """Emails every enrolled student and their parent/guardian an attendance &
    behaviour report for this class session, covering who was present/absent
    and any confirmed behaviour alerts (phone usage, drowsiness, posture).

    Falls back to DRY-RUN mode automatically (saving .html files under
    backend/sent_emails/) whenever SMTP credentials are not configured, so the
    feature is fully testable without a real mailbox.
    """
    sess = db.query(SessionModel).filter(SessionModel.id == session_id).first()
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found")

    all_students = db.query(Student).all()
    attendance = db.query(AttendanceRecord).filter(AttendanceRecord.session_id == session_id).all()
    att_map = {a.student_id: a.status for a in attendance if a.student_id}

    events = db.query(BehaviourEvent).filter(
        BehaviourEvent.session_id == session_id,
        (BehaviourEvent.status == "confirmed") | (BehaviourEvent.status == None)
    ).order_by(BehaviourEvent.timestamp.asc()).all()

    events_by_student: Dict[int, List] = {}
    for e in events:
        if e.student_id:
            events_by_student.setdefault(e.student_id, []).append(e)

    dry_run = email_service.is_dry_run()
    results = []
    sent_count = 0
    failed_count = 0
    skipped_count = 0

    for student in all_students:
        attendance_status = att_map.get(student.id, "absent")
        student_events = [
            {
                "event_type": e.event_type,
                "timestamp": e.timestamp,
                "details": e.details,
                "duration": e.duration,
            }
            for e in events_by_student.get(student.id, [])
        ]

        recipients = []
        if student.student_email:
            recipients.append(("student", student.student_email))
        if student.parent_email:
            recipients.append(("parent", student.parent_email))

        if not recipients:
            skipped_count += 1
            results.append({
                "student_id": student.id,
                "student_name": student.name,
                "usn": student.usn,
                "status": "skipped",
                "reason": "No student or parent/guardian email on file"
            })
            continue

        student_result = {
            "student_id": student.id,
            "student_name": student.name,
            "usn": student.usn,
            "status": "sent",
            "deliveries": []
        }

        for recipient_kind, recipient_email in recipients:
            built = email_service.build_report_email(
                recipient_kind=recipient_kind,
                student_name=student.name,
                usn=student.usn,
                session_subject=sess.subject,
                session_section=sess.section or "CSE-A",
                session_type=sess.session_type or "Regular Class",
                teacher_username=sess.teacher_username or (current_teacher.get("username") if isinstance(current_teacher, dict) else current_teacher.username),
                start_time=sess.start_time,
                end_time=sess.end_time,
                attendance_status=attendance_status,
                events=student_events,
            )
            success, detail = email_service.send_email(
                recipient_email, built["subject"], built["html"], built["text"]
            )

            db.add(EmailLog(
                session_id=session_id,
                student_id=student.id,
                student_name=student.name,
                usn=student.usn,
                recipient_kind=recipient_kind,
                recipient_email=recipient_email,
                subject=built["subject"],
                success=success,
                dry_run=dry_run,
                detail=detail,
                sent_by=(current_teacher.get("username") if isinstance(current_teacher, dict) else current_teacher.username)
            ))

            student_result["deliveries"].append({
                "recipient_kind": recipient_kind,
                "recipient_email": recipient_email,
                "success": success,
                "detail": detail
            })

            if success:
                sent_count += 1
            else:
                failed_count += 1
                student_result["status"] = "partial_failure"

        results.append(student_result)

    db.commit()

    return {
        "message": (
            "Reports generated in DRY-RUN mode (no SMTP configured) — saved under backend/sent_emails/."
            if dry_run else "Reports sent successfully."
        ),
        "session_id": session_id,
        "dry_run": dry_run,
        "emails_sent": sent_count,
        "emails_failed": failed_count,
        "students_skipped_no_email": skipped_count,
        "results": results
    }


@app.get("/api/sessions/{session_id}/email-logs")
def get_session_email_logs(
    session_id: int,
    db: Session = Depends(get_db),
    current_teacher: Teacher = Depends(get_current_teacher)
):
    logs = db.query(EmailLog).filter(EmailLog.session_id == session_id).order_by(EmailLog.timestamp.desc()).all()
    return [
        {
            "id": l.id,
            "student_name": l.student_name,
            "usn": l.usn,
            "recipient_kind": l.recipient_kind,
            "recipient_email": l.recipient_email,
            "subject": l.subject,
            "success": l.success,
            "dry_run": l.dry_run,
            "detail": l.detail,
            "sent_by": l.sent_by,
            "timestamp": l.timestamp.isoformat() if l.timestamp else None
        }
        for l in logs
    ]


@app.post("/api/attendance/override")
def override_attendance(payload: dict, db: Session = Depends(get_db), current_teacher: Teacher = Depends(get_current_teacher)):
    student_id = payload.get("student_id")
    usn = payload.get("usn")
    session_id = payload.get("session_id")
    new_status = payload.get("status", "").lower()  # "present" | "absent"
    reason = payload.get("reason", "").strip()

    if new_status not in ["present", "absent"]:
        raise HTTPException(status_code=400, detail="Invalid status. Must be 'present' or 'absent'.")

    # Find student
    student = None
    if student_id:
        student = db.query(Student).filter(Student.id == student_id).first()
    elif usn:
        student = db.query(Student).filter(Student.usn == usn).first()

    if not student:
        raise HTTPException(status_code=404, detail="Student not found.")

    # Find session (use active if session_id omitted)
    global active_session_id
    target_session_id = session_id or active_session_id
    if not target_session_id:
        active_sess = db.query(SessionModel).filter(SessionModel.is_active == True).first()
        if active_sess:
            target_session_id = active_sess.id

    if not target_session_id:
        raise HTTPException(status_code=400, detail="No session specified or active.")

    sess_obj = db.query(SessionModel).filter(SessionModel.id == target_session_id).first()
    if not sess_obj:
        raise HTTPException(status_code=404, detail="Session not found.")

    # Find existing attendance record
    att_rec = db.query(AttendanceRecord).filter(
        AttendanceRecord.session_id == target_session_id,
        AttendanceRecord.student_id == student.id
    ).first()

    prev_val = att_rec.status if att_rec else "absent"

    if not att_rec:
        att_rec = AttendanceRecord(
            session_id=target_session_id,
            student_id=student.id,
            usn=student.usn,
            student_name=student.name,
            subject=sess_obj.subject,
            section=sess_obj.section,
            first_seen_at=datetime.utcnow(),
            last_seen_at=datetime.utcnow(),
            status=new_status
        )
        db.add(att_rec)
    else:
        att_rec.status = new_status
        att_rec.last_seen_at = datetime.utcnow()

    db.commit()

    # Recalculate present_count for the session
    present_count = db.query(AttendanceRecord).filter(
        AttendanceRecord.session_id == target_session_id,
        AttendanceRecord.status == "present"
    ).count()

    sess_obj.present_count = present_count
    db.commit()

    # Record Audit Log
    audit = AuditLog(
        teacher_username=current_teacher.get("username", "teacher"),
        student_id=student.id,
        student_name=student.name,
        usn=student.usn,
        session_id=target_session_id,
        action_type="attendance_override",
        previous_value=prev_val,
        new_value=new_status,
        reason=reason or "Manual teacher override",
        timestamp=datetime.utcnow()
    )
    db.add(audit)
    db.commit()

    return {
        "message": f"Successfully updated attendance for {student.name} to '{new_status}'",
        "student_id": student.id,
        "new_status": new_status,
        "present_count": present_count
    }


@app.post("/api/behaviour/override")
def override_behaviour(payload: dict, db: Session = Depends(get_db), current_teacher: Teacher = Depends(get_current_teacher)):
    event_id = payload.get("event_id")
    action = payload.get("action", "").lower()  # "confirm" | "dismiss"
    reason = payload.get("reason", "").strip()

    if action not in ["confirm", "dismiss"]:
        raise HTTPException(status_code=400, detail="Invalid action. Must be 'confirm' or 'dismiss'.")

    evt = db.query(BehaviourEvent).filter(BehaviourEvent.id == event_id).first()
    if not evt:
        raise HTTPException(status_code=404, detail="Behaviour event not found.")

    prev_status = evt.status or "confirmed"
    new_status = "confirmed" if action == "confirm" else "dismissed"

    evt.status = new_status
    db.commit()

    # Update session alert count (only counting confirmed alerts)
    if evt.session_id:
        sess_obj = db.query(SessionModel).filter(SessionModel.id == evt.session_id).first()
        if sess_obj:
            confirmed_count = db.query(BehaviourEvent).filter(
                BehaviourEvent.session_id == evt.session_id,
                (BehaviourEvent.status == "confirmed") | (BehaviourEvent.status == None)
            ).count()
            sess_obj.alert_count = confirmed_count
            db.commit()

    # Audit Log
    audit = AuditLog(
        teacher_username=current_teacher.get("username", "teacher"),
        student_id=evt.student_id,
        student_name=evt.student_name,
        usn=evt.usn,
        session_id=evt.session_id,
        action_type="behaviour_alert_override",
        previous_value=prev_status,
        new_value=new_status,
        reason=reason or f"Teacher manual {action} of alert",
        timestamp=datetime.utcnow()
    )
    db.add(audit)
    db.commit()

    return {
        "message": f"Behaviour alert successfully updated to '{new_status}'",
        "event_id": evt.id,
        "new_status": new_status
    }


@app.get("/api/audit-logs")
def list_audit_logs(session_id: Optional[int] = None, db: Session = Depends(get_db), current_teacher: Teacher = Depends(get_current_teacher)):
    query = db.query(AuditLog)
    if session_id:
        query = query.filter(AuditLog.session_id == session_id)
    logs = query.order_by(AuditLog.timestamp.desc()).all()
    return [
        {
            "id": l.id,
            "teacher_username": l.teacher_username,
            "student_id": l.student_id,
            "student_name": l.student_name,
            "usn": l.usn,
            "session_id": l.session_id,
            "action_type": l.action_type,
            "previous_value": l.previous_value,
            "new_value": l.new_value,
            "reason": l.reason,
            "timestamp": l.timestamp.isoformat() if l.timestamp else None
        }
        for l in logs
    ]


# ---------------------------------------------------------------------------
# EXPORT REPORTS ENDPOINTS (PDF & CSV)
# ---------------------------------------------------------------------------

@app.get("/api/sessions/{session_id}/export/pdf")
def export_session_pdf(session_id: int, db: Session = Depends(get_db)):
    sess = db.query(SessionModel).filter(SessionModel.id == session_id).first()
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found")

    attendance = db.query(AttendanceRecord).filter(AttendanceRecord.session_id == session_id).all()
    events = db.query(BehaviourEvent).filter(BehaviourEvent.session_id == session_id, (BehaviourEvent.status == "confirmed") | (BehaviourEvent.status == None)).all()
    students = db.query(Student).all()

    att_map = {a.student_id: a.status for a in attendance if a.student_id}
    present_count = len([st for st in students if att_map.get(st.id) == "present"])

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
    styles = getSampleStyleSheet()
    
    title_style = ParagraphStyle('TitleStyle', parent=styles['Heading1'], fontSize=18, textColor=colors.HexColor('#0F766E'), spaceAfter=12)
    subtitle_style = ParagraphStyle('SubTitleStyle', parent=styles['Normal'], fontSize=10, textColor=colors.HexColor('#475569'), spaceAfter=18)
    heading_style = ParagraphStyle('HeadingStyle', parent=styles['Heading2'], fontSize=14, textColor=colors.HexColor('#1E293B'), spaceBefore=12, spaceAfter=8)

    elements = []

    # Title & Header Metadata
    elements.append(Paragraph(f"Session Report: {sess.session_name}", title_style))
    start_str = sess.start_time.strftime('%Y-%m-%d %H:%M:%S') if sess.start_time else 'N/A'
    end_str = sess.end_time.strftime('%Y-%m-%d %H:%M:%S') if sess.end_time else 'In Progress'
    pct = round((present_count / max(1, len(students)) * 100), 1) if students else 0.0

    meta_text = f"<b>Subject:</b> {sess.subject} &nbsp;&nbsp;|&nbsp;&nbsp; <b>Section:</b> {sess.section or 'CSE-A'} &nbsp;&nbsp;|&nbsp;&nbsp; <b>Teacher:</b> {sess.teacher_username or 'Teacher'}<br/>" \
                f"<b>Date:</b> {start_str} to {end_str} &nbsp;&nbsp;|&nbsp;&nbsp; <b>Attendance Rate:</b> {pct}% ({present_count} / {len(students)}) &nbsp;&nbsp;|&nbsp;&nbsp; <b>Confirmed Alerts:</b> {len(events)}"
    elements.append(Paragraph(meta_text, subtitle_style))
    elements.append(Spacer(1, 10))

    # Attendance Roster Table
    elements.append(Paragraph("Student Attendance Roster", heading_style))
    table_data = [["#", "USN", "Student Name", "Subject", "Section", "Status"]]
    
    for idx, st in enumerate(students, 1):
        status_str = "PRESENT" if att_map.get(st.id) == "present" else "ABSENT"
        table_data.append([str(idx), st.usn, st.name, sess.subject, sess.section or "CSE-A", status_str])

    t = Table(table_data, colWidths=[25, 100, 180, 110, 55, 60])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#0F766E')),
        ('TEXTCOLOR', (0,0), (-1,0), colors.white),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('BOTTOMPADDING', (0,0), (-1,0), 6),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#CBD5E1')),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#F8FAFC')]),
    ]))
    elements.append(t)
    elements.append(Spacer(1, 18))

    # Behaviour Event Log Table
    elements.append(Paragraph("Behaviour Alert Log", heading_style))
    if events:
        evt_data = [["Timestamp", "USN", "Student Name", "Flagged Event", "Details"]]
        for e in events:
            ts = e.timestamp.strftime('%H:%M:%S') if e.timestamp else 'N/A'
            evt_type = "PHONE USAGE" if e.event_type == "phone_usage" else "DROWSINESS"
            evt_data.append([ts, e.usn, e.student_name, evt_type, e.details or 'Flagged'])

        evt_table = Table(evt_data, colWidths=[70, 100, 160, 110, 70])
        evt_table.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#B91C1C')),
            ('TEXTCOLOR', (0,0), (-1,0), colors.white),
            ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
            ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#CBD5E1')),
        ]))
        elements.append(evt_table)
    else:
        elements.append(Paragraph("No confirmed behaviour alerts were flagged during this session.", subtitle_style))

    doc.build(elements)
    buffer.seek(0)
    
    filename = f"session_{session_id}_report.pdf"
    return StreamingResponse(
        buffer,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )


@app.get("/api/sessions/{session_id}/export/csv")
def export_session_csv(session_id: int, db: Session = Depends(get_db)):
    sess = db.query(SessionModel).filter(SessionModel.id == session_id).first()
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found")

    attendance = db.query(AttendanceRecord).filter(AttendanceRecord.session_id == session_id).all()
    events = db.query(BehaviourEvent).filter(BehaviourEvent.session_id == session_id).all()
    students = db.query(Student).all()
    
    att_map = {a.student_id: a.status for a in attendance if a.student_id}

    output = io.StringIO()
    writer = csv.writer(output)

    # Session Header
    writer.writerow(["Session ID", sess.id])
    writer.writerow(["Session Name", sess.session_name])
    writer.writerow(["Subject", sess.subject])
    writer.writerow(["Section", sess.section or "CSE-A"])
    writer.writerow(["Session Type", sess.session_type or "Regular Class"])
    writer.writerow(["Teacher", sess.teacher_username or "teacher"])
    writer.writerow(["Start Time", sess.start_time.isoformat() if sess.start_time else ""])
    writer.writerow(["End Time", sess.end_time.isoformat() if sess.end_time else ""])
    writer.writerow([])

    # Roster
    writer.writerow(["--- ATTENDANCE ROSTER ---"])
    writer.writerow(["USN", "Name", "Subject", "Section", "Status"])
    for st in students:
        status_str = "PRESENT" if att_map.get(st.id) == "present" else "ABSENT"
        writer.writerow([st.usn, st.name, sess.subject, sess.section or "CSE-A", status_str])

    writer.writerow([])

    # Events
    writer.writerow(["--- BEHAVIOUR EVENTS ---"])
    writer.writerow(["Timestamp", "USN", "Name", "Event Type", "Details", "Status"])
    for e in events:
        ts = e.timestamp.isoformat() if e.timestamp else ""
        writer.writerow([ts, e.usn, e.student_name, e.event_type, e.details or "", (e.status or "confirmed").upper()])

    output.seek(0)
    filename = f"session_{session_id}_report.csv"
    return Response(
        content=output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )


# ---------------------------------------------------------------------------
# REALTIME WEBSOCKET STREAMING ENDPOINT
# ---------------------------------------------------------------------------

@app.websocket("/ws/stream")
async def websocket_stream_endpoint(websocket: WebSocket):
    global engine, frame_counter, last_detection_results, last_phone_results, active_session_id
    
    await websocket.accept()
    print("[+] WebSocket connection established with live camera client")

    db = SessionLocal()

    try:
        while True:
            data_text = await websocket.receive_text()
            if not data_text:
                continue

            msg = json.loads(data_text)
            t_sent = msg.get("t_sent", time.time() * 1000)
            frame_base64 = msg.get("frame")

            if not frame_base64:
                continue

            # Strip data URI header if present
            if "," in frame_base64:
                frame_base64 = frame_base64.split(",")[1]

            # Push incoming JPEG frame to single-slot queue (dropping stale backlog)
            frame_bytes = base64.b64decode(frame_base64)
            np_arr = np.frombuffer(frame_bytes, np.uint8)
            frame_bgr = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)

            if frame_bgr is None:
                continue

            frame_queue.put((frame_bgr, t_sent))

            # Retrieve latest frame from queue
            queued_item = frame_queue.get()
            if queued_item is None:
                continue

            curr_frame, curr_tsent = queued_item
            frame_counter += 1

            # Interleaved execution: Run heavy YuNet face detection every 2nd frame
            # On skipped frames, reuse previous bounding boxes for silky-smooth motion
            if frame_counter % 2 == 1 or not last_detection_results:
                detected_faces = engine.detect_and_recognize_faces(curr_frame, detect_size=(320, 240))
                last_detection_results = detected_faces
            else:
                detected_faces = last_detection_results

            # Ensure only genuine faces with positive size are processed
            detected_faces = [f for f in detected_faces if f.get("box") and f["box"][2] >= 28 and f["box"][3] >= 28]

            # Check phone detection every 3rd frame
            if frame_counter % 3 == 1 or last_phone_results is None:
                phone_results = phone_detector.detect_phones(curr_frame)
                last_phone_results = phone_results
            else:
                phone_results = last_phone_results

            formatted_faces = []
            events_to_broadcast = []

            # Check active session ID & Exam Mode
            current_active_sess = None
            if active_session_id:
                current_active_sess = db.query(SessionModel).filter(SessionModel.id == active_session_id, SessionModel.is_active == True).first()

            is_exam_mode = (msg.get("mode") == "exam")

            # Exam Monitoring Analysis ONLY when specifically in exam mode
            if is_exam_mode:
                exam_analysis = exam_monitor.analyze_frame(
                    curr_frame,
                    detected_faces,
                    phone_detected=(len(phone_results) > 0 if phone_results else False)
                )
                face_exam_map = {f["student_key"]: f for f in exam_analysis.get("faces_exam_data", [])}
                new_exam_incidents = exam_analysis.get("incidents", [])
            else:
                exam_analysis = {}
                face_exam_map = {}
                new_exam_incidents = []

            attentive_count = 0
            not_attentive_count = 0

            posture_data = posture_worker.get_latest_results()
            student_postures = posture_data.get("student_postures", {})

            # Live posture stats computed each frame from current detected faces
            live_posture_counts = {"upright": 0, "leaning": 0, "head_down": 0, "poor_posture": 0, "looking_away": 0}

            for idx, face in enumerate(detected_faces):
                is_drowsy, ear_val = drowsiness_detector.process_student_drowsiness(curr_frame, face, frame_idx=frame_counter)

                has_phone = False
                if phone_results:
                    has_phone = True

                raw_usn = face.get("usn")
                raw_name = face.get("name")
                if raw_usn and raw_usn != "N/A":
                    student_key = str(raw_usn)
                elif face.get("student_id"):
                    student_key = str(face["student_id"])
                elif raw_name and raw_name != "Unknown":
                    student_key = str(raw_name)
                else:
                    student_key = f"examinee_{idx + 1}"

                # --- Real-time Euler angle estimation from 5-point YuNet landmarks (0.01ms, no model) ---
                landmarks_5pt = face.get("landmarks", [])
                if landmarks_5pt and len(landmarks_5pt) >= 10:
                    pitch_val, yaw_val, roll_val = exam_monitor.compute_pose_from_5_landmarks(landmarks_5pt)
                else:
                    pitch_val, yaw_val, roll_val = 0.0, 0.0, 0.0

                # --- Posture classification from Euler angles ---
                bx, by, bw, bh = face["box"]
                norm_y = (by + bh / 2.0) / max(1, curr_frame.shape[0])
                if pitch_val <= -11.0 or norm_y > 0.72:
                    realtime_posture = "HEAD_DOWN"
                elif abs(roll_val) >= 14.0 and pitch_val <= -9.0:
                    realtime_posture = "POOR_POSTURE"
                elif abs(roll_val) >= 14.0:
                    realtime_posture = "LEANING"
                elif abs(yaw_val) >= 28.0:
                    realtime_posture = "LOOKING_AWAY"
                else:
                    realtime_posture = "UPRIGHT"

                # Track live posture counts
                live_posture_counts[realtime_posture.lower()] = live_posture_counts.get(realtime_posture.lower(), 0) + 1

                face_exam = face_exam_map.get(student_key, {})
                exam_status = face_exam.get("exam_status", "NORMAL")
                alert_label = face_exam.get("alert_label", "Focused")
                exam_severity = face_exam.get("severity", "normal")

                # Determine attentiveness & reticle styling
                if is_exam_mode:
                    if exam_status not in ("NORMAL", "WRITING"):
                        status_code = exam_status.lower()
                        attentiveness = "not_attentive"
                        reticle_color = face_exam.get("color", "#EF4444")
                        not_attentive_count += 1
                    else:
                        status_code = "writing" if exam_status == "WRITING" else "focused"
                        attentiveness = "attentive"
                        reticle_color = face_exam.get("color", "#10B981")  # Mint Green
                        attentive_count += 1
                else:
                    # Normal class mode: priority order -> drowsy > phone > posture > present
                    if is_drowsy:
                        status_code = "drowsiness"
                        attentiveness = "not_attentive"
                        reticle_color = "#EF4444"  # Coral Red
                        not_attentive_count += 1
                    elif has_phone:
                        status_code = "phone_usage"
                        attentiveness = "not_attentive"
                        reticle_color = "#EC4899"  # Magenta / Pink
                        not_attentive_count += 1
                    elif realtime_posture == "HEAD_DOWN":
                        status_code = "head_down"
                        attentiveness = "not_attentive"
                        reticle_color = "#EF4444"  # Red
                        not_attentive_count += 1
                    elif realtime_posture == "POOR_POSTURE":
                        status_code = "poor_posture"
                        attentiveness = "not_attentive"
                        reticle_color = "#EF4444"  # Red
                        not_attentive_count += 1
                    elif realtime_posture == "LEANING":
                        status_code = "leaning"
                        attentiveness = "not_attentive"
                        reticle_color = "#F59E0B"  # Amber
                        not_attentive_count += 1
                    elif realtime_posture == "LOOKING_AWAY":
                        status_code = "looking_away"
                        attentiveness = "not_attentive"
                        reticle_color = "#F59E0B"  # Amber
                        not_attentive_count += 1
                    else:
                        status_code = "present"
                        attentiveness = "attentive"
                        reticle_color = "#10B981"  # Mint Green
                        attentive_count += 1

                    # Unrecognized + upright -> gray; unrecognized + bad posture keeps the alert color
                    if not face["recognized"] and realtime_posture == "UPRIGHT" and not is_drowsy and not has_phone:
                        reticle_color = "#64748B"  # Slate Gray

                # Read latest posture data for this student (0ms overhead)
                posture_info = student_postures.get(student_key, {"posture": "UPRIGHT", "confidence": 0.90})

                display_name = face["name"]
                if is_exam_mode and (not face["recognized"] or display_name == "Unknown"):
                    display_name = face_exam.get("student_name", f"Examinee #{idx + 1}")

                formatted_faces.append({
                    "box": face["box"],
                    "student_id": face["student_id"],
                    "name": display_name,
                    "usn": face["usn"],
                    "recognized": face["recognized"],
                    "similarity": round(float(face.get("similarity", 0.0)), 3),
                    "status": status_code,
                    "attentiveness": attentiveness,
                    "color": reticle_color,
                    "ear": ear_val,
                    "confidence": face["confidence"],
                    "posture": realtime_posture,
                    "posture_confidence": 0.92,
                    "yaw": yaw_val,
                    "pitch": pitch_val,
                    "roll": roll_val,
                    "exam_status": exam_status,
                    "alert_label": alert_label,
                    "severity": exam_severity
                })

                # Record attendance & behaviour events to DB if in active session
                if current_active_sess and face["recognized"]:
                    student_id = face["student_id"]
                    
                    # Mark present in attendance table if not already
                    att_rec = db.query(AttendanceRecord).filter(
                        AttendanceRecord.session_id == current_active_sess.id,
                        AttendanceRecord.student_id == student_id
                    ).first()

                    if not att_rec:
                        att_rec = AttendanceRecord(
                            session_id=current_active_sess.id,
                            student_id=student_id,
                            usn=face["usn"],
                            student_name=face["name"],
                            subject=current_active_sess.subject,
                            section=current_active_sess.section,
                            first_seen_at=datetime.utcnow(),
                            last_seen_at=datetime.utcnow(),
                            status="present"
                        )
                        db.add(att_rec)
                        db.commit()
                    else:
                        att_rec.last_seen_at = datetime.utcnow()
                        db.commit()

                    # Standard session non-exam behaviour events (drowsiness or phone)
                    if not is_exam_mode and (is_drowsy or has_phone):
                        evt_type = "drowsiness" if is_drowsy else "phone_usage"
                        recent_evt = db.query(BehaviourEvent).filter(
                            BehaviourEvent.session_id == current_active_sess.id,
                            BehaviourEvent.student_id == student_id,
                            BehaviourEvent.event_type == evt_type
                        ).order_by(BehaviourEvent.timestamp.desc()).first()

                        now_time = datetime.utcnow()
                        if not recent_evt or (now_time - recent_evt.timestamp).total_seconds() > 5.0:
                            new_evt = BehaviourEvent(
                                session_id=current_active_sess.id,
                                student_id=student_id,
                                usn=face["usn"],
                                student_name=face["name"],
                                subject=current_active_sess.subject,
                                section=current_active_sess.section,
                                event_type=evt_type,
                                confidence=1.0,
                                timestamp=now_time,
                                details=f"EAR: {ear_val}" if is_drowsy else "Cell phone detected",
                                status="confirmed"
                            )
                            db.add(new_evt)
                            
                            current_active_sess.alert_count = (current_active_sess.alert_count or 0) + 1
                            db.commit()

                            events_to_broadcast.append({
                                "id": new_evt.id,
                                "usn": face["usn"],
                                "student_name": face["name"],
                                "event_type": evt_type,
                                "timestamp": now_time.strftime("%H:%M:%S")
                            })

            # Record Exam Mode specific incidents (Head Turns, Turning Back, Peeping, Phone, Multi-face)
            if is_exam_mode:
                for inc in new_exam_incidents:
                    student_usn = inc.get("usn") or "EXAMINEE"
                    student_name = inc.get("student_name") or "Examinee"
                    st_id = None
                    if inc.get("usn") and inc.get("usn") != "N/A":
                        matching_st = db.query(Student).filter(Student.usn == inc["usn"]).first()
                        if matching_st:
                            st_id = matching_st.id
                            student_name = matching_st.name

                    now_time = datetime.utcnow()
                    raw_type = inc.get("event_type", "exam_head_turn")
                    formatted_type = raw_type if raw_type.startswith("exam_") else f"exam_{raw_type}"
                    evt_id = f"inc_{int(now_time.timestamp()*1000)}"

                    if current_active_sess:
                        new_evt = BehaviourEvent(
                            session_id=current_active_sess.id,
                            student_id=st_id,
                            usn=student_usn,
                            student_name=student_name,
                            subject=current_active_sess.subject,
                            section=current_active_sess.section,
                            event_type=formatted_type,
                            severity=inc.get("severity", "warning"),
                            yaw=inc.get("yaw"),
                            pitch=inc.get("pitch"),
                            roll=inc.get("roll"),
                            duration=inc.get("duration"),
                            confidence=1.0,
                            timestamp=now_time,
                            details=inc.get("details"),
                            status="confirmed"
                        )
                        db.add(new_evt)
                        current_active_sess.alert_count = (current_active_sess.alert_count or 0) + 1
                        current_active_sess.exam_incidents_count = (current_active_sess.exam_incidents_count or 0) + 1
                        db.commit()
                        evt_id = new_evt.id

                        events_to_broadcast.append({
                            "id": evt_id,
                            "usn": student_usn,
                            "student_name": student_name,
                            "event_type": formatted_type,
                            "severity": inc.get("severity", "warning"),
                            "details": inc.get("details"),
                            "yaw": inc.get("yaw"),
                            "pitch": inc.get("pitch"),
                            "timestamp": now_time.strftime("%H:%M:%S")
                        })

                # Update live session integrity score if active session in DB
                if current_active_sess:
                    crit_c = db.query(BehaviourEvent).filter(
                        BehaviourEvent.session_id == current_active_sess.id,
                        BehaviourEvent.severity == "critical",
                        BehaviourEvent.status != "dismissed"
                    ).count()
                    warn_c = db.query(BehaviourEvent).filter(
                        BehaviourEvent.session_id == current_active_sess.id,
                        BehaviourEvent.severity == "warning",
                        BehaviourEvent.status != "dismissed"
                    ).count()
                    current_active_sess.integrity_score = max(0.0, round(100.0 - (crit_c * 5.0 + warn_c * 2.0), 1))
                    db.commit()

            # Every 5 frames, non-blockingly push frame to posture worker background thread (~8 FPS max)
            if frame_counter % 5 == 0:
                posture_worker.push_frame(
                    curr_frame,
                    formatted_faces,
                    current_active_sess.id if current_active_sess else None
                )

            # Calculate session stats & live attentiveness percentage
            total_enrolled = db.query(Student).count()
            present_count = 0
            alert_count = 0

            if current_active_sess:
                if is_exam_mode:
                    present_count = len(detected_faces)
                else:
                    present_count = db.query(AttendanceRecord).filter(
                        AttendanceRecord.session_id == current_active_sess.id,
                        AttendanceRecord.status == "present"
                    ).count()
                alert_count = current_active_sess.alert_count or 0
            else:
                present_count = len(detected_faces)

            total_currently_seen = len(detected_faces)
            if total_currently_seen > 0:
                attentiveness_pct = round((attentive_count / total_currently_seen) * 100.0, 1)
            else:
                attentiveness_pct = 100.0

            # Use live per-frame posture counts (updated every WebSocket frame, 0ms overhead)
            class_posture_stats = {
                "upright": live_posture_counts.get("upright", 0),
                "leaning": live_posture_counts.get("leaning", 0) + live_posture_counts.get("looking_away", 0),
                "head_down": live_posture_counts.get("head_down", 0),
                "poor_posture": live_posture_counts.get("poor_posture", 0)
            }

            payload_out = {
                "t_sent": curr_tsent,
                "server_time": time.time() * 1000,
                "frame_w": int(curr_frame.shape[1]),
                "frame_h": int(curr_frame.shape[0]),
                "faces": formatted_faces,
                "phones": phone_results,
                "events": events_to_broadcast,
                "stats": {
                    "total_enrolled": total_enrolled,
                    "present_count": present_count,
                    "attentive_count": attentive_count,
                    "not_attentive_count": not_attentive_count,
                    "attentiveness_pct": attentiveness_pct,
                    "alert_count": alert_count,
                    "class_posture_stats": class_posture_stats,
                    "is_exam_mode": is_exam_mode,
                    "exam_strictness": exam_monitor.strictness,
                    "integrity_score": current_active_sess.integrity_score if (current_active_sess and is_exam_mode) else 100.0,
                    "exam_incidents_count": current_active_sess.exam_incidents_count if (current_active_sess and is_exam_mode) else len(new_exam_incidents)
                }
            }

            await websocket.send_text(json.dumps(payload_out))

    except WebSocketDisconnect:
        print("[-] WebSocket client disconnected")
    except Exception as e:
        print(f"[X] WebSocket error: {e}")
    finally:
        db.close()
# ---------------------------------------------------------------------------
# SERVE BUILT REACT FRONTEND (SPA) IN PRODUCTION
# ---------------------------------------------------------------------------

DIST_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "dist")
)

if os.path.isdir(DIST_DIR):
    assets_dir = os.path.join(DIST_DIR, "assets")
    if os.path.isdir(assets_dir):
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        candidate = os.path.join(DIST_DIR, full_path)
        if full_path and os.path.isfile(candidate):
            return FileResponse(candidate)
        return FileResponse(os.path.join(DIST_DIR, "index.html"))
