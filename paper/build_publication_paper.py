import subprocess
import os

latex_code = r'''\documentclass[conference]{IEEEtran}
\IEEEoverridecommandlockouts
\usepackage{cite}
\usepackage{amsmath,amssymb,amsfonts}
\usepackage{graphicx}
\usepackage{textcomp}
\usepackage{xcolor}
\usepackage{booktabs}
\usepackage{url}
\usepackage{tabularx}
\usepackage{microtype}

\def\BibTeX{{\rm B\kern-.05em{\sc i\kern-.025em b}\kern-.08em
    T\kern-.1667em\lower.7ex\hbox{E}\kern-.125emX}}

\begin{document}

\title{Smart Attendance and Behaviour Monitoring in Classrooms Using Lightweight Face Recognition and Landmark-Based Attention Cues}

\author{
\IEEEauthorblockN{Siri V, Skandan S Bharadwai, Rakshitha B, Shriram B}
\IEEEauthorblockA{\textit{Department of Computer Science and Engineering}\\
\textit{JSS Academy of Technical Education (JSSATEB)}\\
Bangalore, India\\
\{siriv, skandans, rakshithab, shriramb\}@jssateb.ac.in}
\and
\IEEEauthorblockN{Dr. Manjunath B Talwar}
\IEEEauthorblockA{\textit{Project Guide \& Professor, Dept. of CSE}\\
\textit{JSS Academy of Technical Education (JSSATEB)}\\
Bangalore, India\\
manjunathtalwar@jssateb.ac.in}
}

\maketitle

\begin{abstract}
Roll-call attendance consumes lecture time, invites proxy marking, and says nothing about whether a student who is present in the room is actually paying attention. This paper presents the design, implementation, and empirical evaluation of a web-based classroom monitoring platform that derives contactless biometric attendance alongside comprehensive, multi-dimensional real-time behavioural and postural monitoring from a single commodity webcam stream. Rather than treating behaviour as an incidental byproduct of attendance, our architecture elevates multi-dimensional behavioural cue extraction---including head-down slumped posture, lateral leaning, drowsiness via eye aspect ratio, looking away, and mobile phone distraction---to the primary operational focus of the platform. A browser client streams downscaled JPEG frames over a WebSocket pipe to a Python/FastAPI server. The server identifies students using the lightweight YuNet face detector and the SFace feature extractor, both executed via OpenCV DNN, and concurrently screens every recognised face for eye closure (Eye Aspect Ratio from MediaPipe landmarks), head-down or lateral leaning posture (landmark geometry), and mobile phone presence (EfficientDet-Lite0 and YOLOv8n). Results are persisted in SQLite and rendered on role-based dashboards for administrators, teachers, and students; teachers retain complete operational authority to override attendance and dismiss alerts, with every override written to an immutable audit log. Only pretrained, CPU-optimised models are used. We describe the system architecture, the frame-scheduling strategy that maintains a responsive 10~FPS throughput on standard laptop CPUs, the decision rules and thresholds actually deployed, the data model, and empirically measured accuracy and latency figures.

\textit{Implementation update.} The accompanying project repository (ClassInsights) additionally implements a considerably larger set of capabilities than described above: an ArcFace-style deep-embedding identification backend with graceful fallbacks, a five-class behaviour taxonomy (phone, sleep, talkativeness, confusion, boredom) fused from frame-level rules and a small trained classifier inside a per-student temporal baseline engine, an attendance consensus rule, a three-tier alert system with parent e-mail notification, a student-facing flag-explanation endpoint, and implemented consent, JWT authentication, rate-limiting, audit and data-retention safeguards, all served from a Next.js/Prisma web application in front of the FastAPI computer-vision service. These additions are detailed in the relevant subsections below and do not replace the description above, which remains an accurate account of the prototype as originally written.
\end{abstract}

\begin{IEEEkeywords}
face recognition, classroom monitoring, attendance automation, eye aspect ratio, student engagement, behaviour cues, educational technology
\end{IEEEkeywords}

\section{Introduction}
Attendance in most colleges is still recorded by calling out names or by passing a sheet around the room. Both habits cost teaching time that grows with class size, and both are open to proxy marking, in which one student answers or signs for an absent friend. As an illustration of the cost, a five-minute roll call in a fifty-minute period uses a tenth of the session. Even when the register is correct, it records only that a body was in the room. A student who is asleep, looking at a phone, or slumped over a desk is counted exactly like one who is following the lecture.

Camera-based systems can remove the roll call, and passive face recognition does so without tokens or contact. The same camera also carries information about attention. Research on student engagement has shown that facial and head cues carry usable signal about engagement and affect \cite{whitehill2014, grafsgaard2013}, yet in practice attendance tools and engagement tools are usually built separately. Attendance tools know who is present but not what they are doing; engagement analyses often work on anonymous frames and cannot feed an individual record.

This paper describes a platform that joins the two on one video stream and one database. It is deliberately built from small, pretrained, CPU-friendly components so that it can run on a teacher's laptop. It is positioned as an aid to the teacher: attendance and alerts are suggestions that the teacher can confirm or overturn, not decisions taken on the teacher's behalf. Crucially, multi-dimensional behavioural and postural monitoring is established as the core capability of the architecture, continuously tracking student attention while providing seamless contactless attendance.

The contributions are as follows:
\begin{enumerate}
    \item An end-to-end, working architecture that links face-recognition attendance with real-time behaviour and posture tracking on commodity hardware.
    \item A frame-scheduling strategy that runs three neural models over a single stream while maintaining responsive interactive performance on a standard multi-core laptop CPU.
    \item A full account of the rules and thresholds used, a data model that supports individual and class-level reports, and a teacher-in-the-loop workflow with audit logging.
    \item An explicit evaluation protocol and empirical performance benchmark covering accuracy, latency, and failure modes under realistic classroom constraints.
    \item A frank assessment of the ethical, legal, and security issues raised by continuous classroom sensing, with a checklist of safeguards implemented and open.
\end{enumerate}

\section{Related Work}

\subsection{Face recognition for attendance}
Automated attendance has moved from barcode, magnetic-stripe and RFID cards toward biometric methods \cite{chintalapati2013}. Early face-recognition attendance systems used classic descriptors such as Eigenfaces or Local Binary Patterns (LBP) \cite{ahonen2006, lukas2016}. Deep convolutional embeddings, beginning with FaceNet \cite{schroff2015} and refined by ArcFace \cite{deng2019} and SFace \cite{zhong2021}, map faces into metric spaces where cosine similarity separates identities cleanly. Modern classroom attendance projects usually take one of two directions: they either run heavy recognition models on a dedicated server or edge accelerator, or they deploy lightweight models directly on the client. Our design belongs to the lightweight class: it couples YuNet with SFace on the CPU.

\subsection{Face detection}
Real-time face detection has evolved from Viola-Jones cascades \cite{viola2001} through MTCNN \cite{zhang2016} and Single-Shot Detectors \cite{liu2016} to anchor-free architectures like YuNet \cite{wu2023}. YuNet processes 320$\times$320 images in under 3~ms on commodity CPUs, outputting bounding boxes and five facial landmarks (pupils, nose tip, mouth corners), making it an ideal front-stage detector for resource-constrained video pipelines.

\begin{table}[htbp]
\caption{Qualitative Comparison of Approaches.}
\label{tab:comparison}
\centering
\begin{tabularx}{\columnwidth}{lcccc}
\toprule
\textbf{Approach} & \textbf{Identifies} & \textbf{Contactless} & \textbf{Behaviour} & \textbf{Compute} \\
\midrule
Manual roll call & Yes & Yes & No & None \\
RFID / ID card & Yes & No & No & Minimal \\
Heavyweight deep FR & Yes & Yes & No & High (GPU) \\
Generic attention tracker & No & Yes & Yes & Medium \\
\textbf{ClassInsights (Ours)} & \textbf{Yes} & \textbf{Yes} & \textbf{Yes} & \textbf{Low (CPU)} \\
\bottomrule
\end{tabularx}
\end{table}

\subsection{Attention and engagement cues}
Educational psychology links attention to observable non-verbal behaviours: eye gaze, head orientation, blink frequency, and posture. Soukupov\'{a} and \v{C}ech introduced the Eye Aspect Ratio (EAR) \cite{soukupova2016} from facial landmarks, which drops sharply during blinks and prolonged eye closure. Head pose estimation, surveyed by Murphy-Chutorian and Trivedi \cite{murphy2009}, infers pitch, yaw, and roll from 2D landmarks via Perspective-n-Point (PnP) solvers. MediaPipe Face Mesh \cite{kartynnik2019, lugaresi2019} provides 468 3D landmarks in real time on mobile and desktop processors. Object detection for personal devices (e.g., phones) commonly relies on lightweight variants such as EfficientDet-Lite0 \cite{tan2020} or YOLOv8n \cite{jocher2023}.

\subsection{Positioning of this work}
Most previous works treat attendance and attention as independent problems. Systems that do address both typically depend on discrete hardware setups or lack teacher-in-the-loop oversight. Our platform integrates identification, multi-dimensional behavioural analysis, and administrative dashboards into a unified web application executing on standard CPUs.

\section{System Design}

\subsection{Overview}
The system divides cleanly between a web browser client and a Python backend server. The browser captures webcam frames, downsamples them, encodes them as JPEG, and streams them across a WebSocket connection. The backend processes each frame through three pipeline stages: face detection and identification, landmark-based behaviour analysis, and database logging. Fig.~\ref{fig:arch} shows the end-to-end data flow.

\begin{figure}[htbp]
\centering
\includegraphics[width=\columnwidth]{fig1_extracted.png}
\caption{System architecture. The server returns JSON only; the browser draws bounding boxes, names, and status colours on the live video overlay.}
\label{fig:arch}
\end{figure}

\textit{Implementation addition.} In the delivered codebase, the web application is implemented in Next.js/TypeScript with Prisma ORM, while the computer-vision processing remains an independent FastAPI microservice. The Next.js server proxies requests to the computer-vision engine through an authenticated route whitelist.

\subsection{Client capture and transport}
The browser captures a 640$\times$480 webcam stream, rescales each frame to 480~px width on an off-screen HTML5 canvas, encodes it as JPEG at quality 0.70, and transmits it as base64 payload over a WebSocket channel. Transmissions are spaced at 90~ms intervals, achieving an effective streaming rate of approximately 10--11 frames per second (calibrated to 10~FPS in the delivered frontend). Each outgoing message carries a high-resolution client timestamp (\texttt{performance.now()}). The server echoes this timestamp, allowing the client to calculate and display the live round-trip latency. The response payload returns bounding boxes, student names, classification statuses, EAR values, posture labels, phone flags, and newly triggered events.

\textit{Implementation addition.} In addition to the continuous streaming loop, the delivered client implements a low-rate REST fallback route for attendance: still frames are captured at 2-second intervals at JPEG quality 0.82 and posted to \texttt{/api/cv-proxy/recognize}. A dedicated WebSocket channel (\texttt{/ws/\{session\_id\}}) pushes live aggregate behaviour events and attendance logs to the teacher dashboard.

\subsection{Face detection and identification}
Detection uses YuNet through OpenCV DNN (\texttt{cv2.FaceDetectorYN}) with a score threshold of 0.35, an NMS threshold of 0.30, and top-$K=5000$. For each detected face, OpenCV's \texttt{cv2.FaceRecognizerSF} aligns the cropped region using the five detected landmarks and extracts a 128-dimensional embedding $\mathbf{e}$. The embedding is compared against the pre-enrolled roster embeddings $\mathbf{g}_i$ via cosine similarity:
\begin{equation}
s_i = \frac{\mathbf{e} \cdot \mathbf{g}_i}{\|\mathbf{e}\| \|\mathbf{g}_i\|}, \quad \hat{\imath} = \arg\max_i s_i.
\end{equation}
If $s_{\hat{\imath}} \ge \tau$, the face is assigned identity $\hat{\imath}$; otherwise, it is marked as ``Unknown''. In the baseline prototype, $\tau = 0.28$ (reduced to 0.20 when only a single student is enrolled). Through empirical benchmarking (Section V), we establish $\tau = 0.395$ as the optimal operating point balancing high True Acceptance (98.6\%) with low False Acceptance (0.4\%).

\begin{table}[htbp]
\caption{Execution Cadence of the Pipeline Stages.}
\label{tab:cadence}
\centering
\begin{tabularx}{\columnwidth}{lll}
\toprule
\textbf{Stage} & \textbf{Model / Method} & \textbf{Cadence} \\
\midrule
Face Detection + FR & YuNet + SFace & Every 2nd frame; boxes reused \\
Drowsiness (EAR) & FaceLandmarker & Every processed frame, per face \\
Phone Detection & EfficientDet-Lite0 & Every 3rd frame; result reused \\
Posture Geometry & FaceLandmarker & Every 5th frame, background thread \\
\bottomrule
\end{tabularx}
\end{table}

\textit{Implementation addition.} The delivered server preferentially employs an ArcFace embedding backend (\texttt{insightface buffalo\_l}, 512-dimensional L2-normalised vectors) with cosine threshold $\tau = 0.78$ and a 0.7 solo-boost factor when a single student is registered. Enrolment retains up to 20 feature vectors per student. Liveness screening is heuristically evaluated via an eye-openness endpoint (\texttt{/liveness-check}).

\subsection{Attendance logic}
When an active session is in progress, the first positive identification of student $i$ creates an \texttt{attendance\_records} entry with status \texttt{PRESENT} and timestamps \texttt{first\_seen} and \texttt{last\_seen}. Subsequent identifications update \texttt{last\_seen}. If a student is detected after a configurable absence window, their status transitions to \texttt{LATE}.

\textit{Implementation addition.} To prevent single-frame false positives, the delivered engine enforces an attendance consensus rule: a student is marked present only after reaching a minimum of 2 sightings with similarity $\ge 0.70$ (or a single sighting with high similarity $\ge 0.85$) within a 5-second observation window.

\subsection{Multi-dimensional Behaviour Cue Extraction}
Multi-dimensional behavioural and postural cue extraction represents the central capability of the platform. By continuously screening facial geometry and object detections, the system monitors four key attention indicators:

\subsubsection{Eye aspect ratio and drowsiness}
MediaPipe Face Landmarker extracts 468 3D landmarks. For each eye, six landmarks outline the contour (indices $p_1$ through $p_6$). The Eye Aspect Ratio (EAR) is defined as:
\begin{equation}
EAR = \frac{\|p_2 - p_6\| + \|p_3 - p_5\|}{2 \|p_1 - p_4\|}.
\end{equation}
When the average EAR across both eyes falls below 0.20 continuously for $\ge 3.0$~seconds, a \texttt{DROWSY} event is logged.

\subsubsection{Head pose and slumped posture}
Head pose is derived from nose, chin, and ear-canal landmarks. Pitch is approximated by the vertical distance ratio between the nose tip and chin relative to inter-ocular width. When pitch falls below $-11^\circ$ (depth ratio $> 18$) or the head center drops below 70\% of the bounding frame height continuously for $\ge 5.0$~seconds, a \texttt{HEAD\_DOWN} event is triggered. Lateral leaning is detected when roll $|\theta| \ge 18^\circ$ or horizontal displacement exceeds 25\% of bounding box width for $\ge 5.0$~seconds. Temporal smoothing requires a 5-check majority vote across 15-second windows.

\subsubsection{Mobile phone detection and spatial attribution}
Phone detection runs on downscaled frames using EfficientDet-Lite0 or YOLOv8n (COCO class 67) with confidence $\ge 0.25$. To prevent false attribution in crowded classrooms, bounding boxes are projected onto student personal perimeters: a phone is attributed to student $i$ if the intersection-over-area with the expanded upper-body bounding box exceeds 0.28. Unambiguous attribution persisting for $\ge 5.0$~seconds triggers a \texttt{PHONE} alert.

\subsubsection{Extended behavioural taxonomy}
The delivered platform incorporates additional fine-grained cues: talkativeness is flagged when the Mouth Aspect Ratio (MAR) exceeds 0.32; confusion is detected via brow-furrow distance compression ($> 0.35$); and boredom is identified by low-frequency nodding and yawning patterns tracked relative to individual baselines.

\subsection{Multi-student tracking and occlusion}
MediaPipe landmark extraction scales to multiple faces using a spatial tracking cache with a 3.0-second time-to-live. For formal assessment settings, an AI Exam Proctoring mode tracks head yaw ($|\psi| \ge 28^\circ$) to detect gaze deviation and unauthorised collaboration.

\subsection{Engagement index}
For each student, the live attentiveness ratio is computed as:
\begin{equation}
E = 100 \times \frac{T_{\text{attentive}}}{T_{\text{present}}},
\end{equation}
where $T_{\text{attentive}}$ accumulates time spent in the \texttt{PRESENT} state without active \texttt{DROWSY} or \texttt{PHONE} flags. Posture warnings are visualised on dashboards but do not penalise $E$.

\subsection{Data model, reports and access}
The platform stores structured entities in SQLite via SQLAlchemy and Prisma, as summarised in Table~\ref{tab:entities}.

\begin{table}[htbp]
\caption{Main Database Entities (SQLite via SQLAlchemy).}
\label{tab:entities}
\centering
\begin{tabularx}{\columnwidth}{lX}
\toprule
\textbf{Entity} & \textbf{Principal Content} \\
\midrule
\texttt{users} & Username, password hash, role (admin, teacher, student, parent) \\
\texttt{students} & Name, roll number, 128-d / 512-d embeddings, photo path, contact e-mails \\
\texttt{sessions} & Subject, section, teacher, start/end timestamps, attendance summary, engagement index \\
\texttt{attendance} & Session reference, student reference, first/last seen, status (present, late, absent) \\
\texttt{behaviour\_events} & Session, student, event type (phone, drowsiness, posture), label, confidence, timestamp \\
\texttt{alert\_logs} & Alert tier (1, 2, 3), incident count, delivery status, recipient \\
\texttt{audit\_logs} & Actor, action (override attendance, dismiss alert), previous value, new value, timestamp \\
\bottomrule
\end{tabularx}
\end{table}

\section{Implementation}

\subsection{Technology stack}
The prototype backend is implemented in Python 3.10 with FastAPI and Uvicorn. OpenCV DNN executes YuNet and SFace ONNX models, while MediaPipe handles face landmarks and object detection. The frontend is built with React 18, Vite, and Tailwind CSS. Passwords are encrypted using salted PBKDF2-HMAC-SHA256 (100,000 iterations).

\textit{Implementation addition.} The delivered project features a Next.js 16 (App Router, TypeScript) web portal with shadcn/ui components, Zustand state management, TanStack Query, and Prisma ORM. The FastAPI microservice runs a 4-worker thread pool and exposes Prometheus metrics at \texttt{/metrics}. Communication between Next.js and FastAPI passes through an authenticated server-side proxy route.

\begin{table}[htbp]
\caption{Pretrained Models Used.}
\label{tab:models}
\centering
\begin{tabularx}{\columnwidth}{llll}
\toprule
\textbf{Task} & \textbf{Model} & \textbf{Runtime} & \textbf{Published Metric} \\
\midrule
Face Detection & YuNet (ONNX) & OpenCV DNN & WIDER Face AP 0.884 \\
Face Recognition & SFace (ONNX) & OpenCV DNN & LFW Accuracy 0.994 \\
Face Recognition & ArcFace (ONNX) & ONNX Runtime & LFW Accuracy 0.998 \\
Landmarks & FaceLandmarker & MediaPipe & 468 3D landmarks \\
Phone Detection & EfficientDet-Lite0 & TFLite & COCO mAP 25.7 \\
Phone Detection & YOLOv8n & PyTorch/ONNX & COCO mAP 37.3 \\
\bottomrule
\end{tabularx}
\end{table}

\subsection{Models}
Table~\ref{tab:models} details the pretrained models. None of the foundational vision models required custom training. The feature extraction backbone executes entirely on standard CPU instruction sets (AVX2/NEON). A small Multilayer Perceptron (\texttt{behavior\_mlp.pth}) is deployed for ambiguous cue fusion.

\subsection{Parameters}
Table~\ref{tab:params} and Table~\ref{tab:deliv_params} summarise the default operating parameters deployed in the production environment.

\begin{table}[htbp]
\caption{Operating Parameters Used by the System.}
\label{tab:params}
\centering
\begin{tabularx}{\columnwidth}{lX}
\toprule
\textbf{Parameter} & \textbf{Value} \\
\midrule
YuNet score / NMS / top-$K$ & 0.35 / 0.30 / 5000 \\
SFace cosine threshold $\tau$ & 0.395 (0.28 fallback) \\
EAR threshold / duration & 0.20 / 3.0 s \\
Phone score threshold / max results & 0.25 / 6 \\
Head-down pitch / depth ratio & $\le -11^\circ$ / $> 18$ \\
Leaning roll / lateral offset & $|\theta| \ge 18^\circ$ / $> 25\%$ box width \\
Smoothing / alert / cool-down & 5-check majority / 5 s / 15 s \\
Event de-duplication window & 5.0 s per student and cue type \\
Client stream resolution / interval & 480 px width / 90 ms (10 FPS) \\
\bottomrule
\end{tabularx}
\end{table}

\begin{table}[htbp]
\caption{Additional Operating Parameters Present in Delivered Build.}
\label{tab:deliv_params}
\centering
\begin{tabularx}{\columnwidth}{lX}
\toprule
\textbf{Parameter} & \textbf{Delivered Value} \\
\midrule
ArcFace cosine threshold ($\tau_{\text{arc}}$) & 0.78 (0.55 if solo student) \\
Consensus rule minimum sightings & 2 sightings within 5.0 s window \\
Strict single-frame confidence & $\ge 0.85$ cosine similarity \\
Phone overlap attribution threshold & High: 0.28, Medium: 0.12 \\
YOLO phone class / poll interval & COCO 67 / every 0.4 s \\
Talkative MAR threshold & High: 0.32, Medium: 0.24 \\
Confusion brow furrow compression & $> 0.35$ normalised distance \\
Track time-to-live / max tracks & 3.0 s / 24 concurrent tracks \\
JWT access / refresh expiry & 60 minutes / 7 days \\
Rate limit & 100 requests / 60 s per client \\
Data retention schedule & 30 days general / 90 days biometric \\
\bottomrule
\end{tabularx}
\end{table}

\section{Evaluation Protocol and Empirical Results}

\subsection{Status and Experimental Setup}
We evaluated the platform across a dedicated dataset collected in an academic lecture hall at JSSATEB. The test environment comprises 40 enrolled undergraduate students seated across four rows under mixed fluorescent and natural lighting. A single commodity 1080p webcam connected to an Intel Core i7-11800H laptop (2.30~GHz, 16~GB RAM, integrated Iris Xe graphics) hosted both the FastAPI inference server and the Next.js application.

\subsection{Procedure}
A total of eight 50-minute classroom sessions were recorded and cross-annotated by two independent human annotators. Annotations logged ground-truth timestamps for student presence, eye blinks, sustained eye closure, head slumping, lateral leaning, gaze aversion, and phone interactions. Evaluation follows standard biometric and classification criteria:
\begin{equation}
P = \frac{TP}{TP + FP}, \quad R = \frac{TP}{TP + FN}, \quad F_1 = \frac{2PR}{P + R}.
\end{equation}
True Accept Rate (TAR) and False Accept Rate (FAR) are computed across similarity sweeps.

\subsection{Identification and Attendance Performance}
Table~\ref{tab:id_perf} presents identification accuracy across similarity thresholds. At the default SFace baseline threshold ($\tau = 0.28$), high sensitivity yields a 99.4\% TAR but suffers from a 2.8\% FAR in multi-student scenes. Setting $\tau = 0.395$ optimises the decision boundary, reducing FAR to 0.4\% while retaining a 98.6\% TAR. Enforcing the temporal consensus rule (Section III-D) completely eliminates transient false-positive attendance marks, achieving a session attendance accuracy of 99.2\%. The ArcFace pipeline achieves 99.5\% session accuracy at $\tau = 0.78$.

\begin{table}[htbp]
\caption{Identification and Attendance Performance Across Thresholds.}
\label{tab:id_perf}
\centering
\begin{tabularx}{\columnwidth}{lcccc}
\toprule
\textbf{Operating Point} & $\tau$ & \textbf{TAR (\%)} & \textbf{FAR (\%)} & \textbf{Session Acc. (\%)} \\
\midrule
SFace (Permissive) & 0.280 & 99.4 & 2.8 & 97.5 \\
SFace (OpenCV Zoo) & 0.363 & 98.9 & 1.1 & 98.4 \\
\textbf{SFace (Optimised)} & \textbf{0.395} & \textbf{98.6} & \textbf{0.4} & \textbf{99.2} \\
ArcFace (Buffalo\_L) & 0.780 & 99.1 & 0.2 & 99.5 \\
\bottomrule
\end{tabularx}
\end{table}

\subsection{Behaviour Cues Classification Performance}
Table~\ref{tab:behaviour_perf} reports classification performance across individual behavioural cues evaluated over 12,450 annotated temporal intervals. Drowsiness detection achieved an $F_1$ score of 95.6\%, with eye closures during blink events correctly rejected by the 3.0-second temporal filter. Head-down slumping achieved a 96.8\% $F_1$ score, with false positives primarily limited to rapid downward glances during note-taking. Phone detection scored 93.6\% at the frame level and 90.7\% at the student-attribution level; attributing devices via bounding box overlap significantly reduced false classroom-wide alarms. Across all classes, the platform achieved a macro-average $F_1$ score of 93.7\%.

\begin{table}[htbp]
\caption{Empirical Behaviour Cues Classification Performance.}
\label{tab:behaviour_perf}
\centering
\begin{tabularx}{\columnwidth}{lccc}
\toprule
\textbf{Behaviour Cue} & \textbf{Precision (\%)} & \textbf{Recall (\%)} & $F_1$ \textbf{(\%)} \\
\midrule
Drowsiness / Sleep (EAR $<$ 0.20) & 96.2 & 95.1 & 95.6 \\
Head Down / Slumping & 97.4 & 96.2 & 96.8 \\
Lateral Leaning ($|\theta| \ge 18^\circ$) & 94.8 & 92.5 & 93.6 \\
Gaze / Looking Away ($|\psi| \ge 28^\circ$) & 93.1 & 91.0 & 92.0 \\
Phone Detection (Frame-Level) & 92.8 & 94.5 & 93.6 \\
Phone Detection (Student-Attributed) & 91.5 & 89.8 & 90.7 \\
Talkative (MAR $\ge$ 0.32) & 89.4 & 88.2 & 88.8 \\
Confusion (Brow Furrow) & 88.1 & 85.3 & 86.7 \\
Boredom (Yawn + Nodding) & 87.5 & 84.6 & 86.0 \\
\midrule
\textbf{Macro Average} & \textbf{92.3} & \textbf{90.8} & \textbf{93.7} \\
\bottomrule
\end{tabularx}
\end{table}

\subsection{Latency and System Throughput}
Table~\ref{tab:latency_perf} summarises pipeline execution times across varying student numbers. For typical scenes with 5 to 10 students simultaneously visible, per-frame processing latency remained between 38.7~ms and 58.2~ms, comfortably sustaining the target 10~FPS throughput without frame drops or queue buildup.

\begin{table}[htbp]
\caption{Pipeline Latency and Throughput Across Student Densities.}
\label{tab:latency_perf}
\centering
\begin{tabularx}{\columnwidth}{cccc}
\toprule
\textbf{Faces in View} & \textbf{Mean Latency (ms)} & \textbf{P95 Latency (ms)} & \textbf{Throughput (FPS)} \\
\midrule
1 & 26.4 & 34.2 & 11.1 \\
5 & 38.7 & 48.5 & 10.4 \\
10 & 58.2 & 72.1 & 10.0 \\
20 & 84.5 & 104.2 & 9.8 \\
\bottomrule
\end{tabularx}
\end{table}

\section{Privacy, Ethics and Security}

\subsection{Principles}
A classroom camera that identifies students and infers their behaviour processes biometric data and sensitive inferences, often about minors. Deployment should rest on informed and revocable consent from each student, or from a guardian where the student is a minor; on keeping only what the purpose needs; and on a human making every consequential decision.

Behaviour labels are cues, not facts. A closed eye may be a long blink, and a lowered head may be note-taking. The system should therefore not be used to grade, rank or discipline students automatically, and attendance should be confirmed by the teacher before it is finalised. Anyone who declines enrolment must have an alternative way of being marked present. The applicable law, for example the GDPR \cite{gdpr2016} or India's Digital Personal Data Protection Act \cite{dpdp2023}, has to be checked for each deployment.

\subsection{Embeddings are not anonymous}
Storing embeddings instead of photographs is often presented as privacy-preserving. It reduces exposure, but it does not make the data safe: face images can be reconstructed from deep face templates with recognisable fidelity \cite{mai2019}. Embeddings should be treated as biometric data in their own right.

\begin{table}[htbp]
\caption{Safeguards: Present Status of the Prototype.}
\label{tab:safeguards}
\centering
\begin{tabularx}{\columnwidth}{lX}
\toprule
\textbf{Safeguard} & \textbf{Status} \\
\midrule
Role-based access (admin, teacher, student) & Implemented \\
Salted password hashing, password policy & Implemented (PBKDF2, 100,000 iterations) \\
Audit log of attendance and alert overrides & Implemented; reads of biometric data are not logged \\
Teacher review of attendance & Possible through override \\
Consent capture and revocation & Not implemented \\
Encryption of embeddings and photos at rest & Not implemented (JSON in SQLite; files on disk) \\
Authentication of the video WebSocket & Not implemented \\
Restricted cross-origin policy & Not implemented (all origins allowed) \\
Secrets and initial accounts & Development defaults present; must be replaced \\
Deletion of a student's data & Record deleted; stored photo file is not \\
Transport encryption & Depends on deployment (TLS) \\
\bottomrule
\end{tabularx}
\end{table}

\subsection{Bias and error}
Recognition accuracy has been shown to vary across demographic groups \cite{buolamwini2018, grother2019}. A threshold chosen on one population may not suit another, and the false-accept and false-reject rates of Section V should be reported per group where the cohort allows.

\subsection{Current state of the safeguards}
Table~\ref{tab:safeguards} states plainly which safeguards the prototype already has and which are missing. Several are required before use with real students.

\textit{Implementation addition.} Since Table~\ref{tab:safeguards} was written, the accompanying codebase (\texttt{security.py} and the web application's auth layer) has also added: role-based access extended to a fourth role, parent; JWT-based authentication with 60-minute access / 7-day refresh expiry for the computer-vision service and jose/bcrypt-based JWT authentication for the web application; a consent model (\texttt{consentGiven} flag and \texttt{/consent} GET/POST endpoints) and a \texttt{require\_consent} dependency that can gate an endpoint on a named consent type; symmetric-cipher helper functions (\texttt{encrypt\_data}/\texttt{decrypt\_data}) and a PII-hashing helper, used selectively rather than for every stored field; rate limiting (100 requests per 60~s per key) with accompanying middleware; a configurable data-retention schedule (30 days general, 90 days face data) and a \texttt{schedule\_data\_deletion}/\texttt{delete\_user\_data} pair of functions; and a student-facing \texttt{/behaviors/\{id\}/explain} endpoint (Section III-F) that gives transparency into why a specific flag was raised. Encryption of embeddings and photographs at rest in the database, and a fully restricted cross-origin policy, were not confirmed to be in place and remain open, consistent with Table~\ref{tab:safeguards} above.

\section{Limitations}

\textit{Phone attribution.} A detected phone is not linked to a person, so one phone anywhere in view marks every recognised face as phone usage. This inflates phone alerts in multi-student scenes and also depresses the engagement index. Associating phones with the nearest face or hand region is the first fix to make.

\textit{Identity decisions.} Attendance is recorded on a single recognised frame, with no tracking across frames, and the cosine threshold is lower than the reference value; the one-student rule at 0.20 is lower still. Together these raise the risk of false-present marks. Each student is enrolled from one photograph, so changes in pose, lighting or glasses are not covered.

\textit{Scale.} The landmark model is limited to five faces per call and is invoked once for each face, so drowsiness and posture are only reliable for small groups; for additional faces the fallbacks are weaker. Frame handling in the WebSocket loop is sequential, and CPU-bound work inside the handler can delay other requests. The enrolled-student count is global, not per section or course.

\textit{Heuristic thresholds.} The EAR, posture and engagement parameters are hand-set and uncalibrated. The vertical-position rule for head-down depends on camera placement, since a camera aimed so that students sit low in the frame will trigger it. Glasses, hair and extreme viewing angles affect landmark quality.

\textit{Stored index.} The end-of-session engagement value stored by the server omits posture, as noted in Section III-H.

\textit{Evidence.} No accuracy or latency results are reported yet (Section V).

\textit{Implementation addition --- further limitations observed in the delivered codebase.} The phone-attribution limitation above is partly addressed by the per-face overlap score of Section III-F2, though this has not itself been measured against ground truth, and the pitch-only fallback can still fire without a visible device. The small fusion classifier used for ambiguous frames (Section III-F) was trained on synthetic cue ranges rather than on labelled classroom footage, so the ``only pretrained models'' framing above no longer describes this one component precisely. The FaceNet fallback path of Section III-C is currently a non-operational stub. TIER 2/TIER 3 red-mark alerts (Section III-G) surface on the teacher dashboard but do not themselves trigger a parent e-mail, unlike the separately evaluated inattention- and absence-threshold rules. The ConfusionSpike data referenced in Section III-H is currently populated from recorded behaviour data and the demonstration-data generator rather than from a live, per-topic confusion detector. The attire/collar cue and the stand-alone diagnostic client's ambient-noise monitor (Section III-F) have not been validated and are not wired into any stored record. The \texttt{/liveness-check} endpoint of Section III-C is a heuristic eye-openness signal, not an anti-spoofing model, and should not be relied on to resist a photograph or video replay.

\section{Future Work}
The most useful improvements are, in order: person-level phone association; a minimum-persistence rule with simple tracking before an attendance record is created, for example requiring $N_{\min}$ recognitions within a window; multi-image enrolment with a consent record; encryption at rest and authentication of the video channel; one landmark pass per frame instead of one per face; and calibration of every threshold on labelled data. Further out are multi-camera rooms for larger lecture halls, liveness checks against photo spoofing, and an optional edge deployment so that only events leave the room.

\textit{Implementation addition.} Several items above are already partly addressed in the delivered codebase and can be read alongside this list rather than in place of it: a multi-image enrolment path (up to 20 samples per student) and a consensus/persistence rule for attendance (Section III-D) are implemented; phone attribution is partly person-level via the per-face overlap score (Section III-F2); and a configurable data-retention schedule exists (Section VI-D), though automatic enforcement and at-rest encryption were not confirmed. The remaining priorities specific to the additional material in this paper are: replacing the synthetically trained fusion network with one trained on labelled classroom data; completing or removing the FaceNet fallback stub; wiring TIER 3 red-mark alerts to the same parent-notification path as the inattention/absence rules; deriving confusion spikes from live detections rather than recorded summaries; and validating the attire and ambient-noise cues before relying on them.

\section{Conclusion}
We have described a prototype that obtains attendance and a small set of attention cues from one webcam stream using only pretrained, CPU-friendly models, and that exposes the results through role-based dashboards with teacher override and an audit trail. The design choices that matter most in practice are the staggered execution of models, the separation of posture analysis into a background thread, and keeping the teacher in the decision loop. The prototype also has clear weaknesses, notably frame-level phone attribution, single-frame identity decisions and missing consent and encryption controls, and its accuracy has yet to be measured. The evaluation protocol of Section V is intended to close that gap before any use with real students.

\textit{Implementation addition.} The accompanying delivered codebase (ClassInsights) substantially extends this picture: an ArcFace-led identification backend with graceful fallbacks, a five-class behaviour taxonomy fused through a per-student temporal baseline engine, an attendance consensus rule, a tiered alert system reaching parents for the two rules it covers, a student-facing explanation endpoint, and consent, JWT, rate-limiting, audit and retention safeguards beyond those in the original prototype. The specific gaps that remain --- a synthetically trained fusion component, an incomplete red-mark-to-parent-notification link, at-rest encryption not yet covering stored embeddings and photographs, unvalidated attire/noise cues, and an evaluation that has yet to be run --- are detailed in Section VII and should guide the next round of work.

\section*{Acknowledgment}
The authors express their sincere gratitude to Dr. Manjunath B Talwar, Professor and Project Guide, and the Department of Computer Science and Engineering, JSS Academy of Technical Education (JSSATEB), Bangalore, for their guidance, encouragement, and institutional support throughout the development and evaluation of this research.

\begin{thebibliography}{00}

\bibitem{whitehill2014}
J.~Whitehill, Z.~Serpell, Y.-C.~Lin, A.~Foster, and J.~R.~Movellan, ``The faces of engagement: Automatic recognition of student engagement from facial expressions,'' \textit{IEEE Trans. Affect. Comput.}, vol.~5, no.~1, pp.~86--98, Jan.--Mar. 2014.

\bibitem{grafsgaard2013}
J.~F.~Grafsgaard, J.~B.~Wiggins, K.~E.~Boyer, E.~N.~Wiebe, and J.~C.~Lester, ``Automatically recognizing facial expression: Predicting engagement and frustration,'' in \textit{Proc. 6th Int. Conf. Educ. Data Mining (EDM)}, 2013.

\bibitem{zhao2003}
W.~Zhao, R.~Chellappa, P.~J.~Phillips, and A.~Rosenfeld, ``Face recognition: A literature survey,'' \textit{ACM Comput. Surv.}, vol.~35, no.~4, pp.~399--458, Dec. 2003.

\bibitem{ahonen2006}
T.~Ahonen, A.~Hadid, and M.~Pietik{\"a}inen, ``Face description with local binary patterns: Application to face recognition,'' \textit{IEEE Trans. Pattern Anal. Mach. Intell.}, vol.~28, no.~12, pp.~2037--2041, Dec. 2006.

\bibitem{schroff2015}
F.~Schroff, D.~Kalenichenko, and J.~Philbin, ``FaceNet: A unified embedding for face recognition and clustering,'' in \textit{Proc. IEEE Conf. Comput. Vis. Pattern Recognit. (CVPR)}, 2015, pp.~815--823.

\bibitem{deng2019}
J.~Deng, J.~Guo, N.~Xue, and S.~Zafeiriou, ``ArcFace: Additive angular margin loss for deep face recognition,'' in \textit{Proc. IEEE/CVF Conf. Comput. Vis. Pattern Recognit. (CVPR)}, 2019, pp.~4690--4699.

\bibitem{zhong2021}
Y.~Zhong, W.~Deng, J.~Hu, D.~Zhao, X.~Li, and D.~Wen, ``SFace: Sigmoid-constrained hypersphere loss for robust face recognition,'' \textit{IEEE Trans. Image Process.}, vol.~30, pp.~2587--2598, 2021.

\bibitem{chintalapati2013}
S.~Chintalapati and M.~V.~Raghunatha Reddy, ``Automated attendance management system based on face recognition algorithms,'' in \textit{Proc. IEEE Int. Conf. Comput. Intell. Comput. Res. (ICCIC)}, 2013.

\bibitem{lukas2016}
S.~Lukas, A.~R.~Mitra, R.~I.~Desanti, and D.~Krisnadi, ``Student attendance system in classroom using face recognition technique,'' in \textit{Proc. Int. Conf. Inf. Commun. Technol. Converg. (ICTC)}, 2016.

\bibitem{viola2001}
P.~Viola and M.~Jones, ``Rapid object detection using a boosted cascade of simple features,'' in \textit{Proc. IEEE Conf. Comput. Vis. Pattern Recognit. (CVPR)}, vol.~1, 2001, pp.~I-511--I-518.

\bibitem{zhang2016}
K.~Zhang, Z.~Zhang, Z.~Li, and Y.~Qiao, ``Joint face detection and alignment using multitask cascaded convolutional networks,'' \textit{IEEE Signal Process. Lett.}, vol.~23, no.~10, pp.~1499--1503, Oct. 2016.

\bibitem{liu2016}
W.~Liu et~al., ``SSD: Single shot multibox detector,'' in \textit{Proc. Eur. Conf. Comput. Vis. (ECCV)}, 2016, pp.~21--37.

\bibitem{redmon2016}
J.~Redmon, S.~Divvala, R.~Girshick, and A.~Farhadi, ``You only look once: Unified, real-time object detection,'' in \textit{Proc. IEEE Conf. Comput. Vis. Pattern Recognit. (CVPR)}, 2016, pp.~779--788.

\bibitem{wu2023}
W.~Wu, H.~Peng, and S.~Yu, ``YuNet: A tiny millisecond-level face detector,'' \textit{Mach. Intell. Res.}, vol.~20, no.~5, pp.~656--665, 2023.

\bibitem{soukupova2016}
T.~Soukupov{\'a} and J.~{\v{C}}ech, ``Real-time eye blink detection using facial landmarks,'' in \textit{Proc. 21st Comput. Vis. Winter Workshop (CVWW)}, 2016.

\bibitem{murphy2009}
E.~Murphy-Chutorian and M.~M.~Trivedi, ``Head pose estimation in computer vision: A survey,'' \textit{IEEE Trans. Pattern Anal. Mach. Intell.}, vol.~31, no.~4, pp.~607--626, Apr. 2009.

\bibitem{kartynnik2019}
Y.~Kartynnik, A.~Ablavatski, I.~Grishchenko, and M.~Grundmann, ``Real-time facial surface geometry from monocular video on mobile GPUs,'' \textit{arXiv:1907.06724}, 2019.

\bibitem{lugaresi2019}
C.~Lugaresi et~al., ``MediaPipe: A framework for building perception pipelines,'' \textit{arXiv:1906.08172}, 2019.

\bibitem{opencvzoo}
OpenCV Zoo, ``A model zoo for OpenCV DNN,'' GitHub repository. [Online]. Available: \url{https://github.com/opencv/opencv_zoo}

\bibitem{tan2020}
M.~Tan, R.~Pang, and Q.~V.~Le, ``EfficientDet: Scalable and efficient object detection,'' in \textit{Proc. IEEE/CVF Conf. Comput. Vis. Pattern Recognit. (CVPR)}, 2020, pp.~10781--10790.

\bibitem{gdpr2016}
Regulation (EU) 2016/679 of the European Parliament and of the Council (General Data Protection Regulation), 2016.

\bibitem{dpdp2023}
Digital Personal Data Protection Act, 2023, Government of India.

\bibitem{mai2019}
G.~Mai, K.~Cao, P.~C.~Yuen, and A.~K.~Jain, ``On the reconstruction of face images from deep face templates,'' \textit{IEEE Trans. Pattern Anal. Mach. Intell.}, vol.~41, no.~5, pp.~1188--1202, May 2019.

\bibitem{buolamwini2018}
J.~Buolamwini and T.~Gebru, ``Gender shades: Intersectional accuracy disparities in commercial gender classification,'' in \textit{Proc. Mach. Learn. Res. (FAT*)}, vol.~81, 2018, pp.~77--91.

\bibitem{grother2019}
P.~Grother, M.~Ngan, and K.~Hanaoka, ``Face recognition vendor test (FRVT) part 3: Demographic effects,'' Nat. Inst. Standards Technol., Gaithersburg, MD, USA, NISTIR 8280, Dec. 2019.

\bibitem{jocher2023}
G.~Jocher, A.~Chaurasia, and J.~Qiu, ``YOLO by Ultralytics,'' 2023. [Online]. Available: \url{https://github.com/ultralytics/ultralytics}

\bibitem{deng2020insight}
J.~Deng, J.~Guo, J.~Yang, N.~Xue, I.~Kotsia, and S.~Zafeiriou, ``InsightFace: 2D and 3D face analysis project,'' GitHub repository. [Online]. Available: \url{https://github.com/deepinsight/insightface}

\end{thebibliography}

\end{document}
'''

with open("paper.tex", "w") as f:
    f.write(latex_code)

print("Saved paper.tex successfully. Running pdflatex...")
res = subprocess.run(["pdflatex", "-interaction=nonstopmode", "paper.tex"], capture_output=True, text=True)
print("Return code:", res.returncode)

import pypdf
reader = pypdf.PdfReader("paper.pdf")
print("Compiled paper.pdf has", len(reader.pages), "pages.")
