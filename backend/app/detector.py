import os
import cv2
import numpy as np
import threading
import time
from typing import List, Dict, Tuple, Optional

class YuNetSFaceEngine:
    def __init__(self, models_dir: Optional[str] = None):
        if models_dir is None:
            models_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "models")

        self.yunet_path = os.path.join(models_dir, "face_detection_yunet_2023mar.onnx")
        self.sface_path = os.path.join(models_dir, "face_recognition_sface_2021dec.onnx")

        if not os.path.exists(self.yunet_path) or not os.path.exists(self.sface_path):
            raise FileNotFoundError(f"ONNX model files missing in {models_dir}. Please run download_models.py")

        # Initialize YuNet Face Detector with optimal score threshold (0.40)
        self.detector = cv2.FaceDetectorYN.create(
            model=self.yunet_path,
            config="",
            input_size=(480, 360),
            score_threshold=0.40,
            nms_threshold=0.3,
            top_k=5000
        )

        # Initialize SFace Face Recognizer
        self.recognizer = cv2.FaceRecognizerSF.create(
            model=self.sface_path,
            config=""
        )

        self.roster_cache: List[Dict] = []
        self._lock = threading.Lock()
        self.cosine_threshold = 0.395  # Tightened threshold to reduce false positives (SFace benchmark: 0.363)

    def update_roster_cache(self, students: List[Dict]):
        """
        Cache student face embeddings in memory to avoid recalculating whole roster per frame.
        """
        cached = []
        for s in students:
            emb = s.get("embedding")
            if isinstance(emb, list):
                emb = np.array(emb, dtype=np.float32)
            if isinstance(emb, np.ndarray) and emb.size == 128:
                emb = np.ascontiguousarray(emb, dtype=np.float32).reshape(1, 128)
                cached.append({
                    "id": s["id"],
                    "name": s["name"],
                    "usn": s["usn"],
                    "embedding": emb
                })
        
        with self._lock:
            self.roster_cache = cached
        print(f"[+] YuNetSFaceEngine updated roster cache: {len(self.roster_cache)} active student embeddings")

    def extract_embedding_from_photo(self, image_bgr: np.ndarray) -> Tuple[bool, Optional[np.ndarray], str, Optional[List[int]]]:
        """
        Enrollment helper: detects single face in frontal photo and extracts 128-d SFace embedding.
        """
        h, w = image_bgr.shape[:2]
        self.detector.setInputSize((w, h))
        
        _, faces = self.detector.detect(image_bgr)
        if faces is None or len(faces) == 0:
            return False, None, "No face detected in the photo. Please upload a clear frontal photo.", None

        if len(faces) > 1:
            faces = sorted(faces, key=lambda f: f[2] * f[3], reverse=True)

        face_data = faces[0]
        box = [int(face_data[0]), int(face_data[1]), int(face_data[2]), int(face_data[3])]

        aligned_face = self.recognizer.alignCrop(image_bgr, face_data)
        embedding = self.recognizer.feature(aligned_face)

        return True, embedding, "Face successfully enrolled", box

    def detect_and_recognize_faces(
        self, frame_bgr: np.ndarray, detect_size: Tuple[int, int] = (480, 360)
    ) -> List[Dict]:
        """
        Performs high-speed YuNet face detection on the incoming frame and matches
        detected faces against precomputed roster embeddings using SFace cosine similarity.
        """
        orig_h, orig_w = frame_bgr.shape[:2]
        self.detector.setInputSize((orig_w, orig_h))

        _, faces = self.detector.detect(frame_bgr)
        if faces is None or len(faces) == 0:
            return []

        results = []
        with self._lock:
            active_roster = list(self.roster_cache)

        for face in faces:
            score = float(face[14])
            if score < 0.45:
                continue

            box_x = max(0, int(face[0]))
            box_y = max(0, int(face[1]))
            box_w = int(face[2])
            box_h = int(face[3])

            # Ensure minimum face size to avoid random speck noise
            if box_w < 25 or box_h < 25:
                continue

            # Extract SFace embedding for this face
            try:
                aligned_face = self.recognizer.alignCrop(frame_bgr, face)
                face_emb = np.ascontiguousarray(
                    self.recognizer.feature(aligned_face), dtype=np.float32
                ).reshape(1, 128)

                best_match = None
                best_sim = -1.0
                second_best_sim = -1.0

                for student in active_roster:
                    sim = self.recognizer.match(face_emb, student["embedding"], cv2.FaceRecognizerSF_FR_COSINE)
                    if sim > best_sim:
                        second_best_sim = best_sim
                        best_sim = sim
                        best_match = student
                    elif sim > second_best_sim:
                        second_best_sim = sim

                # Match strictly against threshold; also reject ambiguous matches
                effective_threshold = self.cosine_threshold
                ambiguous = (second_best_sim > 0 and (best_sim - second_best_sim) < 0.02 and best_sim < 0.52)

                if best_match and best_sim >= effective_threshold and not ambiguous:
                    matched_student_id = best_match["id"]
                    matched_name = best_match["name"]
                    matched_usn = best_match["usn"]
                    recognized = True
                else:
                    matched_student_id = None
                    matched_name = "Unknown"
                    matched_usn = "N/A"
                    recognized = False

                landmarks_list = [float(face[i]) for i in range(4, 14)]

                results.append({
                    "box": [box_x, box_y, box_w, box_h],
                    "landmarks": landmarks_list,
                    "student_id": matched_student_id,
                    "name": matched_name,
                    "usn": matched_usn,
                    "recognized": recognized,
                    "similarity": round(float(best_sim), 3),
                    "confidence": round(score, 3)
                })

            except Exception as e:
                print(f"[!] Face recognition error: {e}")
                landmarks_list = [float(face[i]) for i in range(4, 14)] if len(face) >= 14 else []
                results.append({
                    "box": [box_x, box_y, box_w, box_h],
                    "landmarks": landmarks_list,
                    "student_id": None,
                    "name": "Unknown",
                    "usn": "N/A",
                    "recognized": False,
                    "similarity": 0.0,
                    "confidence": round(score, 3)
                })

        return results


class SingleSlotFrameQueue:
    """
    Background single-slot queue to guarantee 0 backlog lag.
    """
    def __init__(self):
        self.frame_data = None
        self.condition = threading.Condition()

    def put(self, item):
        with self.condition:
            self.frame_data = item
            self.condition.notify()

    def get(self, timeout=0.1):
        with self.condition:
            if self.frame_data is None:
                self.condition.wait(timeout=timeout)
            item = self.frame_data
            self.frame_data = None
            return item
