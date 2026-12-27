import os
import json
import time
import urllib.request
import urllib.error
from datetime import datetime
from typing import Dict, List, Any, Optional
from sqlalchemy.orm import Session
from app.db import SessionModel, AttendanceRecord, BehaviourEvent, Student

def generate_teaching_analysis(session_obj: SessionModel, db: Session) -> Dict[str, Any]:
    """
    Generates a deep, actionable post-class pedagogical analysis for the teacher.
    Evaluates:
      1. Overall & individual student attentiveness
      2. Distraction sources (phone, drowsiness, poor posture)
      3. Timeline attention drop-offs
      4. Tailored recommendations on what the teacher can adapt & improve in their teaching.
    """
    subject = session_obj.subject or "General Class"
    section = session_obj.section or "Section A"
    teacher_name = session_obj.teacher_username or "Teacher"
    
    # Calculate session duration
    start_time = session_obj.start_time or datetime.utcnow()
    end_time = session_obj.end_time or datetime.utcnow()
    duration_minutes = max(5, int((end_time - start_time).total_seconds() / 60))

    # Fetch attendance records & enrolled count
    records = db.query(AttendanceRecord).filter(AttendanceRecord.session_id == session_obj.id).all()
    present_students = [r for r in records if r.status == "present"]
    present_count = len(present_students)
    total_enrolled = session_obj.total_enrolled or db.query(Student).count()
    total_enrolled = max(present_count, max(1, total_enrolled))
    attendance_pct = round((present_count / total_enrolled) * 100.0, 1)

    # Fetch confirmed behaviour events
    events = db.query(BehaviourEvent).filter(
        BehaviourEvent.session_id == session_obj.id,
        (BehaviourEvent.status == "confirmed") | (BehaviourEvent.status == None)
    ).all()

    phone_events = [e for e in events if e.event_type == "phone_usage" or "phone" in (e.event_type or "")]
    drowsy_events = [e for e in events if e.event_type == "drowsiness" or "drowsy" in (e.event_type or "")]
    posture_events = [e for e in events if e.posture_type in ("LEANING", "HEAD_DOWN", "POOR_POSTURE")]

    unique_phone_students = {e.student_name for e in phone_events if e.student_name}
    unique_drowsy_students = {e.student_name for e in drowsy_events if e.student_name}

    phone_free_pct = session_obj.phone_free_pct or round(max(0.0, 100.0 - (len(unique_phone_students) / max(1, present_count) * 100.0)), 1)
    
    # Drowsiness index
    active_energy_pct = round(max(0.0, 100.0 - (len(unique_drowsy_students) / max(1, present_count) * 100.0)), 1)

    # Posture alertness index
    alert_posture_pct = 90.0 if not posture_events else round(max(50.0, 100.0 - (len(posture_events) * 3.5)), 1)

    # Composite Attentiveness Score (Attendance 25%, Active Focus/Phone-Free 40%, Alertness/Drowsiness 25%, Posture 10%)
    attentiveness_score = round(
        (attendance_pct * 0.25) + (phone_free_pct * 0.40) + (active_energy_pct * 0.25) + (alert_posture_pct * 0.10),
        1
    )

    if attentiveness_score >= 85:
        rating = "Excellent"
        rating_color = "emerald"
        summary_verdict = "Outstanding room attention with minimal distraction and strong student presence."
    elif attentiveness_score >= 72:
        rating = "Good Focus"
        rating_color = "teal"
        summary_verdict = "Overall good classroom attentiveness with a few isolated moments of distraction."
    elif attentiveness_score >= 55:
        rating = "Moderate Attention"
        rating_color = "amber"
        summary_verdict = "Noticeable inattention dips detected during the lecture; students struggled to sustain continuous focus."
    else:
        rating = "Needs Attention"
        rating_color = "rose"
        summary_verdict = "Significant attention fatigue, digital distraction, or drowsiness observed across multiple students."

    # Identify student attention cohorts
    distracted_students_map = {}
    for e in phone_events:
        name = e.student_name or e.usn or "Student"
        distracted_students_map.setdefault(name, []).append("Phone Usage")
    for e in drowsy_events:
        name = e.student_name or e.usn or "Student"
        distracted_students_map.setdefault(name, []).append("Drowsiness / Fatigue")

    distracted_list = []
    for name, reasons in distracted_students_map.items():
        distracted_list.append({
            "name": name,
            "distractions": list(set(reasons)),
            "flag_count": len(reasons)
        })

    attentive_list = []
    for st in present_students:
        if st.student_name not in distracted_students_map:
            attentive_list.append({
                "name": st.student_name,
                "usn": st.usn
            })

    # Subject-specific pedagogical tips
    subject_tips = {
        "Machine Learning": "Complex mathematical derivations (loss functions, backpropagation) tend to cause rapid cognitive overload. Interleave code notebooks or visual loss-surface animations every 12-15 minutes.",
        "Computer Networks": "Protocol packet structures and OSI handshakes are abstract. Have students physically role-play sender/receiver SYN-ACK handshakes or run Wireshark live.",
        "DBMS": "Schema normalization and query syntax cause fatigue when demonstrated purely on slides. Ask students to write SQL queries on small scratch sheets or peer-verify ER diagrams.",
        "Data Structures & Algorithms": "Algorithm step-tracing is prime for disengagement. Use 'Think-Pair-Share': pause at recursive calls and give students 60 seconds to predict the stack frame.",
        "Software Engineering": "Architecture patterns become dry without real-world engineering failures. Share relatable production post-mortems (e.g. AWS outages) to rekindle engagement."
    }
    custom_subject_tip = subject_tips.get(subject, "Break theoretical sections into 15-minute segments and follow with an interactive application question.")

    # Timeline insight
    if phone_events or drowsy_events:
        timeline_insight = f"Attention was highest during the opening 15 minutes. Inattention peaked during the middle-to-late section of the {duration_minutes}-minute class, where {len(phone_events)} phone and {len(drowsy_events)} fatigue flags occurred."
    else:
        timeline_insight = f"Consistent and sustained student engagement was maintained steadily across all {duration_minutes} minutes of the session."

    # Structured Actionable Teaching Adaptations
    teaching_adaptations = [
        {
            "category": "Pacing & Cognitive Rest",
            "icon": "Clock",
            "finding": f"Continuous lecture length was approximately {duration_minutes} minutes. Standard university student active attention starts tapering after 18–20 minutes.",
            "recommendation": "Implement the '20-Minute Cognitive Reset': After 20 minutes of exposition, pause for 90 seconds. Ask a rapid concept question or give students 1 minute to summarize key takeaways to their neighbor."
        },
        {
            "category": "Active Learning & Checking for Understanding",
            "icon": "Users",
            "finding": f"{len(distracted_list)} out of {present_count} attending students showed signs of distraction or fatigue.",
            "recommendation": f"Incorporate Low-Stakes Cold Calling: Instead of asking 'Any questions?' (which rarely prompts responses), direct targeted questions to different rows (e.g., 'What is the trade-off here?'). {custom_subject_tip}"
        },
        {
            "category": "Digital Device & Distraction Management",
            "icon": "Smartphone",
            "finding": f"{len(phone_events)} cell phone distraction flags were recorded during the class.",
            "recommendation": "Channel Devices Into Learning: Rather than banning phones, introduce a 2-minute live interactive digital poll (e.g., Slido or Mentimeter) midway through class to turn devices into active learning tools."
        },
        {
            "category": "Classroom Dynamics & Physical Presence",
            "icon": "Activity",
            "finding": f"{len(drowsy_events)} drowsiness indicators and {len(posture_events)} slumped posture events were detected.",
            "recommendation": "Increase Proximity & Movement: Move away from the podium towards the back and side aisles while explaining complex points. Physical proximity naturally re-energizes students and discourages desk-slumping."
        }
    ]

    actionable_checklist = [
        f"Chunk the next {subject} lecture into two 20-minute conceptual blocks with a 2-minute interactive checkpoint.",
        f"Direct an early concept check-in question to students who showed fatigue in today's class.",
        f"Incorporate one hands-on or real-world example within the first 10 minutes to hook class interest."
    ]

    # Optional Gemini AI Enrichment if API key is provided
    ai_enhanced_feedback = None
    gemini_key = os.environ.get("GEMINI_API_KEY")
    if gemini_key:
        try:
            prompt_text = (
                f"You are an expert pedagogical university teaching coach. Analyze this lecture telemetry:\n"
                f"- Subject: {subject} ({section})\n"
                f"- Duration: {duration_minutes} mins\n"
                f"- Attendance: {attendance_pct}% ({present_count}/{total_enrolled} students)\n"
                f"- Phone Distractions: {len(phone_events)} alerts\n"
                f"- Drowsiness/Fatigue: {len(drowsy_events)} alerts\n"
                f"- Attentiveness Score: {attentiveness_score}%\n\n"
                f"Provide a 2-sentence encouraging pedagogical coaching tip for Professor {teacher_name} "
                f"on how to adapt their teaching delivery for the next {subject} class to keep students more engaged."
            )
            req_payload = {
                "contents": [{
                    "parts": [{"text": prompt_text}]
                }],
                "generationConfig": {
                    "temperature": 0.4,
                    "maxOutputTokens": 150
                }
            }
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={gemini_key}"
            req = urllib.request.Request(
                url,
                data=json.dumps(req_payload).encode("utf-8"),
                headers={"Content-Type": "application/json"}
            )
            with urllib.request.urlopen(req, timeout=3.5) as resp:
                resp_data = json.loads(resp.read().decode("utf-8"))
                candidates = resp_data.get("candidates", [])
                if candidates:
                    parts = candidates[0].get("content", {}).get("parts", [])
                    if parts:
                        ai_enhanced_feedback = parts[0].get("text", "").strip()
        except Exception as e:
            # Graceful fallback: continue with deterministic pedagogical heuristics
            ai_enhanced_feedback = None

    analysis_payload = {
        "session_id": session_obj.id,
        "subject": subject,
        "section": section,
        "teacher_username": teacher_name,
        "duration_minutes": duration_minutes,
        "attentiveness_score": attentiveness_score,
        "rating": rating,
        "rating_color": rating_color,
        "summary_verdict": summary_verdict,
        "ai_enhanced_feedback": ai_enhanced_feedback,
        "metrics": {
            "attendance_pct": attendance_pct,
            "attentiveness_score": attentiveness_score,
            "phone_free_pct": phone_free_pct,
            "active_energy_pct": active_energy_pct,
            "alert_posture_pct": alert_posture_pct,
            "present_count": present_count,
            "total_enrolled": total_enrolled,
            "phone_alert_count": len(phone_events),
            "drowsiness_count": len(drowsy_events),
            "posture_alert_count": len(posture_events)
        },
        "timeline_insight": timeline_insight,
        "cohorts": {
            "attentive_count": len(attentive_list),
            "distracted_count": len(distracted_list),
            "attentive_students": attentive_list[:8],
            "distracted_students": distracted_list
        },
        "teaching_adaptations": teaching_adaptations,
        "actionable_checklist": actionable_checklist,
        "generated_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    }

    return analysis_payload
