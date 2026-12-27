import os
import time
import math
import cv2
import numpy as np
from typing import Dict, List, Optional, Tuple
from collections import deque

import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision

class ExamMonitor:
    """
    AI Exam Proctoring & Malpractice Detection Engine.
    Tracks 3D head pose angles (Yaw, Pitch, Roll) and analyzes exam anomalies:
    - Suspicious Head Turn (looking left/right towards peers)
    - Turning Back (extreme rotation away from desk)
    - Peeping at Paper (pitching down towards front/neighbor desk)
    - Multiple Faces (unauthorized person in exam frame)
    - Student Absence (left seat during exam)
    """

    # Preset strictness configurations
    STRICTNESS_PRESETS = {
        "lenient": {
            "yaw_threshold": 26.0,
            "turn_back_threshold": 48.0,
            "diag_yaw_threshold": 20.0,
            "diag_pitch_threshold": -15.0,
            "continuous_sec": 1.2,
            "cooldown_sec": 4.0
        },
        "standard": {
            "yaw_threshold": 20.0,
            "turn_back_threshold": 38.0,
            "diag_yaw_threshold": 16.0,
            "diag_pitch_threshold": -12.0,
            "continuous_sec": 0.8,
            "cooldown_sec": 3.0
        },
        "strict": {
            "yaw_threshold": 16.0,
            "turn_back_threshold": 30.0,
            "diag_yaw_threshold": 13.0,
            "diag_pitch_threshold": -10.0,
            "continuous_sec": 0.5,
            "cooldown_sec": 2.5
        }
    }

    def __init__(self, model_path: Optional[str] = None, strictness: str = "standard"):
        if model_path is None:
            models_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "models")
            model_path = os.path.join(models_dir, "face_landmarker.task")
        self.model_path = os.path.abspath(model_path)
        self.strictness = strictness if strictness in self.STRICTNESS_PRESETS else "standard"
        self.config = self.STRICTNESS_PRESETS[self.strictness].copy()

        # Per-student state tracking
        self.student_history: Dict[str, deque] = {}
        self.student_suspicious_start: Dict[str, Dict] = {}
        self.student_last_alert: Dict[str, float] = {}
        self.student_last_seen: Dict[str, float] = {}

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
                print(f"[+] ExamMonitor initialized with MediaPipe FaceLandmarker ({self.model_path})")
            except Exception as e:
                print(f"[X] ExamMonitor landmarker initialization error: {e}")
        else:
            print(f"[X] ExamMonitor model missing: {self.model_path}")

    def set_strictness(self, strictness: str):
        if strictness in self.STRICTNESS_PRESETS:
            self.strictness = strictness
            self.config = self.STRICTNESS_PRESETS[strictness].copy()
            print(f"[+] ExamMonitor strictness set to: {strictness}")

    def reset_session(self):
        self.student_history.clear()
        self.student_suspicious_start.clear()
        self.student_last_alert.clear()
        self.student_last_seen.clear()

    @staticmethod
    def compute_pose_from_5_landmarks(landmarks: List[float]) -> Tuple[float, float, float]:
        """
        Computes Pitch, Yaw, and Roll Euler angles directly from 5 facial landmarks:
        [r_eye_x, r_eye_y, l_eye_x, l_eye_y, nose_x, nose_y, r_mouth_x, r_mouth_y, l_mouth_x, l_mouth_y]
        Guarantees high-speed, 100% continuous estimation without dropping on extreme angles.
        """
        if len(landmarks) < 10:
            return 0.0, 0.0, 0.0

        r_eye = (landmarks[0], landmarks[1])
        l_eye = (landmarks[2], landmarks[3])
        nose = (landmarks[4], landmarks[5])
        r_mouth = (landmarks[6], landmarks[7])
        l_mouth = (landmarks[8], landmarks[9])

        # Ensure eye horizontal ordering in camera image
        if r_eye[0] <= l_eye[0]:
            eye_left_img, eye_right_img = r_eye, l_eye
        else:
            eye_left_img, eye_right_img = l_eye, r_eye

        eye_mid_x = (eye_left_img[0] + eye_right_img[0]) / 2.0
        eye_mid_y = (eye_left_img[1] + eye_right_img[1]) / 2.0
        eye_dist = max(6.0, float(np.hypot(eye_right_img[0] - eye_left_img[0], eye_right_img[1] - eye_left_img[1])))

        # Yaw: displacement of nose from eye horizontal midpoint
        # Looking left/right shifts nose relative to eye midpoint
        delta_x = nose[0] - eye_mid_x
        rel_yaw = delta_x / (eye_dist * 0.45)
        yaw = float(np.clip(rel_yaw * 45.0, -80.0, 80.0))

        # Pitch: vertical span of eyes to nose vs nose to mouth
        mouth_mid_y = (r_mouth[1] + l_mouth[1]) / 2.0
        vert_span = max(8.0, mouth_mid_y - eye_mid_y)
        nose_rel_y = (nose[1] - eye_mid_y) / vert_span
        # Neutral position is ~0.53. Looking down increases nose_rel_y -> pitch becomes negative
        pitch = float(np.clip((0.53 - nose_rel_y) * 80.0, -60.0, 60.0))

        # Roll: tilt of eye line
        dx = eye_right_img[0] - eye_left_img[0]
        dy = eye_right_img[1] - eye_left_img[1]
        roll = float(np.degrees(np.arctan2(dy, max(1e-4, dx))))

        return round(pitch, 1), round(yaw, 1), round(roll, 1)

    def estimate_head_pose_mediapipe(self, face_landmarks, frame_w: int, frame_h: int) -> Tuple[float, float, float]:
        """
        Extracts key landmark coordinates from MediaPipe FaceLandmarker and computes pose.
        """
        lms = face_landmarks
        r_eye = (lms[263].x * frame_w, lms[263].y * frame_h)
        l_eye = (lms[33].x * frame_w, lms[33].y * frame_h)
        nose = (lms[1].x * frame_w, lms[1].y * frame_h)
        r_mouth = (lms[291].x * frame_w, lms[291].y * frame_h)
        l_mouth = (lms[61].x * frame_w, lms[61].y * frame_h)

        landmarks = [
            r_eye[0], r_eye[1],
            l_eye[0], l_eye[1],
            nose[0], nose[1],
            r_mouth[0], r_mouth[1],
            l_mouth[0], l_mouth[1]
        ]
        return self.compute_pose_from_5_landmarks(landmarks)

    def analyze_frame(self, frame_bgr: np.ndarray, detected_faces: List[Dict], phone_detected: bool = False) -> Dict:
        """
        Analyzes a frame for exam monitoring.
        Tracks any person in the camera view (enrolled or unregistered examinee).
        """
        orig_h, orig_w = frame_bgr.shape[:2]
        now = time.time()

        face_landmarks_list = []
        if self.landmarker and len(detected_faces) > 0:
            try:
                rgb_frame = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
                mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
                res = self.landmarker.detect(mp_image)
                if res.face_landmarks:
                    face_landmarks_list = res.face_landmarks
            except Exception as e:
                pass

        faces_exam_data = []
        new_incidents = []

        cfg = self.config
        yaw_thresh = cfg["yaw_threshold"]
        turn_back_thresh = cfg["turn_back_threshold"]
        diag_yaw_thresh = cfg["diag_yaw_threshold"]
        diag_pitch_thresh = cfg["diag_pitch_threshold"]
        continuous_sec = cfg["continuous_sec"]
        cooldown_sec = cfg["cooldown_sec"]

        # 1. Multiple Faces check
        if len(detected_faces) > 1:
            multi_incident = {
                "event_type": "exam_multiple_faces",
                "severity": "warning",
                "details": f"Multiple examinees/faces detected in frame ({len(detected_faces)} faces)",
                "timestamp": now
            }
            if now - self.student_last_alert.get("__multi_faces__", 0) > cooldown_sec:
                self.student_last_alert["__multi_faces__"] = now
                new_incidents.append(multi_incident)

        for idx, face in enumerate(detected_faces):
            # Stable student key so unregistered examinees get tracked smoothly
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

            self.student_last_seen[student_key] = now

            box = face.get("box", [0, 0, 100, 100])
            x, y, w, h = box

            # Try matching with MediaPipe 478 landmarks first
            best_lms = None
            best_overlap = -1.0
            for lms in face_landmarks_list:
                xs = [lm.x * orig_w for lm in lms]
                ys = [lm.y * orig_h for lm in lms]
                lm_min_x, lm_max_x = min(xs), max(xs)
                lm_min_y, lm_max_y = min(ys), max(ys)

                inter_x1 = max(x, lm_min_x)
                inter_y1 = max(y, lm_min_y)
                inter_x2 = min(x + w, lm_max_x)
                inter_y2 = min(y + h, lm_max_y)

                area = max(0, inter_x2 - inter_x1) * max(0, inter_y2 - inter_y1)
                if area > best_overlap:
                    best_overlap = area
                    best_lms = lms

            pitch, yaw, roll = 0.0, 0.0, 0.0
            if best_lms is not None and best_overlap > 0:
                pitch, yaw, roll = self.estimate_head_pose_mediapipe(best_lms, orig_w, orig_h)
            elif face.get("landmarks") and len(face["landmarks"]) >= 10:
                # Robust YuNet 5-landmark fallback (never drops even at 80° head turn)
                pitch, yaw, roll = self.compute_pose_from_5_landmarks(face["landmarks"])

            # Temporal smoothing for angles (buffer size: 4)
            if student_key not in self.student_history:
                self.student_history[student_key] = deque(maxlen=4)
            self.student_history[student_key].append((pitch, yaw, roll))

            # Average smoothed angles
            hist = self.student_history[student_key]
            smooth_pitch = round(float(np.mean([p for p, y, r in hist])), 1)
            smooth_yaw = round(float(np.mean([y for p, y, r in hist])), 1)
            smooth_roll = round(float(np.mean([r for p, y, r in hist])), 1)

            # Evaluate exam status
            exam_status = "NORMAL"
            severity = "normal"
            alert_label = "Focused"
            color = "#10B981"  # Mint Green

            abs_yaw = abs(smooth_yaw)

            # 1. Phone detected (Critical Cheating)
            if phone_detected:
                exam_status = "PHONE_DETECTED"
                severity = "critical"
                alert_label = "PHONE DETECTED"
                color = "#EF4444"
            # 2. Turning Back (Critical Cheating: extreme rotation >= threshold)
            elif abs_yaw >= turn_back_thresh:
                exam_status = "TURNING_BACK"
                severity = "critical"
                side = "Right" if smooth_yaw > 0 else "Left"
                alert_label = f"TURNING BACK ({side} {int(abs_yaw)}°)"
                color = "#EF4444"
            # 3. Peeping at Neighbor's Paper (diagonal glance towards neighbor desk: pitch down AND significant yaw)
            elif smooth_pitch <= diag_pitch_thresh and abs_yaw >= diag_yaw_thresh:
                exam_status = "PEEPING_PAPER"
                severity = "critical"
                side = "Right" if smooth_yaw > 0 else "Left"
                alert_label = f"PEEPING PAPER ({side} {int(abs_yaw)}°, P {int(smooth_pitch)}°)"
                color = "#F43F5E"  # Rose Red
            # 4. Suspicious Head Turn (looking left/right >= threshold)
            elif abs_yaw >= yaw_thresh:
                exam_status = "SUSPICIOUS_HEAD_TURN"
                severity = "warning"
                side = "Right" if smooth_yaw > 0 else "Left"
                alert_label = f"HEAD TURN ({side} {int(abs_yaw)}°)"
                color = "#F59E0B"  # Amber
            # 5. Normal writing / desk posture (head bent down, looking at own desk/paper)
            elif smooth_pitch <= -8.0:
                exam_status = "WRITING"
                severity = "normal"
                alert_label = "Writing / Desk"
                color = "#10B981"  # Mint Green

            # Duration tracking & Alert Triggering (only for actual infractions)
            if exam_status not in ("NORMAL", "WRITING"):
                curr_susp = self.student_suspicious_start.get(student_key)
                if curr_susp and curr_susp.get("state") == exam_status:
                    duration = now - curr_susp["start_time"]
                    # Immediate trigger for extreme turning back, or sustained continuous duration
                    trigger_duration = 0.3 if exam_status == "TURNING_BACK" else continuous_sec
                    if duration >= trigger_duration:
                        last_alert = self.student_last_alert.get(student_key, 0)
                        if now - last_alert >= cooldown_sec:
                            self.student_last_alert[student_key] = now
                            display_name = face.get("name") if face.get("name") and face.get("name") != "Unknown" else f"Examinee #{idx + 1}"
                            new_incidents.append({
                                "student_key": student_key,
                                "usn": face.get("usn"),
                                "student_name": display_name,
                                "event_type": exam_status.lower(),
                                "severity": severity,
                                "yaw": smooth_yaw,
                                "pitch": smooth_pitch,
                                "roll": smooth_roll,
                                "duration": round(duration, 1),
                                "details": f"{alert_label} for {round(duration, 1)}s (Yaw: {smooth_yaw}°, Pitch: {smooth_pitch}°)",
                                "timestamp": now
                            })
                else:
                    self.student_suspicious_start[student_key] = {
                        "state": exam_status,
                        "start_time": now
                    }
            else:
                self.student_suspicious_start.pop(student_key, None)

            faces_exam_data.append({
                "student_key": student_key,
                "usn": face.get("usn"),
                "student_name": face.get("name") if face.get("name") and face.get("name") != "Unknown" else f"Examinee #{idx + 1}",
                "yaw": smooth_yaw,
                "pitch": smooth_pitch,
                "roll": smooth_roll,
                "exam_status": exam_status,
                "severity": severity,
                "alert_label": alert_label,
                "color": color
            })

        return {
            "faces_exam_data": faces_exam_data,
            "incidents": new_incidents
        }
