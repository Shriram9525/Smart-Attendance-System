import os
import time
import hmac
import hashlib
import json
import base64
from typing import Optional
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from app.db import get_db, User, Student

SECRET_KEY = os.environ.get("JWT_SECRET", "super-secret-smart-attendance-key-2026")
ALGORITHM = "HS256"
TOKEN_EXPIRE_SECONDS = 86400 * 7  # 7 days

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)

def hash_password(password: str) -> str:
    salt = os.urandom(16)
    pwd_hash = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt, 100000)
    return base64.b64encode(salt + pwd_hash).decode('utf-8')

def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        decoded = base64.b64decode(hashed_password.encode('utf-8'))
        salt = decoded[:16]
        stored_hash = decoded[16:]
        new_hash = hashlib.pbkdf2_hmac('sha256', plain_password.encode('utf-8'), salt, 100000)
        return hmac.compare_digest(stored_hash, new_hash)
    except Exception:
        return False

def create_access_token(data: dict, expires_delta: Optional[int] = None) -> str:
    payload = data.copy()
    expire = int(time.time()) + (expires_delta or TOKEN_EXPIRE_SECONDS)
    payload["exp"] = expire

    header = {"alg": ALGORITHM, "typ": "JWT"}
    
    def b64url(val: bytes) -> str:
        return base64.urlsafe_b64encode(val).rstrip(b'=').decode('utf-8')

    header_bytes = json.dumps(header).encode('utf-8')
    payload_bytes = json.dumps(payload).encode('utf-8')

    unsigned_token = f"{b64url(header_bytes)}.{b64url(payload_bytes)}"
    signature = hmac.new(SECRET_KEY.encode('utf-8'), unsigned_token.encode('utf-8'), hashlib.sha256).digest()
    
    return f"{unsigned_token}.{b64url(signature)}"

def verify_token(token: str) -> Optional[dict]:
    try:
        parts = token.split(".")
        if len(parts) != 3:
            return None
        
        header_b64, payload_b64, sig_b64 = parts
        unsigned_token = f"{header_b64}.{payload_b64}"
        
        expected_sig = hmac.new(SECRET_KEY.encode('utf-8'), unsigned_token.encode('utf-8'), hashlib.sha256).digest()
        
        def b64url_decode(s: str) -> bytes:
            padding = '=' * (4 - (len(s) % 4))
            return base64.urlsafe_b64decode(s + padding)

        if not hmac.compare_digest(expected_sig, b64url_decode(sig_b64)):
            return None
        
        payload = json.loads(b64url_decode(payload_b64).decode('utf-8'))
        if payload.get("exp", 0) < time.time():
            return None
        
        return payload
    except Exception:
        return None

import re
from typing import Optional, Tuple

SPECIAL_CHARS_REGEX = r'[@$!%*?&_+\-=\[\]{};:\'",.<>/?\\]'

def validate_password_policy(password: str) -> Tuple[bool, str]:
    if not password or len(password) < 8:
        return False, "Password must contain at least 8 characters."
    if not re.search(r'[A-Z]', password):
        return False, "Password must contain at least one uppercase letter (A-Z)."
    if not re.search(r'[a-z]', password):
        return False, "Password must contain at least one lowercase letter (a-z)."
    if not re.search(r'\d', password):
        return False, "Password must contain at least one number (0-9)."
    if not re.search(SPECIAL_CHARS_REGEX, password):
        return False, "Password must contain at least one special character (!@#$%^&*()_+-=[]{};:'\",.<>?/\\)."
    return True, "Password is valid."


def seed_default_teacher(db: Session):
    """Seed Admin and Teacher accounts on application startup with policy-compliant credentials"""
    admin = db.query(User).filter(User.username == "admin").first()
    if not admin:
        admin_user = User(
            username="admin",
            password_hash=hash_password("Admin@12345"),
            role="admin"
        )
        db.add(admin_user)
        db.commit()
        print("[+] Seeded Admin account: admin / Admin@12345")
    else:
        # Ensure admin password hash is updated to policy-compliant credential
        if verify_password("admin123", admin.password_hash):
            admin.password_hash = hash_password("Admin@12345")
            db.commit()

    teacher = db.query(User).filter(User.username == "teacher").first()
    if not teacher:
        teacher_user = User(
            username="teacher",
            password_hash=hash_password("Teacher@12345"),
            role="teacher"
        )
        db.add(teacher_user)
        db.commit()
        print("[+] Seeded Teacher account: teacher / Teacher@12345")
    else:
        if verify_password("teacher123", teacher.password_hash):
            teacher.password_hash = hash_password("Teacher@12345")
            db.commit()

    # Also check default student USN "1"
    default_student = db.query(Student).filter(Student.usn == "1").first()
    if default_student:
        if not default_student.password_hash or verify_password("student123", default_student.password_hash):
            default_student.password_hash = hash_password("Student@12345")
            db.commit()

def get_current_user(token: Optional[str] = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> dict:
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    payload = verify_token(token)
    if not payload or "sub" not in payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    role = payload.get("role", "teacher")
    username = payload.get("sub")
    usn = payload.get("usn")

    return {
        "username": username,
        "role": role,
        "usn": usn
    }

def get_current_teacher(user: dict = Depends(get_current_user)):
    if user["role"] not in ["admin", "teacher"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access forbidden: Teacher or Admin privileges required",
        )
    return user

def get_current_admin(user: dict = Depends(get_current_user)):
    if user["role"] != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access forbidden: Admin privileges required",
        )
    return user
