import os
import cv2
import time
import numpy as np
from typing import List, Dict, Tuple, Optional

import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision

class DrowsinessDetector:
    """
    Detects student drowsiness and sleeping using MediaPipe FaceLandmarker Eye Aspect Ratio (EAR).
    Tracks continuous eyes closed duration per student. Triggers drowsiness/sleep alert ONLY if
    eyes remain closed continuously for >= 3.0 seconds.
    """
    def __init__(self, model_path: Optional[str] = None, ear_threshold: float = 0.20, required_seconds: float = 3.0):
        if model_path is None:
            models_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "models")
            model_path = os.path.join(models_dir, "face_landmarker.task")

        self.model_path = os.path.abspath(model_path)
        self.ear_threshold = ear_threshold
        self.required_seconds = required_seconds  # Must be eyes closed for 3.0 seconds
        self.student_eyes_closed_start: Dict[str, Optional[float]] = {}
        self.student_last_ear: Dict[str, float] = {}
        self._last_frame_id: Optional[int] = None
        self._cached_landmarks_result = None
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
                print(f"[+] DrowsinessDetector initialized: 3-second continuous eyes closed requirement ({self.model_path})")
            except Exception as e:
                print(f"[X] Failed to initialize MediaPipe FaceLandmarker: {e}")
        else:
            print(f"[X] face_landmarker.task model missing: {self.model_path}")

    def _compute_eye_aspect_ratio_from_landmarks(self, landmarks, v1_top, v1_bot, v2_top, v2_bot, h_left, h_right) -> float:
        p_v1_top = np.array([landmarks[v1_top].x, landmarks[v1_top].y])
        p_v1_bot = np.array([landmarks[v1_bot].x, landmarks[v1_bot].y])
        p_v2_top = np.array([landmarks[v2_top].x, landmarks[v2_top].y])
        p_v2_bot = np.array([landmarks[v2_bot].x, landmarks[v2_bot].y])
        p_h_left = np.array([landmarks[h_left].x, landmarks[h_left].y])
        p_h_right = np.array([landmarks[h_right].x, landmarks[h_right].y])

        dist_v1 = np.linalg.norm(p_v1_top - p_v1_bot)
        dist_v2 = np.linalg.norm(p_v2_top - p_v2_bot)
        dist_h = np.linalg.norm(p_h_left - p_h_right)

        if dist_h < 1e-6:
            return 0.25
        return float((dist_v1 + dist_v2) / (2.0 * dist_h))

    def process_student_drowsiness(self, frame_bgr: np.ndarray, face_info: Dict, frame_idx: Optional[int] = None) -> Tuple[bool, float]:
        student_key = str(face_info.get("student_id") or face_info.get("usn") or face_info.get("name"))
        box = face_info["box"]  # [x, y, w, h]
        x, y, w, h = box

        orig_h, orig_w = frame_bgr.shape[:2]

        avg_ear = self.student_last_ear.get(student_key, 0.25)
        found_landmarks = False

        if self.landmarker is not None:
            try:
                # If new frame index provided, recompute every 2nd frame; otherwise reuse cached frame result
                if frame_idx is not None and frame_idx != self._last_frame_id:
                    self._last_frame_id = frame_idx
                    if frame_idx % 2 == 0 or self._cached_landmarks_result is None:
                        rgb_frame = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
                        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
                        self._cached_landmarks_result = self.landmarker.detect(mp_image)
                elif frame_idx is None and self._cached_landmarks_result is None:
                    rgb_frame = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
                    mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
                    self._cached_landmarks_result = self.landmarker.detect(mp_image)

                result = self._cached_landmarks_result
                if result and result.face_landmarks and len(result.face_landmarks) > 0:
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
                        found_landmarks = True
                        ear_left = self._compute_eye_aspect_ratio_from_landmarks(best_landmarks, 160, 144, 158, 153, 33, 133)
                        ear_right = self._compute_eye_aspect_ratio_from_landmarks(best_landmarks, 385, 380, 387, 373, 362, 263)
                        avg_ear = float((ear_left + ear_right) / 2.0)
                        self.student_last_ear[student_key] = avg_ear

            except Exception as e:
                print(f"[!] Drowsiness processing error: {e}")

        # Fallback eye pixel standard deviation check
        if not found_landmarks:
            x_c = max(0, min(x, orig_w - 1))
            y_c = max(0, min(y, orig_h - 1))
            w_c = max(1, min(w, orig_w - x_c))
            h_c = max(1, min(h, orig_h - y_c))
            face_roi = frame_bgr[y_c:y_c+h_c, x_c:x_c+w_c]
            if face_roi.size > 0:
                eye_roi = face_roi[int(h_c*0.2):int(h_c*0.45), :]
                if eye_roi.size > 0:
                    gray_eye = cv2.cvtColor(eye_roi, cv2.COLOR_BGR2GRAY)
                    std_dev = float(np.std(gray_eye))
                    if std_dev < 18.0:
                        avg_ear = 0.12

        # -----------------------------------------------------------------------
        # 3.0-Second Continuous Eyes Closed Time Tracking
        # -----------------------------------------------------------------------
        now = time.time()

        if avg_ear < self.ear_threshold:
            if student_key not in self.student_eyes_closed_start or self.student_eyes_closed_start[student_key] is None:
                self.student_eyes_closed_start[student_key] = now

            closed_duration = now - self.student_eyes_closed_start[student_key]
            is_drowsy = (closed_duration >= self.required_seconds)
        else:
            self.student_eyes_closed_start[student_key] = None
            is_drowsy = False

        return is_drowsy, round(avg_ear, 3)

    def reset_student(self, student_key: str):
        if student_key in self.student_eyes_closed_start:
            del self.student_eyes_closed_start[student_key]


class PhoneDetector:
    """
    Detects cell phones in classroom frames using MediaPipe ObjectDetector (EfficientDet-Lite0).
    Returns precise bounding boxes for cell phones with high accuracy.
    """
    def __init__(self, model_path: Optional[str] = None, score_threshold: float = 0.20):
        if model_path is None:
            models_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "models")
            model_path = os.path.join(models_dir, "efficientdet_lite0.tflite")

        self.model_path = os.path.abspath(model_path)
        self.score_threshold = score_threshold
        self.detector = None

        if os.path.exists(self.model_path):
            try:
                base_options = python.BaseOptions(model_asset_path=self.model_path)
                options = vision.ObjectDetectorOptions(
                    base_options=base_options,
                    score_threshold=self.score_threshold,
                    max_results=6
                )
                self.detector = vision.ObjectDetector.create_from_options(options)
                print(f"[+] PhoneDetector initialized with MediaPipe ObjectDetector ({self.model_path})")
            except Exception as e:
                print(f"[X] Failed to initialize MediaPipe ObjectDetector: {e}")
        else:
            print(f"[X] Object detector model file missing: {self.model_path}")

    def detect_phones(self, frame_bgr: np.ndarray) -> List[Dict]:
        if self.detector is None:
            return []

        orig_h, orig_w = frame_bgr.shape[:2]

        results = []
        try:
            rgb_frame = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
            detection_result = self.detector.detect(mp_image)

            for det in detection_result.detections:
                for cat in det.categories:
                    cat_name = cat.category_name.lower()
                    if cat_name in ["cell phone", "phone", "mobile phone", "telephone"] or "phone" in cat_name:
                        bbox = det.bounding_box
                        x = max(0, int(bbox.origin_x))
                        y = max(0, int(bbox.origin_y))
                        w = min(int(bbox.width), orig_w - x)
                        h = min(int(bbox.height), orig_h - y)

                        if w > 10 and h > 10:
                            results.append({
                                "box": [x, y, w, h],
                                "confidence": round(float(cat.score), 3),
                                "label": "PHONE",
                                "color": "#EC4899"
                            })

        except Exception as e:
            print(f"[!] Phone detection error: {e}")

        return results
