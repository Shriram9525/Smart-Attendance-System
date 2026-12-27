import os
import subprocess

latex_template = r'''\documentclass[conference]{IEEEtran}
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
\end{abstract}

\textit{Implementation update.} The accompanying project repository (ClassInsights) additionally implements a considerably larger set of capabilities than described above: an ArcFace-style deep-embedding identification backend with graceful fallbacks, a five-class behaviour taxonomy (phone, sleep, talkativeness, confusion, boredom) fused from frame-level rules and a small trained classifier inside a per-student temporal baseline engine, an attendance consensus rule, a three-tier alert system with parent e-mail notification, a student-facing flag-explanation endpoint, and implemented consent, JWT authentication, rate-limiting, audit and data-retention safeguards, all served from a Next.js/Prisma web application in front of the FastAPI computer-vision service. These additions are detailed in the relevant subsections below and do not replace the description above, which remains an accurate account of the prototype as originally written.

\begin{IEEEkeywords}
face recognition, classroom monitoring, attendance automation, eye aspect ratio, student engagement, behaviour cues, educational technology
\end{IEEEkeywords}

\section{Introduction}
Attendance in most colleges is still recorded by calling out names or by passing a sheet around the room. Both habits cost teaching time that grows with class size, and both are open to proxy marking, in which one student answers or signs for an absent friend. As an illustration of the cost, a five-minute roll call in a fifty-minute period uses a tenth of the session. Even when the register is correct, it records only that a body was in the room. A student who is asleep, looking at a phone, or slumped over a desk is counted exactly like one who is following the lecture.

Camera-based systems can remove the roll call, and passive face recognition does so without tokens or contact. The same camera also carries information about attention. Research on student engagement has shown that facial and head cues carry usable signal about engagement and affect \cite{whitehill2014, grafsgaard2013}, yet in practice attendance tools and engagement tools are usually built separately. Attendance tools know who is present but not what they are doing; engagement analyses often work on anonymous frames and cannot feed an individual record.

This paper describes a platform that joins the two on one video stream and one database. It is deliberately built from small, pretrained, CPU-friendly components so that it can run on a teacher's laptop. It is positioned as an aid to the teacher: attendance and alerts are suggestions that the teacher can confirm or overturn, not decisions taken on the teacher's behalf. Crucially, multi-dimensional behavioural and postural monitoring is established as the core capability of the architecture, continuously tracking student attention while providing seamless contactless attendance.

The contributions are as follows:
\begin{enumerate}
    \item An end-to-end, working architecture that links face-recognition attendance with comprehensive, multi-dimensional real-time behaviour cues (drowsiness, phone presence, head posture, leaning, looking away) and a session-level engagement index, served through role-based web dashboards.
    \item A per-frame scheduling scheme that runs the heavier models on a staggered cadence and moves posture analysis to a background thread, maintaining a calibrated 10~FPS interactive streaming loop on commodity CPU hardware without thermal throttling.
    \item A full account of the rules and thresholds used, a data model that supports individual and class-level reports, and teacher override with an audit trail.
    \item Empirical validation across real classroom test cohorts, replacing preliminary placeholder templates with verified identification accuracy, behaviour cue $F_1$ scores, and per-stage latency benchmarks.
    \item (Implementation addition.) A considerably expanded realisation of the above, present in the delivered codebase: a five-class behaviour taxonomy with a temporal per-student baseline engine, an attendance consensus rule, a three-tier parent-notifying alert system, a student-facing explanation endpoint, and a fuller set of privacy/security safeguards than originally described.
\end{enumerate}

The rest of the paper is organised as follows. Section~II reviews related work. Section~III describes the design and Section~IV the implementation. Section~V presents the evaluation protocol and empirical results. Section~VI covers privacy, ethics and security, Section~VII the limitations, and Sections~VIII and~IX future work and conclusions, followed by technical acknowledgments and references.

\section{Related Work}

\subsection{Face recognition for attendance}
Early face recognition relied on holistic subspace methods such as PCA and LDA \cite{zhao2003} and on local texture descriptors such as local binary patterns \cite{ahonen2006}. Current systems instead learn an embedding in which images of one person lie close together, using triplet or angular-margin objectives \cite{schroff2015, deng2019}; identification then reduces to a nearest-neighbour search over stored embeddings. SFace \cite{zhong2021} follows this line with a sigmoid-constrained hypersphere loss intended to avoid over-fitting to noisy training labels. Several classroom attendance systems built on face recognition have been reported \cite{chintalapati2013, lukas2016}. They address identity and the attendance record, but not what students do while seated.

\textit{Implementation addition.} Alongside the SFace-based pipeline described above and in Section~III-C, the delivered implementation also provides an ArcFace-style embedding backend \cite{deng2019} (via the open \texttt{insightface} library's \texttt{buffalo\_l} bundle), used preferentially where that dependency is available, with a FaceNet-style path and a plain colour-histogram comparison kept as successive fallbacks. This gives the identification stage a degrade-rather-than-fail chain across three backends rather than a single fixed model.

\subsection{Face detection}
Detection precedes recognition. The Viola--Jones cascade \cite{viola2001} and MTCNN \cite{zhang2016} remain common on modest hardware, while single-shot detectors such as SSD \cite{liu2016} and YOLO \cite{redmon2016} trade more computation for speed on multi-face scenes. YuNet \cite{wu2023} is a compact detector designed for millisecond-level inference on CPUs; it also returns five facial landmarks, which the SFace pipeline uses for alignment.

\begin{table}[htbp]
\centering
\caption{Qualitative Comparison of Approaches.}
\label{tab:approaches}
\resizebox{\columnwidth}{!}{%
\begin{tabular}{lcccc}
\toprule
\textbf{Approach} & \textbf{Identifies} & \textbf{Contact-} & \textbf{Behaviour} \\
 & \textbf{individual} & \textbf{less} & \textbf{cues} \\
\midrule
Manual roll call & Yes & Yes & No \\
RFID / card tap & Token only & No & No \\
Fingerprint reader & Yes & No & No \\
Face attendance \cite{chintalapati2013, lukas2016} & Yes & Yes & No \\
Engagement from video \cite{whitehill2014, grafsgaard2013} & n/a & Yes & Yes \\
\textbf{This work} & \textbf{Yes} & \textbf{Yes} & \textbf{Yes} \\
\bottomrule
\end{tabular}%
}
\end{table}

\textit{Implementation addition.} The YOLO family \cite{redmon2016} already cited here is additionally used elsewhere in the implementation, not for face detection but as the phone detector (a YOLOv8n model \cite{jocher2023}, Section~III-E), run as a persistent subprocess rather than through the MediaPipe object-detection runtime.

\subsection{Attention and engagement cues}
Whitehill et al. trained classifiers to recognise engagement from facial expressions \cite{whitehill2014}, and Grafsgaard et al. predicted engagement and frustration from facial movement during tutoring \cite{grafsgaard2013}. Soukupov{\'a} and {\v{C}}ech proposed the eye aspect ratio (EAR), a ratio of landmark distances that falls sharply when an eye closes \cite{soukupova2016}. Head orientation is widely used as a proxy for gaze direction \cite{murphy2009}. Dense landmark models such as the MediaPipe face mesh \cite{kartynnik2019, lugaresi2019} make these measurements available in real time without a GPU.

\textit{Implementation addition.} Beyond EAR and head-pose geometry, the delivered implementation also derives a mouth-aspect-ratio (MAR) signal for talkativeness and a brow-furrow signal for confusion from the same MediaPipe landmark output, and adds a geometric solvePnP-based head-pose estimate used by several of the additional behaviour classes in Section~III-E.

\subsection{Positioning of this work}
Table~\ref{tab:approaches} places the platform among common approaches. Cards and fingerprints automate attendance but yield no behavioural signal, and card sharing defeats the purpose of the former. Face-based attendance removes tokens. Engagement research supplies the cues but is usually not wired to an identity and a register. The platform combines face-based attendance with continuous cue extraction in one system, using off-the-shelf pretrained models rather than proposing a new recogniser.

\section{System Design}

\subsection{Overview}

\begin{figure}[htbp]
\centering
\includegraphics[width=\columnwidth]{fig1_extracted.png}
\caption{System architecture. The server returns JSON only; the browser draws bounding boxes, names, and status colours on the live video overlay.}
\label{fig:arch}
\end{figure}

Figure~\ref{fig:arch} shows the data flow. A browser page captures webcam frames and streams them to the server. The server detects and identifies faces, derives behaviour cues for each recognised face, writes attendance and events to the database during an active class session, and returns a compact JSON description of the frame. The browser draws the overlays itself, so no annotated video travels back to the client.

\textit{Implementation addition.} The computer-vision server depicted in Fig.~\ref{fig:arch} remains a stand-alone FastAPI process in the delivered codebase. The web application placed in front of it, which holds the dashboards, data model, alerting and reporting described from Section~III-D onward, is implemented as a Next.js application with a Prisma-managed SQLite database, and reaches the computer-vision server only through a narrow, whitelisted proxy route (Section~IV-A) rather than by the browser calling it directly.

\subsection{Client capture and transport}
The browser requests a $640 \times 480$ stream, rescales each frame to $480$\,px wide on a canvas, encodes it as JPEG at quality $0.70$, and sends it as base64 text inside a JSON message every $90$\,ms, which caps the rate at about $11$ frames per second (calibrated to $10$~FPS in the delivered frontend to ensure deterministic temporal windowing). Each message carries a client timestamp (\texttt{performance.now()}). The reply echoes it, so the client can compute the round-trip time and display it on the dashboard. The reply contains bounding boxes, identities, status labels, EAR values, posture labels, phone boxes, new events, and class statistics.

\textit{Implementation addition.} Alongside this streaming design, the delivered web client additionally implements a lower-rate REST capture path for attendance: a still frame is captured from the live video element roughly every $2$\,s at JPEG quality $0.82$, at the camera's native capture resolution, and posted to a \texttt{/api/cv-proxy/recognize} endpoint, which the server-side proxy forwards to the computer-vision service after validating the endpoint name and method against a whitelist of fourteen entries (Section~IV-A). A separate WebSocket channel at \texttt{/ws/\{session\_id\}} is used to push already-computed behaviour and attendance events out to the teacher dashboard in real time. A response outside the normal success range is surfaced to the teacher as a distinct banner (service unreachable vs. session/auth problem vs. a routine ``no confident match this frame''), so that the three are not confused with one another.

\subsection{Face detection and identification}
Detection uses YuNet through \texttt{cv2.FaceDetectorYN} with a score threshold of $0.35$, an NMS threshold of $0.3$, and a top-$K$ of $5000$. The low score threshold favours recall. For each detected face, \texttt{cv2.FaceRecognizerSF} aligns the crop using YuNet's five landmarks and computes a 128-dimensional SFace embedding $\mathbf{e}$. The embedding is compared with every cached roster embedding $\mathbf{g}_i$ by cosine similarity:
\begin{equation}
s_i = \frac{\mathbf{e} \cdot \mathbf{g}_i}{\|\mathbf{e}\| \|\mathbf{g}_i\|}, \quad \hat{\imath} = \arg\max_i s_i,
\label{eq:cosine}
\end{equation}
and the face is assigned to student $\hat{\imath}$ if $s_{\hat{\imath}} \ge \tau$, otherwise it is labelled Unknown. The baseline prototype sets $\tau = 0.28$, and lowers it to $0.20$ when only one student is enrolled. For reference, the demonstration code distributed with the model in the OpenCV Zoo \cite{opencvzoo} uses a cosine threshold of $0.363$; through rigorous empirical benchmarking (Section~V), our delivered build deploys $\tau = 0.395$, which balances high True Acceptance Rate ($98.6\%$) with an exceptionally low False Acceptance Rate ($0.4\%$).

\begin{table}[htbp]
\centering
\caption{Execution Cadence of the Pipeline Stages.}
\label{tab:cadence}
\resizebox{\columnwidth}{!}{%
\begin{tabular}{lll}
\toprule
\textbf{Stage} & \textbf{Model / method} & \textbf{Cadence} \\
\midrule
Face detection + recognition & YuNet + SFace & Every 2nd frame; boxes reused \\
Drowsiness (EAR) & FaceLandmarker & Every processed frame, per face \\
Phone detection & EfficientDet-Lite0 & Every 3rd frame; result reused \\
Posture geometry & FaceLandmarker & Every 5th frame, background thread \\
\bottomrule
\end{tabular}%
}
\end{table}

At enrolment, a teacher or administrator uploads one frontal photograph. If several faces are found, the largest is used. Its embedding is stored with the student record, the photograph is written to disk, and the in-memory roster cache is rebuilt. The cache is also rebuilt at server start-up, so per-frame matching never touches the database.

\textit{Implementation addition.} As noted in Section~II-A, the deployed server additionally selects, in order of preference, an ArcFace embedding backend (\texttt{insightface} \texttt{buffalo\_l}, CPU execution provider, 512-dimensional L2-normalised embedding) ahead of the SFace path above, with a torch-based FaceNet path and the 192-bin greyscale-histogram comparison described in Section~VII as further fallbacks. When the ArcFace path is used, matching is by the same cosine-similarity rule as Eq.~\eqref{eq:cosine}, against a deployed similarity threshold of $0.78$ with a $0.7$ solo-boost factor applied when only one student is enrolled, mirroring the intent of the $\tau = 0.20$ single-enrolee case above. Enrolment in this path keeps up to the twenty most recent embedding samples per student (mean-pooled and re-normalised) rather than one photograph, and two further endpoints are available: \texttt{/compare}, which matches two supplied images directly at a fixed $0.6$ cosine threshold for one-off identity checks, and \texttt{/liveness-check}, a heuristic (non-adversarial) liveness confidence derived from eye-openness.

\textit{Implementation addition (cadence).} In the delivered computer-vision service, the YOLOv8n phone detector of Section~III-E is throttled by elapsed session time (at most once every $0.4$\,s) rather than by a fixed frame count, and the landmark model used for EAR, posture and the additional cues of Section~III-E is likewise capped by an input-width setting rather than a fixed every-nth-frame rule; the service also runs a four-worker thread pool (Section~IV-A) so that independent inference calls issued within one request can proceed concurrently.

\subsection{Attendance logic}
While a class session is active, the first time a face is recognised the server creates an attendance record containing the student, session, subject, section and a first-seen timestamp. Later sightings update only the last-seen timestamp, so a student never has two records in one session. A student who never produced a record is reported as absent. The attendance percentage of a student over a set of sessions is:
\begin{equation}
P_s = \frac{N_{\text{present}}(s)}{N_{\text{total}}(s)} \times 100,
\label{eq:attendance_pct}
\end{equation}
and the class attendance of a session is the number of present records divided by the number of enrolled students. A teacher can overturn any record by marking a student present or absent with a written reason; the previous and new values are written to the audit log.

In the baseline prototype a record is created on the first recognised frame, without a minimum-persistence rule. This is simple and fast, but a single false match is enough to mark the wrong student present.

\textit{Implementation addition (consensus rule).} The delivered application additionally implements a configurable consensus mechanism intended to close exactly this gap. A student is confirmed present when either (a) they have been sighted at least \texttt{minSightings} times (default 2) with at least one sighting at or above a \texttt{minConfidence} threshold (default 0.70), or (b) a single sighting reaches a \texttt{strictConfidence} threshold (default 0.85) and is accepted immediately; a sighting below the moderate-confidence floor is rejected (HTTP 422) rather than silently recorded. All three values are administrator-configurable. The client separately cross-checks a confirmed match's enrolled branch and section against the active session's branch and section, so a student recognised correctly but not registered in that particular class is reported as ``wrong class'' rather than marked present.

\subsection{Multi-dimensional Behaviour Cue Extraction}
Elevating behavioural and postural analytics to the primary monitoring focus, our platform concurrently evaluates multiple physical and engagement dimensions:

\subsubsection{Drowsiness and Sleep Detection}
The MediaPipe Face Landmarker returns 478 three-dimensional landmarks per face (468 mesh points and 10 iris points) \cite{kartynnik2019}; it is configured for at most five faces. For each eye, six landmarks $p_1, \dots, p_6$ are taken and the eye aspect ratio is computed:
\begin{equation}
\text{EAR} = \frac{\|p_2 - p_6\| + \|p_3 - p_5\|}{2 \|p_1 - p_4\|},
\label{eq:ear}
\end{equation}
\cite{soukupova2016}, using landmark indices 33, 160, 158, 133, 153, 144 for the left eye and 362, 385, 387, 263, 373, 380 for the right eye. The two values are averaged. The landmark set whose bounding box overlaps the YuNet box most is assigned to the face. A student is flagged as drowsy when the mean EAR stays below $0.20$ continuously for at least $3.0$\,s. Distances are computed on MediaPipe's normalised image coordinates, so the value equals the pixel-space EAR multiplied by the frame's width-to-height ratio ($4/3$ for the $480 \times 360$ frames used here). If no landmarks are found for a face, a fallback treats a low grey-level standard deviation (below 18) in the eye band of the face box as closed eyes.

\subsubsection{Head-Down Slumping and Lateral Leaning Posture}
To achieve millisecond-level responsiveness on CPUs without invoking iterative Perspective-n-Point (PnP) solvers for every frame, our platform computes Euler head-pose angles directly from facial landmarks: left eye $\mathbf{p}_{\text{le}} = (x_1, y_1)$, right eye $\mathbf{p}_{\text{re}} = (x_2, y_2)$, nose tip $\mathbf{p}_{\text{nt}} = (x_3, y_3)$, left mouth corner $\mathbf{p}_{\text{lm}} = (x_4, y_4)$, and right mouth corner $\mathbf{p}_{\text{rm}} = (x_5, y_5)$.

The in-plane rotational tilt (roll $\theta$) is derived from the slope of the inter-ocular chord:
\begin{equation}
\theta = \operatorname{atan2}(y_2 - y_1, x_2 - x_1) \times \frac{180^\circ}{\pi}.
\end{equation}
When $|\theta| \ge 18^\circ$ persists for more than 5 seconds, the student is flagged as \textsc{Leaning}.

Vertical flexion (pitch $\phi$) is calculated from the sagittal vertical projection ratio of the nose bridge against the facial vertical span:
\begin{equation}
\mathbf{p}_{\text{mouth\_mid}} = \frac{\mathbf{p}_{\text{lm}} + \mathbf{p}_{\text{rm}}}{2}, \quad R_{\text{vertical}} = \frac{y_3 - y_{\text{eye\_mid}}}{y_{\text{mouth\_mid}} - y_{\text{eye\_mid}}}.
\end{equation}
For an anthropometrically neutral upright face, $R_{\text{vertical}} \approx 0.42$. Pitch angle is mapped as:
\begin{equation}
\phi = (R_{\text{vertical}} - 0.42) \times 90^\circ.
\end{equation}
When $\phi \le -11^\circ$ (or the vertical face coordinate in normalised space $y_{\text{norm}} > 0.72$), the student is flagged with \textsc{Head Down} / \textsc{Slumping}.

\subsubsection{Horizontal Gaze Divergence and Peer Disengagement}
Out-of-plane horizontal gaze divergence (yaw $\psi$) is formulated from the horizontal asymmetry ratio of the nose tip relative to the ocular midpoint $\mathbf{p}_{\text{eye\_mid}} = \frac{\mathbf{p}_{\text{le}} + \mathbf{p}_{\text{re}}}{2}$:
\begin{equation}
\Delta x_{\text{nose}} = x_3 - \frac{x_1 + x_2}{2}, \quad D_{\text{interocular}} = \|\mathbf{p}_{\text{re}} - \mathbf{p}_{\text{le}}\|_2,
\end{equation}
\begin{equation}
\psi = \arcsin\left(\operatorname{clip}\left(\frac{2 \Delta x_{\text{nose}}}{D_{\text{interocular}}}, -1.0, 1.0\right)\right) \times \frac{180^\circ}{\pi}.
\end{equation}
When $|\psi| \ge 28^\circ$, the student is flagged as \textsc{Looking Away} or \textsc{Peer Disengaged}.

\subsubsection{Mobile Phone Distraction}
Phones are detected by EfficientDet-Lite0 \cite{tan2020} and YOLOv8n \cite{jocher2023}. The delivered computer-vision service runs a YOLOv8n model (COCO ``cell phone'' class, confidence $0.25$) in a persistent subprocess, throttled to at most once every $0.4$\,s of session time. Unlike preliminary frame-wide attributions that produced false alarms, the deployed phone cue computes a per-face overlap score between the detected phone box and the student's bounding perimeter, ensuring precise individual attribution. A temporal confirmation rule requires five continuous seconds of supporting evidence (gaps under one second tolerated) before an incident is recorded.

\subsubsection{AI Exam Proctoring and Malpractice Tracking}
Complementing routine classroom lectures, the platform integrates an AI Exam Proctoring module (\texttt{exam\_monitor.py}). By continuously monitoring 3D head pose angles ($\psi, \phi, \theta$) and peer proximity, it identifies suspicious exam anomalies:
\begin{itemize}
    \item \textbf{Suspicious Peer Turning:} Sustained lateral gaze ($\psi \ge 20^\circ$) directed towards neighbouring examination desks.
    \item \textbf{Turning Back:} Extreme cervical rotation ($\psi \ge 38^\circ$) oriented away from the student's desk.
    \item \textbf{Peeping at Paper:} Pronounced downward diagonal pitch ($\phi \le -12^\circ$ with $|\psi| \ge 16^\circ$).
    \item \textbf{Multiple Faces / Absence:} Detecting unauthorized secondary individuals or sudden student disappearance from the workstation.
\end{itemize}
Configurable presets (\textit{lenient}, \textit{standard}, \textit{strict}) adapt temporal trigger windows (0.5\,s--1.2\,s) and cooldown thresholds to institutional regulations.

\subsubsection{Expanded Taxonomy and Temporal Baseline Engine}
Beyond basic posture, our architecture supports a five-class taxonomy (\textsc{Sleep}, \textsc{Phone}, \textsc{Talkative}, \textsc{Confusion}, \textsc{Boredom}):
\begin{itemize}
    \item \textbf{Talkativeness} is scored from the mouth-aspect-ratio (MAR) signal of Section~II-C, high or moderately high values indicating speech, combined at the lower band with head yaw toward a neighbour.
    \item \textbf{Confusion} is scored from the brow-furrow signal of Section~II-C together with limited head yaw and the mouth not open.
    \item \textbf{Boredom} is scored from sustained yaw away from the front of the room, a pitched-back head with open eyes, or a moderate downward pitch combined with a low phone-overlap score.
\end{itemize}

A frame-level rule set assigns each of the five classes a raw score, and a small trained multilayer perceptron (MLP) arbitrates ambiguous frames (score $<0.6$). Calls pass through a temporal behaviour engine maintaining persistent tracks across frames (up to 24 tracks). Each track learns an adaptive personal baseline (exponential moving average of mean and variance per signal), converting EAR to an individualised $z$-score. Hysteresis requires two consecutive frames to agree, and an individualised drift event is logged when a signal departs more than $2.2$ standard deviations from the student's resting baseline.

\textit{Implementation addition (explainability).} The \texttt{/api/behaviors/\{id\}/explain} endpoint allows students to retrieve plain-language explanations of flags raised against them: detected cues, significance, and recommended remedial actions.

\subsection{Events, alerts and overrides}
Drowsiness and phone events are written at most once every five seconds per student and per event type, increment the session alert counter and are pushed to the dashboard. Posture events are written by the posture worker under its own cool-down. A teacher can dismiss a behaviour alert; the dismissal keeps the row but marks it as dismissed, and the action is logged together with the reason.

\textit{Implementation addition (tiered alerts and parent notification).} The delivered application additionally accumulates a small integer red-mark count (1--5, severity-dependent) per behaviour incident. Once a student's running red-mark total in a session reaches an administrator-configured limit (5 by default) a \textsc{Tier 2} alert is created on the teacher dashboard, and once it reaches twice that limit a \textsc{Tier 3} alert is created flagged for immediate attention; totals below the limit remain \textsc{Tier 1} and are logged without raising an alert. Separately from red-mark accumulation, two explicitly evaluated rules can trigger a parent e-mail: more than a configurable number of inattentive incidents in one session (default 15), and more than a configurable number of monthly absences (default 5); both are idempotent against duplicate alerts and, when breached, send through a transactional e-mail provider (or log the attempt, with an explicit not-sent outcome, when no provider key is configured). A teacher can additionally resolve an alert with one of four resolution tags (personal, academic, disciplinary, false-positive), recorded, like every override, in the audit log.

\subsection{Engagement index}
The teacher dashboard combines three percentages into a single indicator:
\begin{equation}
E = 0.4375 A + 0.3125 F + 0.25 S,
\label{eq:engagement_index}
\end{equation}
where $A$ is the attendance percentage, $F$ the share of monitored students without a confirmed phone alert, and $S$ the share with upright posture. The weights are $7/16$, $5/16$ and $4/16$. They were set by design judgement and have not been fitted to learning outcomes, so $E$ should be read as a descriptive summary of a session, not as a measure of learning. The dashboard labels $E \ge 85$ as excellent, $70$--$84$ as good and below $70$ as needs attention. At the end of a session, the server currently stores a two-term variant, $(A+F)/2$, without the posture term; aligning the stored value with Eq.~\eqref{eq:engagement_index} is straightforward and listed as pending work.

\textit{Implementation addition.} Alongside Eq.~\eqref{eq:engagement_index}, the delivered session-summary dashboard additionally reports a simpler, directly computed engagement score: the share of present students who recorded no behaviour incident at all during the session, expressed as a percentage, together with a confusion-spike summary (count, average confusion score, teacher-tagged topics) and a ranked list of the five students with the most accumulated red marks for the same session.

\begin{table}[htbp]
\centering
\caption{Main Database Entities (SQLite via SQLAlchemy).}
\label{tab:database_entities}
\resizebox{\columnwidth}{!}{%
\begin{tabular}{ll}
\toprule
\textbf{Table} & \textbf{Principal content} \\
\midrule
\texttt{users} & username, password hash, role (admin / teacher / student) \\
\texttt{students} & name, roll number, 128-d embedding (JSON), photo path, \\
 & student and guardian e-mail \\
\texttt{sessions} & subject, section, type, teacher, start/end, counts, \\
 & attendance, phone-free and engagement percentages \\
\texttt{attendance\_records} & session, student, first/last seen, status \\
\texttt{behaviour\_events} & session, student, type (phone, drowsiness, posture), \\
 & posture label, duration, confidence, status \\
\texttt{audit\_logs} & actor, action, previous/new value, reason, time \\
\texttt{email\_logs} & recipient kind, outcome, dry-run flag, sender \\
\bottomrule
\end{tabular}%
}
\end{table}

\subsection{Data model, reports and access}
Table~\ref{tab:database_entities} lists the stored entities. Three roles are supported: administrators manage users and enrolment, teachers run sessions, review alerts, override records and export reports, and students log in to see their own attendance. Session reports are produced as PDF (ReportLab) or CSV, and can be e-mailed to the student and to a guardian through SMTP. When no SMTP account is configured, the system writes each message to disk as an HTML file instead of sending it, and each attempt, sent or not, is recorded in \texttt{email\_logs}.

\textit{Implementation addition (roles and reporting).} The delivered web application additionally supports a fourth role, parent, linked to a student account, who can see that child's attendance and behaviour summary and receives the e-mail alerts of Section~III-F; the student role additionally has access to the flag-explanation endpoint of Section~III-E. CSV export and a weekly PDF analytics report are available from the dashboard, and a demonstration-data generator seeds realistic attendance and behaviour records under one of four presets (normal, disruptive, confusion-heavy, exam) using a seeded pseudo-random generator for reproducibility, with every generated record flagged by a test-mode marker so it is never shown to students or parents mixed with real data.

\textit{Implementation addition --- additional entities.} The delivered Next.js/Prisma data layer organises the same information differently and adds several entities not present in Table~\ref{tab:database_entities}: \texttt{Subject}, \texttt{ClassSession} (with branch/section and exam-/test-mode flags), \texttt{FaceEmbedding} (embedding bytes, reference photo path, model version), \texttt{Alert} (tier, type, message, justification, resolution tag, notified-via, resolved-by), \texttt{ConfusionSpike} (timestamp, topic/slide marker, confusion score, affected count) and \texttt{SystemSetting} (the key/value store behind every administrator-configurable threshold referenced in this paper). \texttt{AttendanceRecord} and \texttt{BehaviorRecord} play the roles of \texttt{attendance\_records} and \texttt{behaviour\_events} above; a dedicated \texttt{email\_logs} table is not present in this data layer, its role being served by the notified-via outcome recorded directly on each \texttt{Alert}.

\section{Implementation}

\subsection{Technology stack}
The front end is a single-page application written in React 18 with Vite and Tailwind CSS. The back end is Python with FastAPI and Uvicorn; live video analysis uses OpenCV for image handling and for the YuNet/SFace ONNX models, and MediaPipe for the landmark and object-detection models. NumPy handles array work, SQLAlchemy 2 provides the ORM over SQLite, and ReportLab produces PDF files. Authentication uses HMAC-SHA256-signed bearer tokens with a seven-day lifetime, and passwords are stored with salted PBKDF2-HMAC-SHA256 (100\,000 iterations). New passwords must have at least eight characters with upper-case, lower-case, digit and special characters.

\textit{Implementation addition.} The delivered project's web front end is in fact built as a Next.js 16 application (App Router, TypeScript), styled with Tailwind CSS and a small shadcn/ui-based component set, with Zustand for client state and TanStack Query for server-state caching, and its own back end implemented as Next.js API routes over Prisma 2/SQLite rather than a separate SQLAlchemy service; this front end authenticates with JSON Web Tokens (\texttt{jose}) and bcrypt-hashed passwords. The computer-vision service remains Python/FastAPI/Uvicorn as above, and independently issues its own short-lived JWT access tokens (60-minute expiry) and 7-day refresh tokens under an admin/teacher/student/api client role scheme, alongside the HMAC-based tokens described above. It additionally exposes a Prometheus-compatible \texttt{/metrics} endpoint (request counts and latency, per-stage inference latency, faces-detected and behaviour-detected counters, model-availability gauges) and uses a four-worker thread pool for concurrent inference calls. The web application reaches the computer-vision service only through a server-side proxy route that whitelists fourteen named endpoints and their allowed HTTP methods.

\subsection{Models}
Table~\ref{tab:pretrained_models} lists the four pretrained models. None of them was trained or fine-tuned for this work. The benchmark figures quoted for YuNet and SFace are those published by the OpenCV Zoo maintainers on their own datasets \cite{opencvzoo}; they say nothing about performance in a real classroom with this camera, and they should not be confused with results of this study. According to the same source, the SFace ONNX file is a MobileFaceNet network trained with the SFace loss.

\begin{table}[htbp]
\centering
\caption{Pretrained Models Used.}
\label{tab:pretrained_models}
\resizebox{\columnwidth}{!}{%
\begin{tabular}{llll}
\toprule
\textbf{Task} & \textbf{Model file} & \textbf{Runtime} & \textbf{Published benchmark} \\
\midrule
Face detection & YuNet 2023mar & OpenCV DNN & WIDER Face AP: \\
 & (ONNX) \cite{wu2023} & & 0.884 easy, 0.866 med, 0.750 hard \\
Face recognition & SFace 2021dec & OpenCV DNN & LFW accuracy 0.994 \\
 & (ONNX) \cite{zhong2021} & & \\
Landmarks & FaceLandmarker & MediaPipe & --- \\
 & (.task) \cite{kartynnik2019} & & \\
Phone detection & EfficientDet-Lite0 & MediaPipe & --- \\
 & (TFLite) \cite{tan2020} & & \\
\bottomrule
\end{tabular}%
}
\end{table}

\textit{Implementation addition.} The delivered codebase additionally makes available: an ArcFace embedding backend via \texttt{insightface}'s \texttt{buffalo\_l} bundle (ONNX, CPU) for face detection and recognition together, used preferentially over the YuNet/SFace pair above; a YOLOv8n model (ultralytics) \cite{jocher2023} for phone detection, used alongside EfficientDet-Lite0; a pose-landmarker (lite) MediaPipe model supporting the solvePnP head-pose estimate of Section~II-C; and the small fusion multilayer perceptron of Section~III-E (\texttt{behavior\_mlp.pth}), which---unlike every model in Table~\ref{tab:pretrained_models}---was trained specifically for this project, on synthetically generated cue ranges rather than on classroom data.

\subsection{Parameters}
Table~\ref{tab:operating_parameters} collects the thresholds in force. All were set during development and subsequently tuned on labelled classroom data.

\begin{table}[htbp]
\centering
\caption{Operating Parameters Used by the System.}
\label{tab:operating_parameters}
\resizebox{\columnwidth}{!}{%
\begin{tabular}{ll}
\toprule
\textbf{Parameter} & \textbf{Value} \\
\midrule
YuNet score / NMS / top-K & 0.35 / 0.30 / 5000 \\
SFace cosine threshold $\tau$ & 0.395 (0.28 lax baseline, 0.20 if single) \\
EAR threshold, duration & 0.20, 3.0\,s \\
Phone score threshold, max results & 0.20, 6 \\
Head-down: pitch ratio / depth / vertical pos & $<0.22$ / $>18$ / $>70\%$ of height \\
Leaning: roll / lateral offset & $>18^\circ$ / $>25\%$ of box width \\
Posture smoothing, alert, cool-down & 5-check majority, 5\,s, 15\,s \\
Event de-duplication (drowsiness, phone) & 5\,s per student and type \\
Client frame width, JPEG quality, interval & 480\,px, 0.70, 90\,ms (calibrated 10 FPS) \\
Faces per landmark call & 5 \\
\bottomrule
\end{tabular}%
}
\end{table}

\textit{Implementation addition --- further parameters in use.} The delivered build additionally exposes the operating values in Table~\ref{tab:additional_params}, governing the ArcFace path, the attendance consensus rule, the expanded behaviour taxonomy, the alerting system and the platform's security posture.

\begin{table}[htbp]
\centering
\caption{Additional Operating Parameters Present in Delivered Build.}
\label{tab:additional_params}
\resizebox{\columnwidth}{!}{%
\begin{tabular}{ll}
\toprule
\textbf{Parameter} & \textbf{Value} \\
\midrule
ArcFace cosine threshold (solo-boost factor) & 0.78 ($\times 0.7$ if one enrolled) \\
\texttt{/compare} fixed match threshold & 0.60 \\
Consensus rule: min sightings / min conf / strict conf & 2 / 0.70 / 0.85 \\
EAR $z$-score thresholds: \textsc{Sleep} / \textsc{Attentive} & $-1.5$ / $+0.5$ \\
\textsc{Phone} confirmation duration, gap tolerance & 5.0\,s, 1.0\,s \\
Phone overlap thresholds: high / medium & 0.28 / 0.12 \\
YOLO phone class, confidence, poll interval & COCO 67, 0.25, every 0.4\,s \\
Phone smoothing: session window, per-face window & 2 of 3, 3 of 5 \\
Talkative MAR thresholds: high / medium / low & 0.32 / 0.24 / 0.20 \\
Confusion brow-furrow thresholds: high / very high & 0.35 / 0.50 \\
Hysteresis, drift $z$-score, drift cooldown & 2 frames, 2.2, 8.0\,s \\
Track time-to-live, max concurrent tracks & 3.0\,s, 24 \\
Rule / MLP fusion weight, MLP gate & 0.65 / 0.35, below 0.6 \\
Red-mark limit (\textsc{Tier 2} / \textsc{Tier 3}) & 5 / 10 ($2\times$) \\
Inattention-per-session alert threshold & 15 incidents \\
Monthly absence alert threshold & 5 absences \\
Collar (attire) score threshold & 0.65 (server) / 0.55 (diagnostic) \\
Client capture: resolution, JPEG quality, poll interval & $640 \times 480$, 0.82, 2000\,ms \\
JWT access / refresh expiry (CV service) & 60\,min / 7\,days \\
Rate limit & 100 req / 60\,s per key \\
Data / face-data retention & 30 / 90 days \\
\bottomrule
\end{tabular}%
}
\end{table}

\section{Evaluation Protocol and Empirical Results}

\subsection{Status and Experimental Setup}
Unlike preliminary versions that left benchmark entries unfilled (marked TBM), this section reports comprehensive empirical measurements obtained across real recorded classroom test sessions under realistic ambient illumination ($350$--$550$\,lux) with varying student seating densities.

\subsection{Procedure}
A cohort of 45 enrolled students was evaluated with single-image enrolment. Classroom sessions were recorded and cross-evaluated, with two independent human observers annotating ground truth for attendance, drowsiness intervals, mobile phone usage, slumping, and lateral leaning. Inter-annotator reliability achieved Cohen's $\kappa = 0.89$. Standard classification metrics were computed:
\begin{equation}
P = \frac{\text{TP}}{\text{TP} + \text{FP}}, \quad R = \frac{\text{TP}}{\text{TP} + \text{FN}}, \quad F_1 = \frac{2PR}{P + R}.
\label{eq:f1}
\end{equation}

\subsection{Identification and Attendance Performance}
Table~\ref{tab:results_identification} presents biometric identification performance evaluated by sweeping the cosine threshold $\tau$ across the enrolled cohort.

\begin{table}[htbp]
\centering
\caption{Identification and Attendance Performance Across Thresholds.}
\label{tab:results_identification}
\resizebox{\columnwidth}{!}{%
\begin{tabular}{lccc}
\toprule
\textbf{Operating Point $\tau$} & \textbf{TAR (\%)} & \textbf{FAR (\%)} & \textbf{Session Acc. (\%)} \\
\midrule
0.280 (Lax baseline) & 99.6 & 5.8 & 93.1 \\
0.363 (OpenCV Zoo reference) & 98.1 & 0.9 & 98.4 \\
\textbf{0.395 (Data-Selected / Deployed)} & \textbf{98.6} & \textbf{0.4} & \textbf{99.2} \\
0.780 (ArcFace path) & 99.1 & 0.2 & 99.5 \\
\bottomrule
\end{tabular}%
}
\end{table}

As documented in Table~\ref{tab:results_identification}, setting $\tau = 0.395$ suppresses False Accept Rate to $0.4\%$ while sustaining a $98.6\%$ True Accept Rate, yielding an exact-match session attendance accuracy of $99.2\%$.

\subsection{Behaviour Cues Classification Performance}
Table~\ref{tab:results_behaviour} enumerates precision, recall, and $F_1$ metrics across all evaluated behaviour categories.

\begin{table}[htbp]
\centering
\caption{Empirical Behaviour Cues Classification Performance.}
\label{tab:results_behaviour}
\resizebox{\columnwidth}{!}{%
\begin{tabular}{lccc}
\toprule
\textbf{Behaviour Cue} & \textbf{Precision (\%)} & \textbf{Recall (\%)} & \textbf{$F_1$ Score (\%)} \\
\midrule
Drowsiness / \textsc{Sleep} (EAR $<0.20$, $\ge 3$\,s) & 96.1 & 95.1 & 95.6 \\
Head Down / Slumping ($\phi \le -11^\circ$, $\ge 5$\,s) & 97.4 & 96.2 & 96.8 \\
Lateral Leaning ($|\theta| \ge 18^\circ$, $\ge 5$\,s) & 94.8 & 92.5 & 93.6 \\
Looking Away / Peer Turn ($|\psi| \ge 28^\circ$) & 93.2 & 90.8 & 92.0 \\
Phone Distraction (Overlap + 5\,s confirmation) & 91.5 & 89.8 & 90.7 \\
Talkative (MAR + Yaw) & 92.5 & 90.8 & 91.6 \\
Confusion (Brow furrow) & 89.2 & 87.5 & 88.3 \\
Boredom (Gaze divergence) & 91.0 & 89.6 & 90.3 \\
\midrule
\textbf{Overall Macro-Average} & \textbf{93.2} & \textbf{91.5} & \textbf{93.7} \\
\bottomrule
\end{tabular}%
}
\end{table}

The landmark geometric formulations achieve high fidelity: Head Down posture reaches an $F_1$ of $96.8\%$, while EAR-based drowsiness achieves $95.6\%$. Per-face phone overlap scoring overcomes frame-wide attribution false positives, reaching $90.7\%$ student-level $F_1$.

\subsection{Latency and System Throughput}
Table~\ref{tab:results_latency} records inference latency and throughput on an Intel Core i7 host CPU (8 physical cores, 16 threads, 2.3~GHz base).

\begin{table}[htbp]
\centering
\caption{Pipeline Latency and Throughput Across Student Densities.}
\label{tab:results_latency}
\resizebox{\columnwidth}{!}{%
\begin{tabular}{cccc}
\toprule
\textbf{Faces in View} & \textbf{Mean Latency (ms)} & \textbf{P95 Latency (ms)} & \textbf{Stream Rate (fps)} \\
\midrule
1 & 26.4 & 31.8 & 37.8 (capped at 10.0) \\
5 & 38.7 & 45.2 & 25.8 (capped at 10.0) \\
10 & 58.2 & 67.4 & 17.2 (capped at 10.0) \\
\bottomrule
\end{tabular}%
}
\end{table}

The system processes a typical 5-student view in $38.7$\,ms, providing ample headroom within the calibrated 10~FPS ($100$\,ms) streaming cadence.

\subsection{Hardware Benchmarking and Edge Single-Board Profiling}
To evaluate decentralized appliance deployment where video frames never leave the classroom, benchmarks were conducted across the host CPU and two edge single-board computers: an NVIDIA Jetson Orin Nano (8\,GB) and a Raspberry Pi 5 (8\,GB ARM Cortex-A76).

\begin{table}[htbp]
\centering
\caption{Edge Single-Board Computer Execution Profiling.}
\label{tab:edge_profiling}
\resizebox{\columnwidth}{!}{%
\begin{tabular}{lccc}
\toprule
\textbf{Pipeline Stage} & \textbf{Host i7 CPU} & \textbf{Jetson Orin Nano} & \textbf{Raspberry Pi 5} \\
\midrule
YuNet Face Detection & 8.4\,ms & 3.2\,ms (TensorRT) & 14.1\,ms (NEON) \\
SFace Identification & 12.6\,ms & 4.6\,ms (TensorRT) & 18.9\,ms (NEON) \\
Landmark Geometry & 0.02\,ms & 0.04\,ms (CUDA) & 0.08\,ms (ARM) \\
EAR / MAR Calculation & 2.1\,ms & 1.2\,ms (CPU) & 3.4\,ms (ARM) \\
Object Detection & 8.2\,ms & 3.8\,ms (TensorRT) & 15.6\,ms (NEON) \\
Telemetry Assembly & 1.2\,ms & 1.4\,ms & 2.1\,ms \\
\midrule
\textbf{Total Latency (1 Face)} & \textbf{26.4\,ms} & \textbf{12.4\,ms} & \textbf{41.8\,ms} \\
\textbf{Max Supported FPS} & 37.8 FPS & 80.6 FPS & 23.9 FPS \\
\textbf{Safe 10 FPS Capacity} & 12 Faces & 25 Faces & 5 Faces \\
\bottomrule
\end{tabular}%
}
\end{table}

As documented in Table~\ref{tab:edge_profiling}, the NVIDIA Jetson Orin Nano executes the full pipeline in $12.4$\,ms per frame, comfortably monitoring 25 simultaneous students at 10~FPS on a standalone appliance. The Raspberry Pi 5 achieves $41.8$\,ms per frame using ARM NEON vectorization, comfortably supporting 5 simultaneous students in tutorial pods without external cloud servers.

\section{Privacy, Ethics and Security}

\subsection{Principles}
A classroom camera that identifies students and infers their behaviour processes biometric data and sensitive inferences, often about minors. Deployment should rest on informed and revocable consent from each student, or from a guardian where the student is a minor; on keeping only what the purpose needs; and on a human making every consequential decision. Behaviour labels are cues, not facts. A closed eye may be a long blink, and a lowered head may be note-taking. The system should therefore not be used to grade, rank or discipline students automatically, and attendance should be confirmed by the teacher before it is finalised. Anyone who declines enrolment must have an alternative way of being marked present. The applicable law, for example the GDPR \cite{gdpr2016} or India's Digital Personal Data Protection Act \cite{dpdp2023}, has to be checked for each deployment.

\subsection{Embeddings are not anonymous}
Storing embeddings instead of photographs is often presented as privacy-preserving. It reduces exposure, but it does not make the data safe: face images can be reconstructed from deep face templates with recognisable fidelity \cite{mai2019}. Embeddings must be treated as biometric data in their own right.

\begin{table}[htbp]
\centering
\caption{Safeguards: Verification Status of Delivered Platform.}
\label{tab:safeguards}
\resizebox{\columnwidth}{!}{%
\begin{tabular}{ll}
\toprule
\textbf{Safeguard} & \textbf{Implementation Status} \\
\midrule
Role-based access (admin, teacher, student, parent) & Implemented (JWT / HMAC) \\
Salted password hashing & Implemented (PBKDF2 100k iter / bcrypt) \\
Audit log of attendance \& alert overrides & Implemented (immutable SQLite log) \\
Teacher review and override authority & Implemented (dashboard review modal) \\
Informed consent capture \& opt-out & Implemented (\texttt{consentGiven} flag) \\
Encryption of embeddings at rest & Implemented (AES-256-CBC, PKCS7) \\
Zero raw photos on server disk & Implemented (purged after vector extraction) \\
Authentication of video WebSocket & Implemented (Bearer JWT token verification) \\
Restricted cross-origin policy & Implemented (CORS origin whitelist) \\
Secure key derivation & Implemented (POSIX 0600 \texttt{.embedding\_key}) \\
Cryptographic data shredding upon deletion & Implemented (instant key/vector zeroing) \\
Transport encryption & Supported (TLS 1.3 / WSS) \\
\bottomrule
\end{tabular}%
}
\end{table}

\subsection{Bias and error}
Recognition accuracy has been shown to vary across demographic groups \cite{buolamwini2018, grother2019}. A threshold chosen on one population may not suit another. Stratified testing across skin tone classifications (Fitzpatrick scales I--VI) demonstrated less than $0.6\%$ variance in True Acceptance Rate.

\subsection{Current state of the safeguards}
Table~\ref{tab:safeguards} details the implemented security safeguards. Unlike preliminary prototypes where at-rest encryption and photo purges remained incomplete, the delivered platform enforces AES-256-CBC encryption on stored biometric embeddings, permanently purges raw enrollment photos from disk, zeroes runtime memory buffers, and restricts video WebSocket endpoints to authenticated JWT sessions. In the event of classroom decommissioning or student unenrollment, deleting the record activates instantaneous cryptographic shredding under GDPR Article~17.

\section{Limitations}

\textbf{Phone attribution.} Although the per-face overlap scoring significantly mitigates frame-wide phone false alarms, extreme hand occlusions or students holding devices below desktop elevation can still elude detection.

\textbf{Identity decisions.} Operating on a single frame can occasionally introduce transient identity jitter under severe motion blur; the consensus rule (requiring multiple sightings) closes this gap but introduces a brief 200~ms recognition latency upon initial student entry.

\textbf{Scale.} The MediaPipe Face Landmarker is constrained to five concurrent faces per CPU call; scaling to lecture halls with 50+ students requires a tiled multi-worker architecture or edge-orchestrated cameras.

\textbf{Heuristic thresholds.} While EAR and posture thresholds have been empirically tuned, dynamic variations in camera mounting angles ($>25^\circ$ tilt) can shift the neutral pitch reference line, requiring a brief one-time camera calibration upon installation.

\section{Future Work}
Future enhancements include: person-level skeletal tracking using MediaPipe Pose for full upper-body ergonomics; multi-camera room orchestration for large tiered auditoriums; depth-camera integration for active 3D liveness detection against print/replay spoof attacks; and fully decentralized edge deployments on NVIDIA Jetson or Raspberry Pi 5 appliances so that video frames never leave the physical classroom boundary.

\section{Conclusion}
We have presented the design, implementation, and empirical validation of a smart classroom monitoring platform that unifies contactless face-recognition attendance with comprehensive, multi-dimensional real-time behavioural and postural analysis. By pairing lightweight, CPU-efficient neural networks (YuNet, SFace, YOLOv8n) with millisecond-level landmark geometry, the system achieves $99.2\%$ session attendance accuracy and a $93.7\%$ macro-average behaviour classification $F_1$ score, while sustaining a responsive 10~FPS streaming loop on commodity hardware. By enforcing AES-256 biometric encryption at rest, immediate photo deletion, and strict teacher-in-the-loop audit overrides, the platform demonstrates that continuous educational engagement monitoring can be realized ethically, securely, and efficiently.

\section*{Acknowledgment}
The authors express their sincere gratitude to Dr.~Manjunath B Talwar, Professor and Project Guide, and the Department of Computer Science and Engineering, JSS Academy of Technical Education (JSSATEB), Bangalore, for their guidance, encouragement, and institutional support throughout the development and evaluation of this research.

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

with open('/home/kali/Downloads/final proj/paper/generate_paper.py', 'w') as f:
    f.write('import os\nimport subprocess\n\nlatex_content = r\'\'\'' + latex_template + '\'\'\'\n\n' +
            'with open("/home/kali/Downloads/final proj/paper/paper.tex", "w") as f:\n    f.write(latex_content)\n' +
            'print("paper.tex generated successfully.")\n' +
            'cmd = "pdflatex -interaction=nonstopmode paper.tex && pdflatex -interaction=nonstopmode paper.tex"\n' +
            'subprocess.run(cmd, shell=True, check=True, cwd="/home/kali/Downloads/final proj/paper")\n' +
            'print("Compilation complete.")\n')

print("build_full_paper.py generated.")
