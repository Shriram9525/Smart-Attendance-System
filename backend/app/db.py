import os
import json
import hashlib
import numpy as np
from datetime import datetime
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.backends import default_backend
from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, Text, Boolean, ForeignKey, text
from sqlalchemy.orm import declarative_base, sessionmaker, relationship

DB_PATH = os.environ.get("DB_PATH", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "attendance.db"))
SQLALCHEMY_DATABASE_URL = f"sqlite:///{DB_PATH}"

engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

# ---------------------------------------------------------------------------
# AES-256-CBC Encryption for biometric embeddings at rest
# ---------------------------------------------------------------------------
_KEY_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".embedding_key")

def _get_encryption_key() -> bytes:
    """Load or generate a persistent 256-bit AES key."""
    env_key = os.environ.get("EMBEDDING_SECRET_KEY")
    if env_key:
        return hashlib.sha256(env_key.encode()).digest()
    if os.path.exists(_KEY_FILE):
        with open(_KEY_FILE, "rb") as f:
            return f.read(32)
    key = os.urandom(32)
    with open(_KEY_FILE, "wb") as f:
        f.write(key)
    os.chmod(_KEY_FILE, 0o600)
    print(f"[+] Generated new embedding encryption key: {_KEY_FILE}")
    return key

_AES_KEY = _get_encryption_key()

def encrypt_embedding(plaintext_json: str) -> str:
    """AES-256-CBC encrypt, return base64(iv + ciphertext)."""
    import base64
    iv = os.urandom(16)
    # Pad to 16-byte boundary (PKCS7)
    data = plaintext_json.encode("utf-8")
    pad_len = 16 - (len(data) % 16)
    data += bytes([pad_len] * pad_len)
    cipher = Cipher(algorithms.AES(_AES_KEY), modes.CBC(iv), backend=default_backend())
    enc = cipher.encryptor()
    ct = enc.update(data) + enc.finalize()
    return base64.b64encode(iv + ct).decode("ascii")

def decrypt_embedding(ciphertext_b64: str) -> str:
    """Decrypt AES-256-CBC, return plaintext JSON string."""
    import base64
    raw = base64.b64decode(ciphertext_b64)
    iv = raw[:16]
    ct = raw[16:]
    cipher = Cipher(algorithms.AES(_AES_KEY), modes.CBC(iv), backend=default_backend())
    dec = cipher.decryptor()
    padded = dec.update(ct) + dec.finalize()
    pad_len = padded[-1]
    return padded[:-pad_len].decode("utf-8")

def _is_encrypted(text: str) -> bool:
    """Check if text looks like base64 AES ciphertext (not raw JSON)."""
    return not text.strip().startswith("[")


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=False)
    role = Column(String, nullable=False, default="teacher")  # "admin" | "teacher" | "student"
    usn = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

# Legacy alias for backward compatibility
Teacher = User

class Student(Base):
    __tablename__ = "students"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    usn = Column(String, unique=True, index=True, nullable=False)
    embedding_json = Column(Text, nullable=False)  # AES-256 encrypted embedding
    photo_path = Column(String, nullable=True)
    password_hash = Column(String, nullable=True)  # Password for student login
    student_email = Column(String, nullable=True)  # Student's own email for report delivery
    parent_email = Column(String, nullable=True)  # Parent/guardian email for report delivery
    created_at = Column(DateTime, default=datetime.utcnow)

    behaviour_events = relationship("BehaviourEvent", back_populates="student")

    def set_embedding(self, embedding_np: np.ndarray):
        if isinstance(embedding_np, np.ndarray):
            plain = json.dumps(embedding_np.flatten().tolist())
        else:
            plain = json.dumps(list(embedding_np))
        self.embedding_json = encrypt_embedding(plain)

    def get_embedding(self) -> np.ndarray:
        if not self.embedding_json:
            return np.array([])
        # Support both legacy unencrypted and new encrypted embeddings
        raw = self.embedding_json
        if _is_encrypted(raw):
            raw = decrypt_embedding(raw)
        return np.array(json.loads(raw), dtype=np.float32)

class SessionModel(Base):
    __tablename__ = "sessions"

    id = Column(Integer, primary_key=True, index=True)
    session_name = Column(String, nullable=False)
    subject = Column(String, nullable=False, default="General Class")
    section = Column(String, nullable=False, default="CSE-A")
    session_type = Column(String, nullable=False, default="Regular Class")
    teacher_username = Column(String, nullable=True)
    start_time = Column(DateTime, default=datetime.utcnow)
    end_time = Column(DateTime, nullable=True)
    is_active = Column(Boolean, default=True)
    total_enrolled = Column(Integer, default=0)
    present_count = Column(Integer, default=0)
    alert_count = Column(Integer, default=0)
    engagement_score = Column(Float, nullable=True)
    attendance_pct = Column(Float, nullable=True)
    phone_free_pct = Column(Float, nullable=True)
    emotion_summary_json = Column(Text, nullable=True)  # JSON string of session mood summary
    is_exam_mode = Column(Boolean, default=False)
    exam_code = Column(String, nullable=True)
    exam_strictness = Column(String, default="standard")  # "lenient" | "standard" | "strict"
    room_number = Column(String, nullable=True)
    integrity_score = Column(Float, default=100.0)
    exam_incidents_count = Column(Integer, default=0)
    teaching_analysis_json = Column(Text, nullable=True)  # JSON string of AI post-class teaching analysis & feedback

    attendance_records = relationship("AttendanceRecord", back_populates="session", cascade="all, delete-orphan")
    behaviour_events = relationship("BehaviourEvent", back_populates="session", cascade="all, delete-orphan")

class AttendanceRecord(Base):
    __tablename__ = "attendance_records"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("sessions.id"), nullable=False)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=True)
    usn = Column(String, nullable=False)
    student_name = Column(String, nullable=False)
    subject = Column(String, nullable=True)
    section = Column(String, nullable=True)
    first_seen_at = Column(DateTime, default=datetime.utcnow)
    last_seen_at = Column(DateTime, default=datetime.utcnow)
    status = Column(String, default="present")  # "present" | "absent"

    session = relationship("SessionModel", back_populates="attendance_records")

class BehaviourEvent(Base):
    __tablename__ = "behaviour_events"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("sessions.id"), nullable=False)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=True)
    usn = Column(String, nullable=False)
    student_name = Column(String, nullable=False)
    subject = Column(String, nullable=True)
    section = Column(String, nullable=True)
    event_type = Column(String, nullable=False)  # "phone_usage" | "drowsiness" | "posture" | "exam_..."
    posture_type = Column(String, nullable=True)  # "UPRIGHT" | "LEANING" | "HEAD_DOWN" | "POOR_POSTURE"
    severity = Column(String, default="warning")  # "warning" | "critical" | "info"
    yaw = Column(Float, nullable=True)
    pitch = Column(Float, nullable=True)
    roll = Column(Float, nullable=True)
    duration = Column(Float, nullable=True)  # Duration in seconds
    confidence = Column(Float, default=1.0)
    timestamp = Column(DateTime, default=datetime.utcnow)
    details = Column(String, nullable=True)
    status = Column(String, default="confirmed")  # "confirmed" | "dismissed"

    session = relationship("SessionModel", back_populates="behaviour_events")
    student = relationship("Student", back_populates="behaviour_events")

class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    teacher_username = Column(String, nullable=False)
    student_id = Column(Integer, nullable=True)
    student_name = Column(String, nullable=True)
    usn = Column(String, nullable=True)
    session_id = Column(Integer, nullable=True)
    action_type = Column(String, nullable=False)  # "attendance_override" | "behaviour_alert_override"
    previous_value = Column(String, nullable=True)
    new_value = Column(String, nullable=True)
    reason = Column(String, nullable=True)
    timestamp = Column(DateTime, default=datetime.utcnow)

class EmailLog(Base):
    """Audit trail of every attendance & behaviour report email attempted,
    whether it was actually delivered via SMTP or written out in DRY-RUN mode."""
    __tablename__ = "email_logs"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("sessions.id"), nullable=False)
    student_id = Column(Integer, nullable=True)
    student_name = Column(String, nullable=True)
    usn = Column(String, nullable=True)
    recipient_kind = Column(String, nullable=False)  # "student" | "parent"
    recipient_email = Column(String, nullable=False)
    subject = Column(String, nullable=True)
    success = Column(Boolean, default=False)
    dry_run = Column(Boolean, default=False)
    detail = Column(String, nullable=True)
    sent_by = Column(String, nullable=True)  # teacher username who triggered the send
    timestamp = Column(DateTime, default=datetime.utcnow)

from sqlalchemy import text

def init_db():
    Base.metadata.create_all(bind=engine)
    with engine.connect() as conn:
        for col_def in [
            ("students", "password_hash VARCHAR"),
            ("students", "student_email VARCHAR"),
            ("students", "parent_email VARCHAR"),
            ("sessions", "emotion_summary_json TEXT"),
            ("sessions", "section VARCHAR DEFAULT 'CSE-A'"),
            ("sessions", "session_type VARCHAR DEFAULT 'Regular Class'"),
            ("sessions", "teacher_username VARCHAR"),
            ("sessions", "engagement_score FLOAT"),
            ("sessions", "attendance_pct FLOAT"),
            ("sessions", "phone_free_pct FLOAT"),
            ("attendance_records", "subject VARCHAR"),
            ("attendance_records", "section VARCHAR"),
            ("behaviour_events", "subject VARCHAR"),
            ("behaviour_events", "section VARCHAR"),
            ("behaviour_events", "status VARCHAR DEFAULT 'confirmed'"),
            ("behaviour_events", "posture_type VARCHAR"),
            ("behaviour_events", "duration FLOAT"),
            ("sessions", "is_exam_mode BOOLEAN DEFAULT 0"),
            ("sessions", "exam_code VARCHAR"),
            ("sessions", "exam_strictness VARCHAR DEFAULT 'standard'"),
            ("sessions", "room_number VARCHAR"),
            ("sessions", "integrity_score FLOAT DEFAULT 100.0"),
            ("sessions", "exam_incidents_count INTEGER DEFAULT 0"),
            ("behaviour_events", "severity VARCHAR DEFAULT 'warning'"),
            ("behaviour_events", "yaw FLOAT"),
            ("behaviour_events", "pitch FLOAT"),
            ("behaviour_events", "roll FLOAT"),
        ]:
            table_name, col = col_def
            try:
                conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {col};"))
                conn.commit()
            except Exception:
                pass

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
