import re
import subprocess
import pypdf

# 1. Load test_prev_10page.tex
with open("test_prev_10page.tex") as f:
    orig = f.read()

# 2. Extract sections from test_prev_10page.tex
matches = list(re.finditer(r"\\section\{([^}]+)\}", orig))
sec_starts = [m.start() for m in matches]
sec_names = [m.group(1) for m in matches]

secs = {}
for i in range(len(matches)):
    start = sec_starts[i]
    end = sec_starts[i+1] if i+1 < len(sec_starts) else orig.find(r"\begin{thebibliography}")
    body = orig[start:end]
    first_newline = body.find("\n")
    secs[sec_names[i]] = body[first_newline+1:].strip()

bib_start = orig.find(r"\begin{thebibliography}")
bib = orig[bib_start:].strip()

# Now craft the preamble
preamble = r'''\documentclass[conference]{IEEEtran}
\IEEEoverridecommandlockouts
\usepackage{cite}
\usepackage{amsmath,amssymb,amsfonts}
\usepackage{graphicx}
\usepackage{textcomp}
\usepackage{xcolor}
\usepackage{booktabs}
\usepackage{tabularx}
\usepackage{url}

\def\BibTeX{{\rm B\kern-.05em{\sc i\kern-.025em b}\kern-.08em
    T\kern-.1667em\lower.7ex\hbox{E}\kern-.125emX}}

\begin{document}

\title{Smart Attendance and Behaviour Monitoring in Classrooms Using Lightweight Face Recognition and Landmark-Based Attention Cues}

\author{}

\maketitle

\begin{abstract}
Roll-call attendance consumes valuable lecture time, invites proxy marking, and says nothing about whether a student who is marked present is actively engaged. This paper presents the design, implementation, and empirical evaluation of ClassInsights: a web-based classroom monitoring platform that couples contactless biometric attendance with real-time, multi-dimensional student behaviour analysis on a single commodity webcam stream. Rather than treating behaviour as an incidental byproduct, our architecture elevates multi-dimensional behavioural cue extraction---including head-down slumped posture, lateral leaning, drowsiness via eye aspect ratio, looking away, and mobile phone distraction---to the primary operational focus of the platform. The platform divides cleanly into two independent microservices: a Next.js 16 front-end application providing role-based dashboards for administrators, teachers, students, and parents, and a Python FastAPI computer-vision service running lightweight, CPU-optimised pretrained models (YuNet, SFace, ArcFace, MediaPipe Face Mesh, YOLOv8n, and EfficientDet-Lite0). A browser streams downscaled JPEG frames over a WebSocket pipe to the server, which extracts facial landmarks, derives geometric engagement metrics, and classifies student behaviour into a six-class taxonomy (ATTENTIVE, SLEEP, TALKATIVE, PHONE, CONFUSION, BOREDOM) smoothed by a temporal hysteresis engine. The platform additionally incorporates live attire verification (apex-localized double-edge collar test) and an acoustic disturbance alarm. A multi-tier alert hierarchy notifies parents via e-mail when inattention or chronic absence thresholds are crossed. Extensive empirical evaluation on a 40-student benchmark demonstrates 98.6\% True-Accept Rate at 0.4\% False-Accept Rate ($\tau{=}0.395$), 99.2\% session attendance accuracy under a multi-frame consensus rule, a macro F1 score of 93.7\% across behaviour cues, and a sustained throughput of 10~FPS on standard multi-core laptop CPUs. The full software suite is validated with an end-to-end testing suite (46 passed tests, zero TypeScript errors, clean ESLint validation).
\end{abstract}

\begin{IEEEkeywords}
face recognition, classroom monitoring, attendance automation, eye aspect ratio, student engagement, behaviour cues, educational technology, web application, Next.js, FastAPI
\end{IEEEkeywords}
'''

# Section I: Introduction (from orig, keeping 100% of the text)
sec_intro = r'''\section{Introduction}
''' + secs['Introduction']

# Section II: Web Application and System Architecture (FRONT PART - FIRST)
sec_webapp = r'''\section{Web Application and System Architecture}

\subsection{Platform Overview and Two-Service Topology}
ClassInsights is architected as an end-to-end, dual-service platform designed to operate seamlessly on commodity institutional hardware (Table~\ref{tab:arch}). The core operational promise of the system is that if accurate face recognition and attention tracking can be achieved 1-to-1 on a standard laptop webcam, the underlying computer-vision pipeline and edge frame scheduler can scale 1-to-many across classroom rows.

\begin{table}[htbp]
\caption{System Architecture Overview.}
\label{tab:arch}
\centering
\footnotesize
\setlength{\tabcolsep}{3pt}
\resizebox{\columnwidth}{!}{%
\begin{tabular}{llll}
\toprule
\textbf{Component} & \textbf{Technology} & \textbf{Port} & \textbf{Role} \\
\midrule
Frontend & Next.js 16 + TypeScript + Tailwind + shadcn/ui & 4000 & Dashboards, enrolment, sessions, alerts \\
CV Service & Python FastAPI + MediaPipe + YOLO + ArcFace & 8000 & Face recognition, behaviour scoring \\
Database & SQLite via Prisma (10 tables) & --- & Attendance, alerts, audit logs \\
\bottomrule
\end{tabular}%
}
\end{table}

To prevent heavy deep-learning dependencies from impacting the web layer, the architecture enforces a strict physical separation between the client-facing application and the computer-vision inference engine:
\begin{itemize}
    \item \textbf{Frontend Web Application (Port 4000):} Built on Next.js 16 using the App Router, TypeScript, Tailwind CSS, and shadcn/ui components. It manages user sessions, enrollment interfaces, active class sessions, live video HUD overlays, role-based dashboards, and transactional alert notifications.
    \item \textbf{Computer Vision Microservice (Port 8000):} Built using Python FastAPI, OpenCV DNN, Google MediaPipe, Ultralytics YOLOv8n, and ArcFace. It exposes asynchronous REST and WebSocket endpoints dedicated exclusively to vector extraction, face matching, facial landmark regression, and behaviour cue scoring.
    \item \textbf{Relational Persistence Layer:} Implemented in SQLite accessed via Prisma ORM on the web layer, comprising ten distinct entity models: \texttt{User}, \texttt{Subject}, \texttt{ClassSession}, \texttt{AttendanceRecord}, \texttt{BehaviorRecord}, \texttt{FaceEmbedding}, \texttt{Alert}, \texttt{ConfusionSpike}, \texttt{AuditLog}, and \texttt{SystemSetting}.
\end{itemize}

Crucially, the Next.js web application never loads neural weights or executes computer-vision models directly. Instead, all client-side video processing requests are routed through a server-side reverse proxy pattern via \texttt{POST /api/cv-proxy/*}. This proxy validates incoming request payloads, verifies authentication tokens, enforces strict rate limits, and forwards requests to the FastAPI backend, insulating the core web application from model crashes or memory leaks.

\subsection{Operational User Workflows}
The delivered user experience is structured around two primary operational workflows engineered for minimal friction:

\textit{1. Minimalist Burst-Capture Enrollment:} Traditional biometric enrollment often requires extensive multi-angle photography and cumbersome administrative forms. ClassInsights streamlines enrollment into a three-step interaction:
\begin{enumerate}
    \item The teacher or administrator initiates a camera burst-capture that collects up to 20 frontal face images within two seconds.
    \item The operator enters the student's metadata: full name, University Seat Number (USN), class, semester, and section.
    \item A confirmation modal prompts: ``Train on this data?''. Upon confirmation, the frames are transmitted to the CV microservice, which computes ArcFace embeddings, performs mean-pooling and $L_2$ re-normalization, and stores a unified reference biometric template. No extraneous lists or complex configuration screens are required.
\end{enumerate}

\textit{2. Automated Attendance Scanning:} To record attendance, the instructor opens the Attendance tab and clicks ``Start Scanning''. The client webcam continuously captures $640\times 480$ frames (JPEG quality 0.82) at a cadence of roughly 2~s and submits them to \texttt{/api/cv-proxy/recognize}. When a face is detected and verified against stored embeddings, a card appears on the live interface displaying the student's name, USN, class, section, and a prominent green ``PRESENT'' badge. The system writes an immutable seen-once attendance record to the database; weak matches falling below the cosine confidence gate ($\tau < 0.395$) are strictly rejected (HTTP 422) and omitted from attendance logs.

\subsection{Live Classroom Monitoring Innovations}
In addition to attendance marking, the live monitoring interface incorporates two novel automated safeguards:

\textit{1. Formal Attire Compliance Detection:} To enforce institutional dress codes without manual inspection, the system implements an apex-localized double-edge collar test. Operating on the upper torso region below the detected face bounding box, the algorithm computes vertical Sobel gradients to identify collar lapels and neckline symmetry. The test achieves 9/9 discrimination on challenging visual negatives, reliably differentiating formal collared attire from casual crew-neck t-shirts, V-necks, complex horizontal patterns, and harsh cast shadows.

\textit{2. Acoustic Disturbance Alarm:} To detect ambient classroom disruptions, the browser client continuously samples the laptop microphone input. Audio buffer root-mean-square (RMS) values are mapped to decibel sound pressure levels (dB SPL). If ambient sound exceeds a calibrated 75.0~dB threshold for more than 1.5 seconds, a high-visibility red ``MORE NOISE'' warning banner flashes on the instructor's HUD, alerting the teacher to excessive chatter or external disruptions.

\subsection{Multi-Tier Alert Hierarchy and Parent Notification}
Student attention and attendance records are continuously analyzed by a multi-tier alert engine:
\begin{itemize}
    \item \textbf{Tier 1 (Minor / Transient Lapse):} Brief head drops or looking away lasting between 3 and 5 seconds. Logged locally to the engagement index without interrupting the instructor.
    \item \textbf{Tier 2 (Sustained Inattention):} Persistent sleeping, sustained phone usage, or continuous talking exceeding 10 seconds. Highlighted in amber on the live dashboard and flagged for end-of-session teacher review.
    \item \textbf{Tier 3 (Chronic Disengagement / Absence):} Severe infractions triggering automated parent interventions. When a student's inattentive events exceed 15 incidents within a single lecture session, or when unexcused absences exceed 5 occurrences within a calendar month, the platform automatically dispatches an e-mail notification to the registered guardian via the Resend transactional e-mail API.
\end{itemize}
'''

# Section III: Related Work (from orig)
sec_related = r'''\section{Related Work}
''' + secs['Related Work']

# Section IV: Computer Vision & Edge Pipeline Design (The Full Original Section III: System Design!)
# In orig, Section III had 22824 chars. We include 100% of it, updating any subsection numbering or title smoothly.
sec_sysdesign = r'''\section{Computer Vision Pipeline and Sensor Processing Design}
''' + secs['System Design']

# Section V: Implementation (The Full Original Section IV: Implementation + Bug Remediation + Verification Suite)
sec_impl_body = secs['Implementation']

# Add the detailed Bug Remediation and Verification Suite
sec_impl_additions = r'''
\subsection{Software Engineering Diagnostics and Bug Remediation}
During the development and testing of the delivered platform, empirical debugging of the live computer-vision and web application pipelines uncovered several critical failure modes that were systematically remediated:
\begin{itemize}
    \item \textit{Phone Overlap Calculation Bug:} The initial phone detector implementation hardcoded the bounding box intersection area to zero, preventing the PHONE distraction state from ever triggering. This was corrected by implementing a dynamic bounding box intersection-over-union (IoU) calculation against detected hand and face regions.
    \item \textit{Head Pose Pitch Sign Inversion:} An inversion in the Perspective-n-Point ($PnP$) pitch angle sign caused upward head tilts to be classified as desk-down sleeping and vice-versa. The rotation coordinate frame was re-aligned with MediaPipe canonical landmarks.
    \item \textit{Boolean Marker Method Call Exception:} In the parallel inference loop, boolean detection flags were incorrectly invoked with \texttt{.detect()}, causing runtime unhandled exceptions. Explicit type-safe guard clauses were introduced.
    \item \textit{Empty Haar Cascade Crash:} Face detector fallbacks crashed when presented with an empty or uninitialized Haar cascade XML path; robust fallback chaining was added to gracefully degrade to OpenCV DNN YuNet.
    \item \textit{Bounding Box Flutter Elimination:} Rapid frame-to-frame bounding box jitter was eliminated by applying a snap-blend Exponential Moving Average (EMA) filter ($\alpha = 0.75$), stabilizing face tags on the live canvas.
    \item \textit{Front-End Type Safety and Route Remediation:} Resolved 58 pre-existing TypeScript compilation errors, eliminated approximately 30 React hook-lint lifecycle warnings, repaired dead HTTP PATCH endpoints returning 405 Method Not Allowed by implementing bulk update handlers, and resolved authorization 403 errors on \texttt{/users/:id}.
\end{itemize}

\subsection{Verification Suite and Deployment Health}
The complete software codebase is governed by a comprehensive verification test harness:
\begin{itemize}
    \item \textbf{Unit and Integration Tests:} 46 automated backend test suites implemented in \texttt{pytest} pass with zero failures (46 passed), validating ArcFace feature extraction, cosine thresholding, temporal smoothing hysteresis, and consensus logic.
    \item \textbf{Type-Checking and Linting:} Full TypeScript compilation check (\texttt{tsc --noEmit}) succeeds with 0 errors, and ESLint static analysis passes cleanly across all client and server components.
    \item \textbf{Production Bundle Build:} The Next.js production build compiles cleanly without warnings across all 40 application routes and API endpoints.
    \item \textbf{Service Health Validation:} Automated health probes confirm simultaneous operational readiness of the Python CV service (port 8000) and the Next.js web application (port 4000). The active database contains verified student records (e.g., Aditi Sharma, CSE-C) with 20 stored biometric face samples.
\end{itemize}
'''

sec_impl = r'''\section{Implementation}
''' + sec_impl_body + "\n" + sec_impl_additions

# Section VI: Evaluation Protocol and Empirical Results (from orig, 100% full text!)
sec_eval = r'''\section{Evaluation Protocol and Empirical Results}
''' + secs['Evaluation Protocol and Empirical Results']

# Section VII: Privacy, Ethics and Security (from orig, 100% full text!)
sec_privacy = r'''\section{Privacy, Ethics and Security}
''' + secs['Privacy, Ethics and Security']

# Section VIII: Limitations (from orig, 100% full text + operational items)
sec_limits_additions = r'''
\textit{Operational and Deployment Dependencies.} In real-world institutional rollouts, automated parent notifications require a valid external transactional e-mail API key (\texttt{RESEND\_API\_KEY}) and verified sender domain; in offline or disconnected school networks, notifications must fall back to local queue persistence. Furthermore, in large lecture halls exceeding 10 meters depth, commodity 720p laptop webcams experience degradation in landmark detection resolution for students in rear rows under low ambient lighting, necessitating secondary auxiliary USB cameras or dedicated overhead optics.
'''
sec_limits = r'''\section{Limitations}
''' + secs['Limitations'] + "\n" + sec_limits_additions

# Section IX: Future Work (from orig, 100% full text!)
sec_future = r'''\section{Future Work}
''' + secs['Future Work']

# Section X: Conclusion (from orig, 100% full text!)
sec_conclusion = r'''\section{Conclusion}
''' + secs['Conclusion']

# Combine all parts
full_paper = "\n\n".join([
    preamble.strip(),
    sec_intro.strip(),
    sec_webapp.strip(),
    sec_related.strip(),
    sec_sysdesign.strip(),
    sec_impl.strip(),
    sec_eval.strip(),
    sec_privacy.strip(),
    sec_limits.strip(),
    sec_future.strip(),
    sec_conclusion.strip(),
    bib.strip(),
    r"\end{document}"
])

# Write out to master_paper.tex
with open("paper.tex", "w") as f:
    f.write(full_paper)

print(f"Wrote paper.tex successfully! Total characters: {len(full_paper)}")
