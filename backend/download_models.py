import os
import urllib.request
import sys

MODELS = {
    "face_detection_yunet_2023mar.onnx": "https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx",
    "face_recognition_sface_2021dec.onnx": "https://github.com/opencv/opencv_zoo/raw/main/models/face_recognition_sface/face_recognition_sface_2021dec.onnx",
    "object_detection_nanodet_2022nov.onnx": "https://github.com/opencv/opencv_zoo/raw/main/models/object_detection_nanodet/object_detection_nanodet_2022nov.onnx",
    "face_landmarker.task": "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task",
    "efficientdet_lite0.tflite": "https://storage.googleapis.com/mediapipe-models/object_detector/efficientdet_lite0/float32/1/efficientdet_lite0.tflite"
}

def download_models(models_dir: str = None):
    if models_dir is None:
        models_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models")
    
    os.makedirs(models_dir, exist_ok=True)
    
    print(f"[+] Target models directory: {models_dir}")
    
    for filename, url in MODELS.items():
        dest_path = os.path.join(models_dir, filename)
        if os.path.exists(dest_path) and os.path.getsize(dest_path) > 1000:
            print(f"[OK] {filename} already exists ({os.path.getsize(dest_path)} bytes). Skipping download.")
            continue
        
        print(f"[...] Downloading {filename} from {url}...")
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req) as resp, open(dest_path, 'wb') as f:
                data = resp.read()
                f.write(data)
            print(f"[OK] Successfully downloaded {filename} ({os.path.getsize(dest_path)} bytes)")
        except Exception as e:
            print(f"[X] Failed to download {filename}: {e}", file=sys.stderr)

if __name__ == "__main__":
    download_models()
