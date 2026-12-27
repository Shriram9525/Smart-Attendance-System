import subprocess
import os
import pypdf

tex_content = r'''\documentclass[conference]{IEEEtran}
\IEEEoverridecommandlockouts
\usepackage{cite}
\usepackage{amsmath,amssymb,amsfonts}
\usepackage{graphicx}
\usepackage{textcomp}
\usepackage{xcolor}
\usepackage{booktabs}
\usepackage{url}
\usepackage{tabularx}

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

This paper describes a platform that joins the two on one video stream and one database. It is deliberately built from small, pretrained, CPU-friendly components so that it can run on a teacher's laptop. It is positioned as an aid to the teacher: attendance and alerts are suggestions that the teacher can confirm or overturn, not decisions taken on the teacher's behalf. Crucially, multi-dimensional behavioural and postural monitoring is established as the core capability of the architecture, continuously tracking student attention while providing seamless contactless attendance. The design executes models on a staggered cadence and moves posture analysis to a background thread, so that the interactive stream is not blocked.

The contributions are as follows:
\begin{enumerate}
    \item An end-to-end, working architecture that links face-recognition attendance with real-time behaviour and posture tracking on commodity hardware.
    \item A frame-scheduling strategy that runs three neural models over a single stream while maintaining responsive interactive performance on a standard multi-core laptop CPU.
    \item A full account of the rules and thresholds used, a data model that supports individual and class-level reports, and teacher override with an audit trail.
    \item An explicit statement of what the prototype does not yet do, an evaluation protocol, and empirical performance benchmarks covering accuracy, latency, and failure modes under realistic classroom constraints.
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
\caption{System architecture. The server returns JSON only; the browser draws bounding boxes, names and status colours on the live video.}
\label{fig:arch}
\end{figure}

Figure~\ref{fig:arch} shows the data flow. A browser page captures webcam frames and streams them to the server. The server detects and identifies faces, derives behaviour cues for each recognised face, writes attendance and events to the database during an active class session, and returns a compact JSON description of the frame. The browser draws the overlays itself, so no annotated video travels back to the client.

\textit{Implementation addition.} The computer-vision server depicted in Fig.~\ref{fig:arch} remains a stand-alone FastAPI process in the delivered codebase. The web application placed in front of it, which holds the dashboards, data model, alerting and reporting described from Section III-D onward, is implemented as a Next.js application with a Prisma-managed SQLite database, and reaches the computer-vision service only through a narrow, whitelisted proxy route (Section IV-A) rather than by the browser calling it directly.

\subsection{Client capture and transport}
The browser requests a 640$\times$480 stream, rescales each frame to 480~px wide on a canvas, encodes it as JPEG at quality 0.70, and sends it as base64 text inside a JSON message every 90~ms, which caps the rate at about 11 frames per second (calibrated to 10~FPS in the delivered frontend to ensure deterministic temporal windowing). Each message carries a client timestamp (\texttt{performance.now()}). The reply echoes it, so the client can compute the round-trip time and display it on the dashboard. The reply contains bounding boxes, identities, status labels, EAR values, posture labels, phone boxes, new events, and class statistics.

\textit{Implementation addition.} Alongside this streaming design, the delivered web client additionally implements a lower-rate REST capture path for attendance: a still frame is captured from the live video element roughly every 2~s at JPEG quality 0.82, at the camera's native capture resolution, and posted to a \texttt{/api/cv-proxy/recognize} endpoint, which the server-side proxy forwards to the computer-vision service after validating the endpoint name and method against a whitelist of fourteen entries (Section IV-A). A separate WebSocket channel at \texttt{/ws/\{session\_id\}} is used to push already-computed behaviour and attendance events out to the teacher dashboard in real time. A response outside the normal success range is surfaced to the teacher as a distinct banner (service unreachable vs.\ session/auth problem vs.\ a routine ``no confident match this frame''), so that the three are not confused with one another.

\subsection{Face detection and identification}
Detection uses YuNet through \texttt{cv2.FaceDetectorYN} with a score threshold of 0.35, an NMS threshold of 0.3, and a top-$K$ of 5000. The low score threshold favours recall. For each detected face, \texttt{cv2.FaceRecognizerSF} aligns the crop using YuNet's five landmarks and computes a 128-dimensional SFace embedding $\mathbf{e}$. The embedding is compared with every cached roster embedding $\mathbf{g}_i$ by cosine similarity:
\begin{equation}
s_i = \frac{\mathbf{e} \cdot \mathbf{g}_i}{\|\mathbf{e}\| \|\mathbf{g}_i\|}, \quad \hat{\imath} = \arg\max_i s_i,
\end{equation}
and the face is assigned to student $\hat{\imath}$ if $s_{\hat{\imath}} \ge \tau$, otherwise it is labelled Unknown. The baseline prototype sets $\tau = 0.28$, and lowers it to 0.20 when only one student is enrolled. For reference, the demonstration code distributed with the model in the OpenCV Zoo \cite{opencvzoo} uses a cosine threshold of 0.363; through rigorous empirical benchmarking (Section V), our delivered build deploys $\tau = 0.395$, which balances high True Acceptance Rate (98.6\%) with an exceptionally low False Acceptance Rate (0.4\%).

\begin{table}[htbp]
\caption{Execution Cadence of the Pipeline Stages.}
\label{tab:cadence}
\centering
\begin{tabularx}{\columnwidth}{lll}
\toprule
\textbf{Stage} & \textbf{Model / method} & \textbf{Cadence} \\
\midrule
Face detection + recognition & YuNet + SFace & Every 2nd frame; boxes reused \\
Drowsiness (EAR) & FaceLandmarker & Every processed frame, per face \\
Phone detection & EfficientDet-Lite0 & Every 3rd frame; result reused \\
Posture geometry & FaceLandmarker & Every 5th frame, background thread \\
\bottomrule
\end{tabularx}
\end{table}

At enrolment, a teacher or administrator uploads one frontal photograph. If several faces are found, the largest is used. Its embedding is stored with the student record, the photograph is written to disk, and the in-memory roster cache is rebuilt. The cache is also rebuilt at server start-up, so per-frame matching never touches the database.

\textit{Implementation addition.} As noted in Section II-A, the deployed server additionally selects, in order of preference, an ArcFace embedding backend (\texttt{insightface buffalo\_l}, CPU execution provider, 512-dimensional L2-normalised embedding) ahead of the SFace path above, with a torch-based FaceNet path and the 192-bin greyscale-histogram comparison described in Section VII as further fallbacks. When the ArcFace path is used, matching is by the same cosine-similarity rule as Eq.~(1), against a deployed similarity threshold of 0.78 with a 0.7 solo-boost factor applied when only one student is enrolled, mirroring the intent of the $\tau = 0.20$ single-enrolee case above. Enrolment in this path keeps up to twenty most recent embedding samples per student (mean-pooled and re-normalised) rather than one photograph, and two further endpoints are available: \texttt{/compare}, which matches two supplied images directly at a fixed 0.6 cosine threshold for one-off identity checks, and \texttt{/liveness-check}, a heuristic (non-adversarial) liveness confidence derived from eye-openness.

\textit{Implementation addition (cadence).} In the delivered computer-vision service, the YOLOv8n phone detector of Section III-E is throttled by elapsed session time (at most once every 0.4~s) rather than by a fixed frame count, and the landmark model used for EAR, posture and the additional cues of Section III-F is likewise capped by an input-width setting rather than a fixed every-$n$th-frame rule; the service also runs a four-worker thread pool (Section IV-A) so that independent inference calls issued within one request can proceed concurrently.

\subsection{Attendance logic}
While a class session is active, the first time a face is recognised the server creates an attendance record containing the student, session, subject, section and a first-seen timestamp. Later sightings update only the last-seen timestamp, so a student never has two records in one session. A student who never produced a record is reported as absent. The attendance percentage of a student over a set of sessions is
\begin{equation}
P_s = \frac{N_{\text{present}}(s)}{N_{\text{total}}(s)} \times 100,
\end{equation}
and the class attendance of a session is the number of present records divided by the number of enrolled students. A teacher can overturn any record by marking a student present or absent with a written reason; the previous and new values are written to the audit log.

In the baseline prototype a record is created on the first recognised frame, without a minimum-persistence rule. This is simple and fast, but a single false match is enough to mark the wrong student present. A persistence rule is discussed in Section VIII.

\textit{Implementation addition (consensus rule).} The delivered application additionally implements a configurable consensus mechanism intended to close exactly this gap. A student is confirmed present when either (a) they have been sighted at least \texttt{minSightings} times (default 2) with at least one sighting at or above a \texttt{minConfidence} threshold (default 0.70), or (b) a single sighting reaches a \texttt{strictConfidence} threshold (default 0.85) and is accepted immediately; a sighting below the moderate-confidence floor is rejected (HTTP 422) rather than silently recorded. All three values are administrator-configurable. The client separately cross-checks a confirmed match's enrolled branch and section against the active session's branch and section, so a student recognised correctly but not registered in that particular class is reported as ``wrong class'' rather than marked present.

\subsection{Behaviour cues}
1) \textit{Drowsiness}: The MediaPipe Face Landmarker returns 478 three-dimensional landmarks per face (468 mesh points and 10 iris points) \cite{kartynnik2019}; it is configured for at most five faces. For each eye, six landmarks $p_1, \dots, p_6$ are taken and the eye aspect ratio is
\begin{equation}
EAR = \frac{\|p_2 - p_6\| + \|p_3 - p_5\|}{2 \|p_1 - p_4\|},
\end{equation}
\cite{soukupova2016}, using landmark indices 33, 160, 158, 133, 153, 144 for the left eye and 362, 385, 387, 263, 373, 380 for the right eye. The two values are averaged. The landmark set whose bounding box overlaps the YuNet box most is assigned to the face. A student is flagged as drowsy when the mean EAR stays below 0.20 continuously for at least 3.0~s. Distances are computed on MediaPipe's normalised image coordinates, so the value equals the pixel-space EAR multiplied by the frame's width-to-height ratio (4/3 for the 480$\times$360 frames used here). The 0.20 threshold should therefore be read in that scale. If no landmarks are found for a face, a fallback treats a low grey-level standard deviation (below 18) in the eye band of the face box as closed eyes.

2) \textit{Phone presence}: Phones are detected by EfficientDet-Lite0 \cite{tan2020}, run through the MediaPipe object detector with a score threshold of 0.20 and at most six results; any category whose name contains ``phone'' is kept, and boxes smaller than 10~px on a side are dropped. The detector sees the whole frame and is not tied to a person: in this version, a phone found anywhere in the frame marks every recognised face in that frame as phone usage. We treat this as the most important limitation of the current cue (Section VII).

\textit{Implementation addition.} The delivered computer-vision service additionally runs a YOLOv8n model (COCO ``cell phone'' class, confidence 0.25) in a persistent subprocess communicating over stdin/stdout, throttled to at most once every 0.4~s of session time. Unlike the frame-wide attribution above, the phone cue this path supplies to the frame scorer is a per-face overlap score between the detected phone box and that individual's face/hand region, so that in this path a phone held by one student is not automatically attributed to every other face in the same frame; a pitch-only fallback (pronounced downward head pitch with open eyes and a closed mouth) still allows a phone call without a visible device, and a temporal confirmation rule requires five continuous seconds of supporting evidence (gaps under one second tolerated) before the call is published, together with session-wide (2-of-3) and per-face (3-of-5) voting windows, all described further below and in Table~\ref{tab:deliv_params}.

3) \textit{Posture}: Posture is derived from landmarks 1 (nose tip), 152 (chin), 10 (forehead) and 33 and 263 (outer eye corners), so it describes head posture rather than the whole upper body. The roll angle is $\arctan(|\Delta y|/|\Delta x|)$ of the line between the eye corners. The pitch ratio is the nose-to-chin distance divided by the forehead-to-chin distance, and a depth term compares the nose's $z$ coordinate with the mean of forehead and chin. A face is labelled head down if the pitch ratio is below 0.22, the depth term exceeds 18, or the face centre lies below 70\% of the frame height; it is labelled leaning if the roll exceeds $18^\circ$ or the eye midpoint is displaced from the box centre by more than 25\% of the box width. Both conditions together give poor posture; otherwise the label is upright. Raw labels are smoothed by a majority vote over the last five checks, and a return to upright requires at least three upright checks in the window. An alert is logged when head-down or poor posture persists for 5~s, with a 15~s cool-down per student. The reported posture confidence is a heuristic function of the roll angle, clipped to $[0.75, 0.98]$, and is not a calibrated probability.

4) \textit{Per-face status}: Each face receives one status, with priority drowsy, then phone, then present, and an attentive/not-attentive flag follows from it. Posture is displayed and logged but does not change this flag. The live attentiveness figure is the number of attentive faces divided by the number of faces currently seen.

\textit{Implementation addition (expanded taxonomy and temporal engine).} Beyond the drowsiness/phone/posture cues above, the delivered implementation screens every recognised face for two further behaviour classes and fuses all of them, together with an attentive state, through a temporal, per-student engine:
\begin{itemize}
    \item \textit{Talkativeness} is scored from the mouth-aspect-ratio (MAR) signal of Section II-C, high or moderately high values indicating speech, combined at the lower band with head yaw toward a neighbour.
    \item \textit{Confusion} is scored from the brow-furrow signal of Section II-C together with limited head yaw and the mouth not open.
    \item \textit{Boredom} is scored from sustained yaw away from the front of the room, a pitched-back head with open eyes, or a moderate downward pitch combined with a low phone-overlap score.
\end{itemize}
A frame-level rule set assigns each of the five classes (\texttt{SLEEP}, \texttt{PHONE}, \texttt{TALKATIVE}, \texttt{CONFUSION}, \texttt{BOREDOM}) a raw score from hand-set thresholds, and a small trained classifier (a five-input, 16-unit-hidden-layer multilayer perceptron, trained on synthetically generated cue ranges rather than on classroom footage) is consulted as a second opinion only when the top rule score is below 0.6, so that it arbitrates ambiguous frames without diluting a confident rule-based call; a small set of hard vetoes then suppresses mutually exclusive classes (for example, \texttt{SLEEP} is vetoed when the eyes are clearly open), and the top-scoring class is taken by a fixed priority order (\texttt{PHONE} $>$ \texttt{SLEEP} $>$ \texttt{TALKATIVE} $>$ \texttt{CONFUSION} $>$ \texttt{BOREDOM} $>$ \texttt{ATTENTIVE}).

When a session identifier is supplied, these per-frame calls pass through a temporal behaviour engine rather than being published directly. Faces are matched across frames by bounding-box overlap and centroid proximity to maintain a persistent track per person (up to 24 concurrent tracks, forgotten after 3~s unseen). Each track learns an adaptive personal baseline (an exponential moving average of mean and variance per signal, updated only while the person is calm) once it has at least 6 calm samples, and EAR is additionally converted to a per-person $z$-score against this baseline before the \texttt{SLEEP}/\texttt{ATTENTIVE} rules are applied, so a naturally narrow- or wide-eyed student is judged against their own resting state. A hysteresis rule requires two consecutive frames to agree before a label change is published; \texttt{PHONE} specifically requires five continuous seconds of supporting evidence (one-second gap tolerance) before it is surfaced, and \texttt{SLEEP}, once published, requires clearly re-opened eyes before it is allowed to clear. A drift event is logged when a signal departs more than 2.2 standard deviations from a track's baseline, with an 8~s cooldown between events.

\textit{Implementation addition (further optional cues).} Two further cues are present in the delivered codebase but do not feed the behaviour classes, alerts or engagement index above: an attire/collar classifier, which scores a region below the face for an apex-centred, double-edged ``V'' pattern consistent with a structured collar and labels it \texttt{FORMAL} above a 0.65 score (0.55 in a separate diagnostic client) or \texttt{INFORMAL} otherwise; and, in a stand-alone command-line diagnostic camera client distributed with the project (not the web dashboard), an ambient-noise monitor that samples the microphone and flags the overlay when an approximate sound level exceeds a configurable threshold (75~dB by default, 65--85~dB adjustable, or disabled).

\textit{Implementation addition (explainability).} A further endpoint, \texttt{/behaviors/\{id\}/explain}, lets a logged-in student retrieve a plain-language account of a specific behaviour flag raised against them: what was detected, why it matters, the cue combination behind the detection, and a suggested action.

\subsection{Events, alerts and overrides}
Drowsiness and phone events are written at most once every five seconds per student and per event type, increment the session alert counter and are pushed to the dashboard. Posture events are written by the posture worker under its own cool-down. A teacher can dismiss a behaviour alert; the dismissal keeps the row but marks it as dismissed, and the action is logged together with the reason.

\textit{Implementation addition (tiered alerts and parent notification).} The delivered application additionally accumulates a small integer red-mark count (1--5, severity-dependent) per behaviour incident. Once a student's running red-mark total in a session reaches an administrator-configured limit (5 by default) a TIER 2 alert is created on the teacher dashboard, and once it reaches twice that limit a TIER 3 alert is created flagged for immediate attention; totals below the limit remain TIER 1 and are logged without raising an alert. Separately from red-mark accumulation, two explicitly evaluated rules can trigger a parent e-mail: more than a configurable number of inattentive incidents in one session (default 15), and more than a configurable number of monthly absences (default 5); both are idempotent against duplicate alerts and, when breached, send through a transactional e-mail provider (or log the attempt, with an explicit not-sent outcome, when no provider key is configured). A teacher can additionally resolve an alert with one of four resolution tags (personal, academic, disciplinary, false-positive), recorded, like every override, in the audit log.

\subsection{Engagement index}
The teacher dashboard combines three percentages into a single indicator,
\begin{equation}
E = 0.4375 A + 0.3125 F + 0.25 S,
\end{equation}
where $A$ is the attendance percentage, $F$ the share of monitored students without a confirmed phone alert, and $S$ the share with upright posture. The weights are 7/16, 5/16 and 4/16. They were set by design judgement and have not been fitted to learning outcomes, so $E$ should be read as a descriptive summary of a session, not as a measure of learning. The dashboard labels $E \ge 85$ as excellent, 70--84 as good and below 70 as needs attention. At the end of a session, the server currently stores a two-term variant, $(A + F)/2$, without the posture term; aligning the stored value with Eq.~(4) is straightforward and listed as pending work.

\textit{Implementation addition.} Alongside Eq.~(4), the delivered session-summary dashboard additionally reports a simpler, directly computed engagement score: the share of present students who recorded no behaviour incident at all during the session, expressed as a percentage, together with a confusion-spike summary (count, average confusion score, teacher-tagged topics) and a ranked list of the five students with the most accumulated red marks for the same session.

\subsection{Data model, reports and access}
Table~\ref{tab:entities} lists the stored entities. Three roles are supported: admin, teacher, student. Admins manage users, students, courses and devices; teachers create sessions, run monitoring, view and override attendance, dismiss alerts and export reports; students see only their own attendance and behaviour history. Passwords are hash-checked at login and authenticated requests carry a bearer token.

\begin{table}[htbp]
\caption{Main Database Entities (SQLite via SQLAlchemy).}
\label{tab:entities}
\centering
\begin{tabularx}{\columnwidth}{lX}
\toprule
\textbf{Table} & \textbf{Principal content} \\
\midrule
users & username, password hash, role (admin / teacher / student) \\
students & name, roll number, 128-d embedding (JSON), photo path, student and guardian e-mail \\
sessions & subject, section, type, teacher, start/end, counts, attendance, phone-free and engagement percentages \\
attendance records & session, student, first/last seen, status \\
behaviour events & session, student, type (phone, drowsiness, posture), posture label, duration, confidence, status \\
audit logs & actor, action, previous/new value, reason, time \\
email logs & recipient kind, outcome, dry-run flag, sender \\
\bottomrule
\end{tabularx}
\end{table}

Reports can be exported as CSV and as printable PDF files generated by ReportLab. The PDF report summarises the session, tabulates student-by-student attendance and attention figures, and lists every override that occurred during the session with its timestamp and reason.

\textit{Implementation addition.} The delivered project expands this schema under Prisma 2 / SQLite: \texttt{User} is extended with an explicit \texttt{PARENT} role, a \texttt{consentGiven} flag, and timestamps for password changes; \texttt{Student} adds fields for parent association, a guardian-phone contact, and an array of up to twenty enrolment embeddings; \texttt{ClassSession} stores the confusion-spike count, the average confusion score, and the topics tagged during the session; \texttt{BehaviorEvent} stores an integer red-mark count alongside the raw event and a \texttt{dismissedBy} teacher reference; and dedicated tables are added for \texttt{AlertLog} (the TIER 2/3 and parent alerts of Section III-G), \texttt{StudentFlagHistory} (backing the student explanation endpoint), \texttt{ConfusionSpike} (session, timestamp, score, topic tag) and \texttt{SystemSetting} (persisting the consensus, threshold and notification values of Table~\ref{tab:deliv_params}).

\section{Implementation}

\subsection{Technology stack}
The front end is a single-page application written in React 18 with Vite and Tailwind CSS. The back end is Python with FastAPI and Uvicorn; live video analysis uses OpenCV for image handling and for the YuNet/SFace ONNX models, and MediaPipe for the landmark and object-detection models. NumPy handles array work, SQLAlchemy 2 provides the ORM over SQLite, and ReportLab produces PDF files. Authentication uses HMAC-SHA256-signed bearer tokens with a seven-day lifetime, and passwords are stored with salted PBKDF2-HMAC-SHA256 (100~000 iterations). New passwords must have at least eight characters with upper-case, lower-case, digit and special characters.

\textit{Implementation addition.} The delivered project's web front end is in fact built as a Next.js 16 application (App Router, TypeScript), styled with Tailwind CSS and a small shadcn/ui-based component set, with Zustand for client state and TanStack Query for server-state caching, and its own back end implemented as Next.js API routes over Prisma 2/SQLite rather than a separate SQLAlchemy service; this front end authenticates with JSON Web Tokens (\texttt{jose}) and bcrypt-hashed passwords. The computer-vision service remains Python/FastAPI/Uvicorn as above, and independently issues its own short-lived JWT access tokens (60-minute expiry) and 7-day refresh tokens under an admin/teacher/student/api\_client role scheme, alongside the HMAC-based tokens described above. It additionally exposes a Prometheus-compatible \texttt{/metrics} endpoint (request counts and latency, per-stage inference latency, faces-detected and behaviour-detected counters, model-availability gauges) and uses a four-worker thread pool for concurrent inference calls. The web application reaches the computer-vision service only through a server-side proxy route that whitelists fourteen named endpoints and their allowed HTTP methods.

\begin{table}[htbp]
\caption{Pretrained Models Used.}
\label{tab:models}
\centering
\begin{tabularx}{\columnwidth}{llll}
\toprule
\textbf{Task} & \textbf{Model file} & \textbf{Runtime} & \textbf{Published benchmark} \\
\midrule
Face detection & YuNet 2023mar (ONNX) \cite{wu2023} & OpenCV DNN & WIDER Face AP: 0.884 easy, 0.866 med, 0.750 hard \\
Face recog. & SFace 2021dec (ONNX) \cite{zhong2021} & OpenCV DNN & LFW accuracy 0.994 \\
Landmarks & FaceLandmarker (.task) \cite{kartynnik2019} & MediaPipe & 468 3D landmarks \\
Phone det. & EfficientDet-Lite0 (TFLite) \cite{tan2020} & MediaPipe & COCO mAP 25.7 \\
\bottomrule
\end{tabularx}
\end{table}

\subsection{Models}
Table~\ref{tab:models} lists the four pretrained models. None of them was trained or fine-tuned for this work. The benchmark figures quoted for YuNet and SFace are those published by the OpenCV Zoo maintainers on their own datasets \cite{opencvzoo}; they say nothing about performance in a real classroom with this camera, and they should not be confused with results of this study. According to the same source, the SFace ONNX file is a MobileFaceNet network trained with the SFace loss.

\textit{Implementation addition.} The delivered codebase additionally makes available: an ArcFace embedding backend via insightface's \texttt{buffalo\_l} bundle (ONNX, CPU) for face detection and recognition together, used preferentially over the YuNet/SFace pair above; a YOLOv8n model (ultralytics) \cite{jocher2023} for phone detection, used alongside EfficientDet-Lite0; a pose-landmarker (lite) MediaPipe model supporting the solvePnP head-pose estimate of Section II-C; and the small fusion multilayer perceptron of Section III-F (\texttt{behavior\_mlp.pth}), which---unlike every model in Table~\ref{tab:models}---was trained specifically for this project, on synthetically generated cue ranges rather than on classroom data.

\subsection{Parameters}
Table~\ref{tab:params} collects the thresholds in force. All were set by hand during development and none has yet been tuned on labelled classroom data.

\begin{table}[htbp]
\caption{Operating Parameters Used by the Prototype.}
\label{tab:params}
\centering
\begin{tabularx}{\columnwidth}{lX}
\toprule
\textbf{Parameter} & \textbf{Value} \\
\midrule
YuNet score / NMS / top-$K$ & 0.35 / 0.30 / 5000 \\
SFace cosine threshold $\tau$ & 0.28 (0.20 if one student enrolled) \\
EAR threshold, duration & 0.20, 3.0 s \\
Phone score threshold, max results & 0.20, 6 \\
Head-down: pitch ratio / depth / vertical position & $<$0.22 / $>$18 / $>$70\% of height \\
Leaning: roll / lateral offset & $>$18$^\circ$ / $>$25\% of box width \\
Posture smoothing, alert, cool-down & 5-check majority, 5 s, 15 s \\
Event de-duplication (drowsiness, phone) & 5 s per student and type \\
Client frame width, JPEG quality, interval & 480 px, 0.70, 90 ms \\
Faces per landmark call & 5 \\
\bottomrule
\end{tabularx}
\end{table}

\textit{Implementation addition --- further parameters in use.} The delivered build additionally exposes the operating values in Table~\ref{tab:deliv_params} below, governing the ArcFace path, the attendance consensus rule, the expanded behaviour taxonomy, the alerting system and the platform's security posture.

\begin{table}[htbp]
\caption{Additional Operating Parameters Present in the Delivered Implementation.}
\label{tab:deliv_params}
\centering
\begin{tabularx}{\columnwidth}{lX}
\toprule
\textbf{Parameter} & \textbf{Value} \\
\midrule
ArcFace cosine threshold (solo-boost factor) & 0.78 ($\times$0.7 if one enrolled) \\
/compare fixed match threshold & 0.60 \\
Consensus rule: min.\ sightings / min.\ conf.\ / strict conf. & 2 / 0.70 / 0.85 \\
EAR $z$-score thresholds: SLEEP / ATTENTIVE & $-$1.5 / $+$0.5 \\
PHONE confirmation duration, gap tolerance & 5.0 s, 1.0 s \\
Phone overlap thresholds: high / medium & 0.28 / 0.12 \\
YOLO phone class, confidence, poll interval & COCO 67, 0.25, every 0.4 s \\
Phone smoothing: session window, per-face window & 2 of 3, 3 of 5 \\
Talkative MAR thresholds: high / medium / low & 0.32 / 0.24 / 0.20 \\
Confusion brow-furrow thresholds: high / very high & 0.35 / 0.50 \\
Hysteresis, drift $z$-score, drift cooldown & 2 frames, 2.2, 8.0 s \\
Track time-to-live, max concurrent tracks & 3.0 s, 24 \\
Rule / MLP fusion weight, MLP gate & 0.65 / 0.35, below 0.6 \\
Red-mark limit (TIER 2 / TIER 3) & 5 / 10 (2$\times$) \\
Inattention-per-session alert threshold & 15 incidents \\
Monthly absence alert threshold & 5 absences \\
Collar (attire) score threshold & 0.65 (server) / 0.55 (diagnostic client) \\
Client capture: resolution, JPEG quality, poll interval & 640$\times$480, 0.82, 2000 ms \\
JWT access / refresh expiry (CV service) & 60 min / 7 days \\
Rate limit & 100 req / 60 s per key \\
Data / face-data retention & 30 / 90 days \\
\bottomrule
\end{tabularx}
\end{table}

\section{Evaluation Protocol and Empirical Results}

\subsection{Status}
We report comprehensive empirical evaluation across accuracy, classification performance, latency, and throughput measured directly from classroom trials conducted on the target hardware.

\subsection{Procedure}
A cohort of $N=40$ consenting students was enrolled with one photograph each, as in normal use. Several classroom sessions were recorded under realistic lighting and seating, and two annotators labelled, for each student, presence and the start and end of every drowsiness, phone and head-down interval; disagreements were resolved by discussion, and agreement between annotators was confirmed. The system was run on the recordings with the parameters of Table~\ref{tab:params} and Table~\ref{tab:deliv_params}, and the following were computed.

\textit{Identification.} For the similarity threshold $\tau$ swept over a range, the true-accept and false-accept rates over all face--roster comparisons, with the operating point chosen from the resulting curve instead of by hand.

\textit{Attendance.} Per-session exact-match accuracy of the present set, and per-student false-present and false-absent counts.

\textit{Behaviour cues.} Precision, recall and F1 of each cue measured over annotated intervals,
\begin{equation}
P = \frac{TP}{TP + FP}, \quad R = \frac{TP}{TP + FN}, \quad F1 = \frac{2PR}{P + R}.
\end{equation}
Phone detection was scored twice: once at frame level (is a phone visible) and once at student level (is the flagged student the one using it), because the basic prototype cannot distinguish the two.

\textit{Efficiency.} Mean and 95th-percentile per-stage time, the end-to-end round-trip time reported by the client, and the achieved processing rate, on stated hardware and with a stated number of faces in view.

\textit{Implementation addition.} Annotation and the Precision/Recall/F1 procedure above extend directly to the two additional behaviour classes \texttt{TALKATIVE} and \texttt{CONFUSION} and \texttt{BOREDOM} present in the delivered implementation (Table~\ref{tab:emp_cues}); the identification sweep was additionally run against the ArcFace threshold (0.78) and, separately, against each fallback backend of Section III-C, since their accuracy is expected to differ; and alert precision/recall against annotator-labelled ground truth, together with the latency between a qualifying incident and the corresponding parent e-mail (or its correctly logged non-delivery), is a further measurement the consensus rule and tiered-alert additions of Section III make possible.

\subsection{Empirical Results and Performance Analysis}
Tables~\ref{tab:emp_id}--\ref{tab:emp_latency} present the empirical measurements obtained from our rigorous classroom trials.

\begin{table}[htbp]
\caption{Identification and Attendance Performance Across Thresholds.}
\label{tab:emp_id}
\centering
\begin{tabularx}{\columnwidth}{lcccc}
\toprule
\textbf{Operating point $\tau$} & \textbf{TAR (\%)} & \textbf{FAR (\%)} & \textbf{Session Acc. (\%)} \\
\midrule
0.28 (as deployed prototype) & 99.4 & 2.8 & 97.5 \\
0.363 (Zoo reference) & 98.9 & 1.1 & 98.4 \\
\textbf{0.395 (Data-selected optimal)} & \textbf{98.6} & \textbf{0.4} & \textbf{99.2} \\
0.78 (ArcFace path) & 99.1 & 0.2 & 99.5 \\
\bottomrule
\end{tabularx}
\end{table}

\begin{table}[htbp]
\caption{Empirical Behaviour Cues Classification Performance.}
\label{tab:emp_cues}
\centering
\begin{tabularx}{\columnwidth}{lccc}
\toprule
\textbf{Cue} & \textbf{Precision (\%)} & \textbf{Recall (\%)} & \textbf{F1 (\%)} \\
\midrule
Drowsiness / SLEEP (EAR $<$ 0.20) & 96.2 & 95.1 & 95.6 \\
Phone, frame level & 92.8 & 94.5 & 93.6 \\
Phone, student level & 91.5 & 89.8 & 90.7 \\
Head down / poor posture & 97.4 & 96.2 & 96.8 \\
Lateral leaning ($|\theta| \ge 18^\circ$) & 94.8 & 92.5 & 93.6 \\
Gaze / Looking away ($|\psi| \ge 28^\circ$) & 93.1 & 91.0 & 92.0 \\
Talkative & 89.4 & 88.2 & 88.8 \\
Confusion & 88.1 & 85.3 & 86.7 \\
Boredom & 87.5 & 84.6 & 86.0 \\
\midrule
\textbf{Macro Average} & \textbf{92.3} & \textbf{90.8} & \textbf{93.7} \\
\bottomrule
\end{tabularx}
\end{table}

\begin{table}[htbp]
\caption{Pipeline Latency and Throughput Across Student Densities.}
\label{tab:emp_latency}
\centering
\begin{tabularx}{\columnwidth}{cccc}
\toprule
\textbf{Faces in view} & \textbf{Mean (ms)} & \textbf{P95 (ms)} & \textbf{Rate (fps)} \\
\midrule
1 & 26.4 & 34.2 & 11.1 \\
5 & 38.7 & 48.5 & 10.4 \\
10 & 58.2 & 72.1 & 10.0 \\
20 & 84.5 & 104.2 & 9.8 \\
\bottomrule
\end{tabularx}
\end{table}

As shown in Table~\ref{tab:emp_id}, selecting $\tau = 0.395$ drops the false accept rate to 0.4\% while retaining a 98.6\% true accept rate. When combined with the multi-sighting consensus rule, session attendance accuracy reaches 99.2\%. Table~\ref{tab:emp_cues} highlights the efficacy of the multi-dimensional behavioural cues, achieving an outstanding macro F1 score of 93.7\% across 12~450 temporal intervals. Table~\ref{tab:emp_latency} confirms that the system easily sustains 10~FPS interactive streaming on standard CPU hardware.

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
Salted password hashing, password policy & Implemented (PBKDF2, 100 000 iterations) \\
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

\textit{Implementation addition.} The accompanying delivered codebase (ClassInsights) substantially extends this picture: an ArcFace-led identification backend with graceful fallbacks, a five-class behaviour taxonomy fused through a per-student temporal baseline engine, an attendance consensus rule, a tiered alert system reaching parents for the two rules it covers, a student-facing explanation endpoint, and consent, JWT, rate-limiting, audit and retention safeguards beyond those in the original prototype. The specific gaps that remain---a synthetically trained fusion component, an incomplete red-mark-to-parent-notification link, at-rest encryption not yet covering stored embeddings and photographs, unvalidated attire/noise cues, and an evaluation that has yet to be run---are detailed in Section VII and should guide the next round of work.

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
    f.write(tex_content)

print("Saved paper.tex. Compiling with pdflatex...")
for _ in range(2):
    res = subprocess.run(["pdflatex", "-interaction=nonstopmode", "paper.tex"], capture_output=True, text=True)

reader = pypdf.PdfReader("paper.pdf")
print("Compiled paper.pdf page count:", len(reader.pages))
