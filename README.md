# Smart Attendance & Student Behaviour Monitoring System

A high-performance, full-stack web application designed for real-time classroom camera analysis, automated attendance marking, phone usage detection, and drowsiness monitoring.

---

## Technical Stack

- **Frontend**: React (Vite), Tailwind CSS, WebSocket client, `lucide-react` icons
- **Backend**: Python, FastAPI, WebSockets (`websockets`)
- **Face Engine**: OpenCV `cv2.FaceDetectorYN` (YuNet) + `cv2.FaceRecognizerSF` (SFace) with precomputed cosine roster matching
- **Phone Detection**: OpenCV DNN ONNX model (`object_detection_nanodet_2022nov.onnx`)
- **Drowsiness Monitoring**: Eye Aspect Ratio (EAR) computation with sliding consecutive-frame window tracking to prevent blink false positives
- **Database**: SQLite (SQLAlchemy schema, easily swappable to Postgres)
- **Exports**: PDF reports (ReportLab) and CSV attendance & behavior logs

---

## Directory Structure

```
/frontend       — React + Vite + Tailwind control room UI
/backend
  /app
    server.py       — FastAPI app, WebSocket stream endpoint, REST APIs, PDF/CSV exporters
    detector.py      — YuNet + SFace face engine, single-slot frame queue helper
    behaviour.py     — Drowsiness (EAR) & cell phone detection engines
    db.py            — SQLite database models (Students, Sessions, Attendance, Events)
    auth.py          — Teacher authentication (JWT & password hashing)
  /models          — Pre-trained ONNX models (YuNet, SFace, NanoDet)
  download_models.py — Automated ONNX model downloader script
  requirements.txt
README.md
```

---

## Quick Start & Setup Guide

### 1. Backend Setup

1. **Install Python Dependencies**:
   ```bash
   cd backend
   pip install -r requirements.txt
   ```

2. **Download Pre-trained ONNX Models**:
   Run the automated downloader script to fetch official OpenCV Zoo models (`YuNet`, `SFace`, `NanoDet`):
   ```bash
   python download_models.py
   ```

3. **Launch FastAPI Server**:
   ```bash
   uvicorn app.server:app --host 0.0.0.0 --port 8000 --reload
   ```
   - The backend starts at `http://localhost:8000`.
   - Default teacher credentials (`admin` / `admin123`) are automatically seeded on startup.

---

### 2. Frontend Setup

1. **Install Node Dependencies**:
   ```bash
   cd frontend
   npm install
   ```

2. **Start Vite Dev Server**:
   ```bash
   npm run dev
   ```
   - Access the control room UI at `http://localhost:5173`.

---

## Critical Performance & Latency-Reduction Architecture

To maintain smooth 30+ FPS video performance and sub-50ms round-trip latency without video lag:

1. **Single-Slot Frame Queue**:
   - The backend utilizes a thread-safe `SingleSlotFrameQueue`. When incoming camera frames arrive faster than processing speed, stale unhandled frames are immediately dropped so the backend never builds up a frame backlog.

2. **Client-Side Frame Downscaling & Compression**:
   - The React frontend downscales camera frames to ~480px JPEG @ ~10 FPS before transmitting over WebSocket.

3. **Detection Interleaving & Box Reuse**:
   - YuNet face detection runs on a ~320x240 downscaled resolution every 2nd frame. Bounding boxes are scaled back up to full video dimensions and cached on intermediate frames so video motion remains smooth.

4. **Precomputed Roster Face Embeddings**:
   - Student 128-d SFace embeddings are computed once during enrollment and cached in memory. Per frame, the system only computes the embedding of newly detected faces and compares them via high-speed cosine similarity.

5. **JSON Metadata Transport**:
   - The WebSocket endpoint only returns lightweight JSON metadata (bounding box coordinates, student names, USNs, reticle colors, and latency metrics) rather than re-streaming annotated video frames back to the client.

6. **Measurable Round-Trip Latency**:
   - The frontend includes client timestamps (`t_sent`) in WS payloads and calculates real-time round-trip latency (`ms`), displayed prominently in the top control room navbar.
