import os
import time
import queue
import threading
import cv2
import numpy as np
from typing import Dict, List, Optional, Tuple
from collections import Counter, deque

import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision

from sqlalchemy.orm import Session
from app.db import SessionLocal, BehaviourEvent, SessionModel

class PostureWorker:
    """
    Lightweight, asynchronous posture monitoring worker.
    Runs in a background thread to analyze student head and upper-body posture
    using MediaPipe FaceLandmarker (face_landmarker.task) without blocking
    the main face recognition and webcam WebSocket frame loop.
    """
    def __init__(self, posture_interval: int = 5, required_seconds: float = 5.0, cooldown_seconds: float = 15.0, model_path: Optional[str] = None):
        self.posture_interval = posture_interval  # Process 1 frame every 5 frames
        self.required_seconds = required_seconds  # Alert after 5.0s continuous poor posture
        self.cooldown_seconds = cooldown_seconds  # Cooldown between posture alerts
        
        self.queue = queue.Queue(maxsize=1)
        self.running = True

        if model_path is None:
            models_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "models")
            model_path = os.path.join(models_dir, "face_landmarker.task")
        self.model_path = os.path.abspath(model_path)
        
        # Student history buffers for temporal smoothing & duration tracking
        self.student_history: Dict[str, deque] = {}
        self.student_poor_start: Dict[str, Optional[float]] = {}
        self.student_last_alert: Dict[str, float] = {}

        # Thread-safe output results
        self.lock = threading.Lock()
        self.latest_results: Dict[str, dict] = {
            "student_postures": {}, # usn -> { posture: "UPRIGHT", confidence: 0.92 }
            "class_posture_stats": {
                "upright": 0,
                "leaning": 0,
                "head_down": 0,
                "poor_posture": 0
            }
        }

        self.landmarker = None
        if os.path.exists(self.model_path):
            try:
                base_options = python.BaseOptions(model_asset_path=self.model_path)
                options = vision.FaceLandmarkerOptions(
                    base_options=base_options,
                    output_face_blendshapes=False,
                    output_facial_transformation_matrixes=False,
                    num_faces=5
                )
                self.landmarker = vision.FaceLandmarker.create_from_options(options)
                print(f"[+] PostureWorker initialized with MediaPipe FaceLandmarker ({self.model_path})")
            except Exception as e:
                print(f"[X] PostureWorker landmarker initialization error: {e}")
        else:
            print(f"[X] PostureWorker model missing: {self.model_path}")

        # Start worker thread
        self.thread = threading.Thread(target=self._worker_loop, daemon=True)
        self.thread.start()

    def push_frame(self, frame_bgr: np.ndarray, faces: List[Dict], session_id: Optional[int]):
        """Non-blocking frame push to queue. Drops stale frame if queue is full."""
        if not self.running or self.landmarker is None or not faces:
            return

        item = (frame_bgr.copy(), faces, session_id)
        try:
            self.queue.put_nowait(item)
        except queue.Full:
            try:
                self.queue.get_nowait()  # Drop oldest stale frame
                self.queue.put_nowait(item)  # Put newest frame
            except Exception:
                pass

    def get_latest_results(self) -> Dict[str, dict]:
        with self.lock:
            return self.latest_results

    def _worker_loop(self):
        while self.running:
            try:
                item = self.queue.get(timeout=0.5)
            except queue.Empty:
                continue

            frame_bgr, faces, session_id = item
            try:
                self._process_posture_frame(frame_bgr, faces, session_id)
            except Exception as e:
                print(f"[!] PostureWorker processing error: {e}")
            finally:
                self.queue.task_done()

    def _classify_posture_from_landmarks(self, landmarks, face_box: List[int], orig_w: int, orig_h: int) -> Tuple[str, float]:
        """
        Calculates head pitch (head down) and roll (leaning) from 3D face landmarks.
        Landmarks:
          1: Nose tip
          152: Chin
          10: Forehead / Top of head
          33: Left eye outer corner
          263: Right eye outer corner
        """
        lms = landmarks

        # 3D Coordinates
        nose = np.array([lms[1].x * orig_w, lms[1].y * orig_h, lms[1].z * orig_w])
        chin = np.array([lms[152].x * orig_w, lms[152].y * orig_h, lms[152].z * orig_w])
        forehead = np.array([lms[10].x * orig_w, lms[10].y * orig_h, lms[10].z * orig_w])

        left_eye = np.array([lms[33].x * orig_w, lms[33].y * orig_h])
        right_eye = np.array([lms[263].x * orig_w, lms[263].y * orig_h])

        # Roll angle (Sideways head tilt)
        eye_dx = abs(right_eye[0] - left_eye[0])
        eye_dy = abs(right_eye[1] - left_eye[1])
        roll_angle_deg = np.degrees(np.arctan2(eye_dy, max(1e-5, eye_dx)))

        # Pitch ratio: Nose-to-chin vs Forehead-to-chin vertical distance
        face_height = abs(chin[1] - forehead[1])
        nose_to_chin = abs(chin[1] - nose[1])
        pitch_ratio = nose_to_chin / max(1.0, face_height)

        # z-depth pitch indicator (when looking down, nose moves forward relative to forehead/chin)
        z_pitch = (nose[2] - ((forehead[2] + chin[2]) / 2.0))

        # Y position of face box in frame (slouching check)
        bx, by, bw, bh = face_box
        norm_y_center = (by + (bh / 2.0)) / max(1.0, orig_h)

        is_head_down = pitch_ratio < 0.22 or z_pitch > 18.0 or norm_y_center > 0.70
        is_leaning = roll_angle_deg > 18.0 or abs((left_eye[0] + right_eye[0])/2.0 - (bx + bw/2.0)) > (bw * 0.25)

        # Confidence metric derived from landmarks spatial consistency
        conf = round(float(np.clip(1.0 - (roll_angle_deg / 90.0) * 0.2, 0.75, 0.98)), 2)

        if is_head_down and is_leaning:
            return "POOR_POSTURE", conf
        elif is_head_down:
            return "HEAD_DOWN", conf
        elif is_leaning:
            return "LEANING", conf
        else:
            return "UPRIGHT", conf

    def _process_posture_frame(self, frame_bgr: np.ndarray, faces: List[Dict], session_id: Optional[int]):
        orig_h, orig_w = frame_bgr.shape[:2]
        rgb_frame = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)

        # MediaPipe FaceLandmarker detection
        result = self.landmarker.detect(mp_image)

        student_postures = {}
        counts = {"upright": 0, "leaning": 0, "head_down": 0, "poor_posture": 0}

        now = time.time()
        db: Optional[Session] = None

        try:
            for face in faces:
                student_key = str(face.get("usn") or face.get("student_id") or face.get("name"))
                if not student_key or student_key.lower() == "unknown":
                    continue

                box = face.get("box", [0, 0, 100, 100])
                x, y, w, h = box

                raw_state, conf = "UPRIGHT", 0.90
                found_lms = False

                if result.face_landmarks and len(result.face_landmarks) > 0:
                    best_landmarks = None
                    best_overlap = -1.0

                    for face_lms in result.face_landmarks:
                        xs = [lm.x * orig_w for lm in face_lms]
                        ys = [lm.y * orig_h for lm in face_lms]
                        lm_min_x, lm_max_x = min(xs), max(xs)
                        lm_min_y, lm_max_y = min(ys), max(ys)

                        inter_x1 = max(x, lm_min_x)
                        inter_y1 = max(y, lm_min_y)
                        inter_x2 = min(x + w, lm_max_x)
                        inter_y2 = min(y + h, lm_max_y)

                        inter_area = max(0, inter_x2 - inter_x1) * max(0, inter_y2 - inter_y1)
                        if inter_area > best_overlap:
                            best_overlap = inter_area
                            best_landmarks = face_lms

                    if best_landmarks is not None:
                        found_lms = True
                        raw_state, conf = self._classify_posture_from_landmarks(best_landmarks, box, orig_w, orig_h)

                # Fallback box aspect & height ratio check if landmarks missing
                if not found_lms:
                    norm_y = (y + h/2.0) / max(1.0, orig_h)
                    if norm_y > 0.65:
                        raw_state, conf = "HEAD_DOWN", 0.80

                # 1. Temporal Smoothing (Sliding window of last 5 posture checks)
                if student_key not in self.student_history:
                    self.student_history[student_key] = deque(maxlen=5)

                self.student_history[student_key].append(raw_state)
                history = list(self.student_history[student_key])

                # Majority vote smoothing
                smoothed_state = Counter(history).most_common(1)[0][0]

                # Transition back to UPRIGHT requires at least 3 consecutive UPRIGHT checks
                if smoothed_state == "UPRIGHT" and history.count("UPRIGHT") < 3 and len(history) >= 3:
                    smoothed_state = history[-2] if len(history) > 1 else "UPRIGHT"

                # Update stats count
                counts[smoothed_state.lower()] = counts.get(smoothed_state.lower(), 0) + 1

                # 2. Continuous Poor Posture Duration & Alert Throttling
                is_bad_posture = smoothed_state in ["HEAD_DOWN", "POOR_POSTURE"]

                if is_bad_posture:
                    if student_key not in self.student_poor_start or self.student_poor_start[student_key] is None:
                        self.student_poor_start[student_key] = now

                    duration = now - self.student_poor_start[student_key]

                    # Trigger alert if continuous duration >= 5.0s and cooldown passed
                    last_alert = self.student_last_alert.get(student_key, 0.0)
                    if duration >= self.required_seconds and (now - last_alert) >= self.cooldown_seconds:
                        if session_id:
                            if db is None:
                                db = SessionLocal()
                            
                            student_name = face.get("name", "Student")
                            usn = face.get("usn", student_key)
                            student_id = face.get("student_id")

                            event_label = "Head Down" if smoothed_state == "HEAD_DOWN" else "Poor Posture"
                            details = f"{student_name} - Continuous {event_label.lower()} ({round(duration, 1)}s)"

                            evt = BehaviourEvent(
                                session_id=session_id,
                                student_id=student_id,
                                usn=usn,
                                student_name=student_name,
                                subject=face.get("subject"),
                                section=face.get("section"),
                                event_type="posture",
                                posture_type=smoothed_state,
                                duration=round(duration, 1),
                                confidence=conf,
                                timestamp=np.datetime64('now').astype(object),
                                details=details,
                                status="confirmed"
                            )
                            db.add(evt)
                            
                            sess_obj = db.query(SessionModel).filter(SessionModel.id == session_id).first()
                            if sess_obj:
                                sess_obj.alert_count = (sess_obj.alert_count or 0) + 1

                            db.commit()
                            self.student_last_alert[student_key] = now

                else:
                    self.student_poor_start[student_key] = None
                    duration = 0.0

                student_postures[student_key] = {
                    "posture": smoothed_state,
                    "confidence": conf,
                    "duration": round(duration, 1)
                }

            if db is not None:
                db.close()

        except Exception as err:
            if db is not None:
                db.close()
            print(f"[!] Posture processing error inside loop: {err}")

        # Update thread-safe output results
        with self.lock:
            self.latest_results = {
                "student_postures": student_postures,
                "class_posture_stats": counts
            }

    def stop(self):
        self.running = False
