import React, { useEffect, useRef, useState } from 'react';
import { Play, Square, Users, AlertTriangle, Moon, CheckCircle2, XCircle, Activity, Camera, ShieldAlert, ShieldCheck, Compass, Eye, RotateCcw, Sparkles, FlipHorizontal, Smartphone, Edit3, X, Check, BookOpen, Layers, Clock, UserCheck, Mail, Send, Brain, GraduationCap } from 'lucide-react';
import TargetingReticle from '../components/TargetingReticle';
import TeachingAnalyticsModal from '../components/TeachingAnalyticsModal';
import { apiRequest } from '../api/client';

export default function DashboardPage({
  selectedCameraId,
  sessionActive,
  setSessionActive,
  sessionMode: propSessionMode,
  setSessionMode: propSetSessionMode,
  setLatencyMs,
  setWsConnected
}) {
  const videoRef = useRef(null);
  const canvasRef = useRef(null);
  const wsRef = useRef(null);
  const containerRef = useRef(null);

  // Subject / Section / Session Config State
  const [subjectOptions, setSubjectOptions] = useState([
    'Machine Learning',
    'Computer Networks',
    'DBMS',
    'Software Engineering',
    'Data Structures & Algorithms'
  ]);
  const [sectionOptions, setSectionOptions] = useState(['CSE-A', 'CSE-B', 'CSE-C', 'ISE-A', 'ECE-A']);
  const [subject, setSubject] = useState('');
  const [section, setSection] = useState('');
  
  const [internalMode, setInternalMode] = useState('regular'); // 'regular' | 'exam'
  const sessionMode = propSessionMode !== undefined ? propSessionMode : internalMode;
  const setSessionMode = propSetSessionMode !== undefined ? propSetSessionMode : setInternalMode;
  const sessionModeRef = useRef(sessionMode);

  useEffect(() => {
    sessionModeRef.current = sessionMode;
  }, [sessionMode]);

  const [activeSessionInfo, setActiveSessionInfo] = useState(null);

  const [faces, setFaces] = useState([]);
  const [phones, setPhones] = useState([]);
  const [stats, setStats] = useState({
    present_count: 0,
    total_enrolled: 0,
    attentive_count: 0,
    not_attentive_count: 0,
    attentiveness_pct: 100.0,
    alert_count: 0
  });
  const [roster, setRoster] = useState([]);
  const [eventLogs, setEventLogs] = useState([]);
  const [isMirrored, setIsMirrored] = useState(false);

  // Video resolution and DOM container dimensions
  const [videoDimensions, setVideoDimensions] = useState({ width: 640, height: 480 });
  const [frameDimensions, setFrameDimensions] = useState({ width: 480, height: 360 });
  const [containerDimensions, setContainerDimensions] = useState({ width: 640, height: 480 });
  const [liveFps, setLiveFps] = useState(30);
  const frameCountRef = useRef(0);
  const lastFpsTimeRef = useRef(performance.now());

  // Manual Attendance Override Modal State
  const [overrideModalOpen, setOverrideModalOpen] = useState(false);
  const [selectedStudentForOverride, setSelectedStudentForOverride] = useState(null);
  const [overrideStatus, setOverrideStatus] = useState('present');
  const [overrideReason, setOverrideReason] = useState('Face recognition missed student');
  const [overrideLoading, setOverrideLoading] = useState(false);

  // ---------------------------------------------------------------------------
  // Load Session Options & Active Session on Mount
  // ---------------------------------------------------------------------------
  useEffect(() => {
    apiRequest('/sessions/options')
      .then((opts) => {
        if (opts.subjects?.length) setSubjectOptions(opts.subjects);
        if (opts.sections?.length) setSectionOptions(opts.sections);
        // session_types no longer used
      })
      .catch((err) => console.error('Failed to load session options:', err));

    apiRequest('/sessions/active')
      .then((res) => {
        if (res.active && res.session) {
          setSessionActive(true);
          setActiveSessionInfo(res.session);
          setSubject(res.session.subject || '');
          setSection(res.session.section || '');
          if (res.session.is_exam_mode) {
            setSessionMode('exam');
          } else {
            setSessionMode('regular');
          }
        }
      })
      .catch((err) => console.error('Failed to check active session:', err));
  }, []);

  // ---------------------------------------------------------------------------
  // Monitor Container Size for Reticle Coordinate Scaling
  // ---------------------------------------------------------------------------
  useEffect(() => {
    const updateContainerSize = () => {
      if (containerRef.current) {
        setContainerDimensions({
          width: containerRef.current.clientWidth,
          height: containerRef.current.clientHeight,
        });
      }
    };

    updateContainerSize();
    window.addEventListener('resize', updateContainerSize);

    const resizeObserver = new ResizeObserver(() => updateContainerSize());
    if (containerRef.current) {
      resizeObserver.observe(containerRef.current);
    }

    return () => {
      window.removeEventListener('resize', updateContainerSize);
      resizeObserver.disconnect();
    };
  }, []);

  // ---------------------------------------------------------------------------
  // Camera Setup & Switching
  // ---------------------------------------------------------------------------
  useEffect(() => {
    let currentStream = null;

    async function initCamera() {
      try {
        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
          console.error("Camera access not supported on this browser");
          return;
        }

        const constraints = {
          video: selectedCameraId
            ? { deviceId: { exact: selectedCameraId }, width: { ideal: 640 }, height: { ideal: 480 } }
            : { width: { ideal: 640 }, height: { ideal: 480 } },
        };

        const stream = await navigator.mediaDevices.getUserMedia(constraints);
        currentStream = stream;

        if (videoRef.current) {
          videoRef.current.srcObject = stream;
          videoRef.current.onloadedmetadata = () => {
            videoRef.current.play();
            setVideoDimensions({
              width: videoRef.current.videoWidth || 640,
              height: videoRef.current.videoHeight || 480,
            });
          };
        }
      } catch (err) {
        console.error("Error accessing webcam:", err);
      }
    }

    initCamera();

    return () => {
      if (currentStream) {
        currentStream.getTracks().forEach((track) => track.stop());
      }
    };
  }, [selectedCameraId]);

  // ---------------------------------------------------------------------------
  // Load Enrolled Roster
  // ---------------------------------------------------------------------------
  const fetchRoster = async () => {
    try {
      const data = await apiRequest('/students');
      
      // If active session, fetch current session details to get accurate override status
      let currentSessionRoster = {};
      if (activeSessionInfo?.id) {
        try {
          const sessDetail = await apiRequest(`/sessions/${activeSessionInfo.id}`);
          if (sessDetail.roster) {
            sessDetail.roster.forEach(r => {
              currentSessionRoster[r.id] = r.status;
            });
          }
          if (sessDetail.events) {
            setEventLogs(sessDetail.events);
          }
        } catch (err) {
          console.error("Error fetching session detail:", err);
        }
      }

      setRoster(data.map(s => ({
        ...s,
        status: currentSessionRoster[s.id] || 'absent',
        attentiveness: 'attentive'
      })));
      setStats(prev => ({ ...prev, total_enrolled: data.length }));
    } catch (e) {
      console.error("Failed to load roster:", e);
    }
  };

  useEffect(() => {
    fetchRoster();
  }, [activeSessionInfo]);

  // ---------------------------------------------------------------------------
  // WebSocket Client Frame Streaming
  // ---------------------------------------------------------------------------
  useEffect(() => {
    const wsProtocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${wsProtocol}//${window.location.host}/ws/stream`;

    const ws = new WebSocket(wsUrl);
    wsRef.current = ws;

    // Ping-pong flow control: only one frame in-flight at a time
    const isSendingRef = { current: false };
    const lastSendTimeRef = { current: 0 };
    const pingTimerRef = { current: null };

    const captureAndSend = () => {
      const tNow = performance.now();
      // Watchdog: if previous frame is stuck >200ms, release the lock
      if (isSendingRef.current && (tNow - lastSendTimeRef.current) > 200) {
        isSendingRef.current = false;
      }
      if (isSendingRef.current) return;

      if (
        ws &&
        ws.readyState === WebSocket.OPEN &&
        videoRef.current &&
        canvasRef.current &&
        videoRef.current.readyState === 4
      ) {
        isSendingRef.current = true;
        lastSendTimeRef.current = tNow;

        const canvas = canvasRef.current;
        const video = videoRef.current;
        const ctx = canvas.getContext('2d');

        const targetWidth = 480;
        const scale = targetWidth / video.videoWidth;
        const targetHeight = Math.round(video.videoHeight * scale);

        canvas.width = targetWidth;
        canvas.height = targetHeight;

        ctx.drawImage(video, 0, 0, targetWidth, targetHeight);

        const jpegData = canvas.toDataURL('image/jpeg', 0.65);
        const sendPayload = JSON.stringify({
          frame: jpegData,
          t_sent: tNow,
          mode: sessionModeRef.current === 'exam' ? 'exam' : 'regular'
        });

        ws.send(sendPayload);
      }
    };

    ws.onopen = () => {
      console.log('[+] WebSocket connected to detection backend');
      setWsConnected(true);
      isSendingRef.current = false;
      // Kick off the first frame
      captureAndSend();
    };

    ws.onclose = () => {
      console.log('[-] WebSocket disconnected');
      setWsConnected(false);
      isSendingRef.current = false;
      if (pingTimerRef.current) clearTimeout(pingTimerRef.current);
    };

    ws.onerror = (err) => {
      console.error('[X] WebSocket error:', err);
      setWsConnected(false);
      isSendingRef.current = false;
    };

    ws.onmessage = (event) => {
      isSendingRef.current = false;
      const tNow = performance.now();

      // Track rolling live FPS
      frameCountRef.current += 1;
      const elapsedFps = tNow - lastFpsTimeRef.current;
      if (elapsedFps >= 1000) {
        const computedFps = Math.round((frameCountRef.current * 1000) / elapsedFps);
        setLiveFps(computedFps);
        frameCountRef.current = 0;
        lastFpsTimeRef.current = tNow;
      }

      try {
        const data = JSON.parse(event.data);

        if (data.t_sent) {
          const lat = Math.round(tNow - data.t_sent);
          setLatencyMs(lat);
        }

        if (data.frame_w && data.frame_h) {
          setFrameDimensions({ width: data.frame_w, height: data.frame_h });
        }

        if (data.faces) {
          setFaces(data.faces);

          const faceMap = new Map();
          const postureMap = new Map();
          data.faces.filter(f => f.recognized).forEach(f => {
            faceMap.set(f.usn, f.attentiveness);
            if (f.posture) postureMap.set(f.usn, f.posture);
          });

          setRoster(prev => prev.map(st => ({
            ...st,
            status: faceMap.has(st.usn) ? 'present' : st.status,
            attentiveness: faceMap.has(st.usn) ? faceMap.get(st.usn) : 'attentive',
            posture: postureMap.has(st.usn) ? postureMap.get(st.usn) : (st.posture || 'UPRIGHT')
          })));
        }

        if (data.phones) {
          setPhones(data.phones);
        }

        if (data.stats) {
          setStats(data.stats);
        }

        if (data.events && data.events.length > 0) {
          setEventLogs(prev => {
            const existingIds = new Set(prev.map(e => e.id).filter(Boolean));
            const newEvts = data.events.filter(e => !e.id || !existingIds.has(e.id));
            return [...newEvts, ...prev];
          });
        }

      } catch (e) {
        console.error("Error parsing WS message:", e);
      }

      // Ping-pong: send next frame ~88ms after processing (targets 10 FPS)
      if (pingTimerRef.current) clearTimeout(pingTimerRef.current);
      pingTimerRef.current = setTimeout(captureAndSend, 88);
    };

    // Watchdog interval: if backend goes silent, retry every 110ms
    const watchdog = setInterval(() => {
      const tNow = performance.now();
      if (!isSendingRef.current || (tNow - lastSendTimeRef.current) > 300) {
        captureAndSend();
      }
    }, 110);

    return () => {
      clearInterval(watchdog);
      if (pingTimerRef.current) clearTimeout(pingTimerRef.current);
      if (ws.readyState === WebSocket.OPEN) {
        ws.close();
      }
    };
  }, []);


  // ---------------------------------------------------------------------------
  // Session Controls (Start / End Class)
  // ---------------------------------------------------------------------------
  const handleStartSession = async () => {
    if (!subject || !section) {
      alert('Please select both a Subject and Section before starting class.');
      return;
    }

    const autoName = `${subject} - ${section}`;

    try {
      const isExam = sessionMode === 'exam';
      const res = await apiRequest('/sessions/start', {
        method: 'POST',
        body: JSON.stringify({
          session_name: autoName,
          subject: subject,
          section: section,
          session_type: isExam ? 'Exam Mode' : 'Regular Class',
          is_exam_mode: isExam
        })
      });
      setSessionActive(true);
      setActiveSessionInfo(res.session);
      setEventLogs([]);
      fetchRoster();
    } catch (e) {
      alert(`Error starting session: ${e.message}`);
    }
  };

  // Session Summary Modal State
  const [sessionSummaryModalOpen, setSessionSummaryModalOpen] = useState(false);
  const [sessionSummaryData, setSessionSummaryData] = useState(null);
  const [teachingAnalysisData, setTeachingAnalysisData] = useState(null);
  const [teachingModalOpen, setTeachingModalOpen] = useState(false);
  const [finishedSessionId, setFinishedSessionId] = useState(null);
  const [sendingReports, setSendingReports] = useState(false);
  const [reportSendResult, setReportSendResult] = useState(null);

  // Calculate Class Engagement Score metrics purely from existing data
  const attendanceScore = Math.round(((stats.present_count || 0) / Math.max(1, stats.total_enrolled || 1)) * 100);

  const phoneAlertUsns = new Set(
    eventLogs
      .filter(e => e.event_type === 'phone_usage' && e.status !== 'dismissed')
      .map(e => e.usn)
      .filter(Boolean)
  );

  const monitoredCount = (stats.present_count || 0) > 0 ? stats.present_count : Math.max(1, stats.total_enrolled || 1);
  const phoneFreeCount = Math.max(0, monitoredCount - phoneAlertUsns.size);
  const phoneFreeScore = Math.round((phoneFreeCount / Math.max(1, monitoredCount)) * 100);

  // Posture Score (Upright / Monitored * 100)
  const postureStats = stats.class_posture_stats || { upright: 0, leaning: 0, head_down: 0, poor_posture: 0 };
  const uprightCount = postureStats.upright || 0;
  const postureScore = Math.min(100, Math.round(((uprightCount > 0 ? uprightCount : monitoredCount) / Math.max(1, monitoredCount)) * 100));

  // Dynamically normalized weights (Attendance 43.75%, Phone-Free 31.25%, Posture 25.0%)
  const engagementScore = Math.round(
    (attendanceScore * 0.4375) + (phoneFreeScore * 0.3125) + (postureScore * 0.25)
  );

  const handleEndSession = async () => {
    try {
      const res = await apiRequest('/sessions/end', { method: 'POST' });
      setSessionActive(false);
      setActiveSessionInfo(null);
      setFinishedSessionId(res.session_id || null);
      setReportSendResult(null);

      const analysis = res.teaching_analysis || res.summary?.teaching_analysis;
      if (analysis) {
        setTeachingAnalysisData(analysis);
      }

      if (res.summary) {
        setSessionSummaryData(res.summary);
        setSessionSummaryModalOpen(true);
      } else {
        alert('Class session finalized and attendance records saved!');
      }
    } catch (e) {
      alert(`Error ending session: ${e.message}`);
    }
  };

  const handleSendReports = async () => {
    if (!finishedSessionId) return;
    setSendingReports(true);
    setReportSendResult(null);
    try {
      const res = await apiRequest(`/sessions/${finishedSessionId}/send-reports`, { method: 'POST' });
      setReportSendResult(res);
    } catch (e) {
      setReportSendResult({ error: e.message || 'Failed to send reports.' });
    } finally {
      setSendingReports(false);
    }
  };

  // ---------------------------------------------------------------------------
  // Manual Attendance Override Handler
  // ---------------------------------------------------------------------------
  const openAttendanceOverrideModal = (student) => {
    setSelectedStudentForOverride(student);
    setOverrideStatus(student.status === 'present' ? 'present' : 'present'); // default toggle recommendation
    setOverrideReason('Face recognition missed student');
    setOverrideModalOpen(true);
  };

  const handleSaveAttendanceOverride = async () => {
    if (!selectedStudentForOverride) return;

    setOverrideLoading(true);
    try {
      const res = await apiRequest('/attendance/override', {
        method: 'POST',
        body: JSON.stringify({
          student_id: selectedStudentForOverride.id,
          usn: selectedStudentForOverride.usn,
          session_id: activeSessionInfo?.id,
          status: overrideStatus,
          reason: overrideReason
        })
      });

      // Update local roster status
      setRoster(prev => prev.map(st => 
        st.id === selectedStudentForOverride.id ? { ...st, status: overrideStatus } : st
      ));

      if (res.present_count !== undefined) {
        setStats(prev => ({ ...prev, present_count: res.present_count }));
      }

      setOverrideModalOpen(false);
      setSelectedStudentForOverride(null);
    } catch (err) {
      alert(`Failed to override attendance: ${err.message}`);
    } finally {
      setOverrideLoading(false);
    }
  };

  // ---------------------------------------------------------------------------
  // Manual Behaviour Event Override Handler (Confirm / Dismiss)
  // ---------------------------------------------------------------------------
  const handleBehaviourOverride = async (eventId, action) => {
    try {
      const res = await apiRequest('/behaviour/override', {
        method: 'POST',
        body: JSON.stringify({
          event_id: eventId,
          action: action, // "confirm" | "dismiss"
          reason: `Teacher manually ${action}ed alert`
        })
      });

      // Update local event log status
      setEventLogs(prev => prev.map(evt => 
        evt.id === eventId ? { ...evt, status: res.new_status } : evt
      ));

      // Recalculate confirmed alert count stats
      const confirmedCount = eventLogs.filter(e => e.id === eventId ? res.new_status === 'confirmed' : (e.status === 'confirmed' || !e.status)).length;
      setStats(prev => ({ ...prev, alert_count: confirmedCount }));

    } catch (err) {
      alert(`Failed to update alert: ${err.message}`);
    }
  };

  return (
    <div className="max-w-7xl mx-auto px-4 py-6 space-y-6">
      {/* Hidden canvas for client frame downscaling */}
      <canvas ref={canvasRef} className="hidden" />

      {/* TOP-LEVEL MODE SWITCHER: NORMAL ATTENDANCE vs EXAM PROCTORING */}
      <div className="bg-dark-card border border-dark-border rounded-2xl p-4 shadow-xl flex flex-col md:flex-row items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className={`w-10 h-10 rounded-xl flex items-center justify-center font-bold shadow-md transition-colors ${
            sessionMode === 'exam' ? 'bg-indigo-600 text-white shadow-indigo-500/40' : 'bg-brand-teal text-white shadow-teal-500/40'
          }`}>
            {sessionMode === 'exam' ? <ShieldAlert className="w-5 h-5 text-white" /> : <BookOpen className="w-5 h-5 text-white" />}
          </div>
          <div>
            <div className="flex items-center gap-2.5">
              <h2 className="font-display font-bold text-base text-white">
                {sessionMode === 'exam' ? 'Exam Proctoring Section' : 'Normal Classroom Attendance Section'}
              </h2>
              <span className={`text-[10px] font-mono px-2 py-0.5 rounded-full border font-bold ${
                sessionMode === 'exam'
                  ? 'bg-indigo-500/20 text-indigo-300 border-indigo-500/40 animate-pulse'
                  : 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40'
              }`}>
                {sessionMode === 'exam' ? 'EXAM PROCTORING ACTIVE' : 'CLASS ATTENDANCE ACTIVE'}
              </span>
            </div>
            <p className="text-xs text-dark-muted font-mono mt-0.5">
              {sessionMode === 'exam'
                ? 'AI is actively monitoring head poses (Yaw/Pitch), peeping at desk/paper, turning back, and cell phones.'
                : 'AI is tracking student face attendance, attention rate, drowsiness, and desk posture.'}
            </p>
          </div>
        </div>

        <div className="flex items-center bg-dark-bg p-1.5 rounded-xl border border-dark-border gap-1.5 w-full md:w-auto">
          <button
            type="button"
            onClick={() => setSessionMode('regular')}
            className={`flex-1 md:flex-none flex items-center justify-center gap-2 px-5 py-2.5 rounded-lg text-xs font-mono font-bold transition-all cursor-pointer ${
              sessionMode === 'regular'
                ? 'bg-brand-teal text-white shadow-lg shadow-teal-500/30'
                : 'text-dark-muted hover:text-white hover:bg-dark-card'
            }`}
          >
            <BookOpen className="w-4 h-4" />
            Normal Attendance Mode
          </button>
          <button
            type="button"
            onClick={() => setSessionMode('exam')}
            className={`flex-1 md:flex-none flex items-center justify-center gap-2 px-5 py-2.5 rounded-lg text-xs font-mono font-bold transition-all cursor-pointer ${
              sessionMode === 'exam'
                ? 'bg-indigo-600 text-white shadow-lg shadow-indigo-500/40'
                : 'text-dark-muted hover:text-white hover:bg-dark-card'
            }`}
          >
            <ShieldAlert className="w-4 h-4 text-indigo-300" />
            Exam Proctor Mode
          </button>
        </div>
      </div>

      {/* TOP SESSION MANAGEMENT PANEL */}
      <div className="bg-dark-card border border-dark-border rounded-2xl p-5 shadow-xl space-y-4">
        {!sessionActive ? (
          /* START CLASS CONFIGURATION PANEL */
          <div className="space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between border-b border-dark-border/60 pb-3 gap-3">
              <div className="flex items-center gap-2.5">
                <div className={`w-8 h-8 rounded-xl flex items-center justify-center font-bold ${
                  sessionMode === 'exam' ? 'bg-indigo-600/20 text-indigo-400' : 'bg-brand-teal/20 text-brand-teal'
                }`}>
                  {sessionMode === 'exam' ? <ShieldAlert className="w-4 h-4" /> : <BookOpen className="w-4 h-4" />}
                </div>
                <div>
                  <h2 className="font-display font-bold text-base text-white">
                    {sessionMode === 'exam' ? 'Configure Exam Proctoring Session' : 'Start Classroom Attendance Session'}
                  </h2>
                  <p className="text-xs text-dark-muted font-mono">
                    {sessionMode === 'exam'
                      ? 'AI will monitor examinee head rotation angles, turning back, peeping, and cell phones.'
                      : 'Select subject and section details before starting regular class attendance.'}
                  </p>
                </div>
              </div>

              <div className="flex items-center gap-2 self-end sm:self-auto">
                {/* Normal vs Exam Mode Switcher */}
                <div className="flex items-center bg-dark-bg p-1 rounded-xl border border-dark-border">
                  <button
                    type="button"
                    onClick={() => setSessionMode('regular')}
                    className={`px-3 py-1.5 rounded-lg text-xs font-mono font-medium transition-all cursor-pointer ${
                      sessionMode === 'regular'
                        ? 'bg-brand-teal text-white shadow-md'
                        : 'text-dark-muted hover:text-white'
                    }`}
                  >
                    Normal Attendance
                  </button>
                  <button
                    type="button"
                    onClick={() => setSessionMode('exam')}
                    className={`px-3 py-1.5 rounded-lg text-xs font-mono font-bold flex items-center gap-1.5 transition-all cursor-pointer ${
                      sessionMode === 'exam'
                        ? 'bg-indigo-600 text-white shadow-md shadow-indigo-500/30'
                        : 'text-dark-muted hover:text-white'
                    }`}
                  >
                    <ShieldAlert className="w-3.5 h-3.5 text-indigo-300" />
                    Exam Mode
                  </button>
                </div>

                <button
                  type="button"
                  onClick={() => setIsMirrored(prev => !prev)}
                  className={`px-3 py-1.5 rounded-xl text-xs font-mono flex items-center gap-1.5 border transition-all ${
                    isMirrored
                      ? 'bg-brand-teal text-white border-brand-teal'
                      : 'bg-dark-bg text-slate-300 border-dark-border hover:text-white'
                  }`}
                  title="Toggle Camera Mirroring"
                >
                  <FlipHorizontal className="w-3.5 h-3.5" />
                  {isMirrored ? 'Mirrored' : 'Normal'}
                </button>
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div>
                <label className="block text-xs font-mono uppercase text-slate-400 mb-1">
                  Subject <span className="text-rose-400">*</span>
                </label>
                <select
                  value={subject}
                  onChange={(e) => setSubject(e.target.value)}
                  className="w-full bg-dark-bg border border-dark-border rounded-xl px-3 py-2 text-xs text-white focus:outline-none focus:border-brand-teal font-sans"
                >
                  <option value="">-- Select Subject --</option>
                  {subjectOptions.map((s, idx) => (
                    <option key={idx} value={s}>{s}</option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-mono uppercase text-slate-400 mb-1">
                  Section <span className="text-rose-400">*</span>
                </label>
                <select
                  value={section}
                  onChange={(e) => setSection(e.target.value)}
                  className="w-full bg-dark-bg border border-dark-border rounded-xl px-3 py-2 text-xs text-white focus:outline-none focus:border-brand-teal font-sans"
                >
                  <option value="">-- Select Section --</option>
                  {sectionOptions.map((sec, idx) => (
                    <option key={idx} value={sec}>{sec}</option>
                  ))}
                </select>
              </div>

              <div className="flex flex-col justify-end">
                <button
                  onClick={handleStartSession}
                  disabled={!subject || !section}
                  className={`w-full py-2 px-4 rounded-xl text-xs font-medium flex items-center justify-center gap-2 shadow-lg transition-all ${
                    subject && section
                      ? sessionMode === 'exam'
                        ? 'bg-indigo-600 hover:bg-indigo-500 text-white font-bold cursor-pointer shadow-indigo-500/25'
                        : 'bg-emerald-600 hover:bg-emerald-500 text-white cursor-pointer glow-teal'
                      : 'bg-slate-800 text-slate-500 cursor-not-allowed border border-slate-700'
                  }`}
                >
                  <Play className="w-4 h-4 fill-current" />
                  {sessionMode === 'exam' ? 'Start Exam Proctoring' : 'Start Class Session'}
                </button>
              </div>
            </div>

            {(!subject || !section) && (
              <p className="text-[11px] font-mono text-rose-400 flex items-center gap-1.5 pt-1">
                <AlertTriangle className="w-3.5 h-3.5" />
                Select both Subject and Section to enable the Start button.
              </p>
            )}
          </div>
        ) : (
          /* LIVE ACTIVE CLASS STATUS BAR */
          <div className="flex flex-col md:flex-row items-center justify-between gap-4">
            <div className="flex items-center gap-4 w-full md:w-auto">
              <div className="relative">
                <div className="w-4 h-4 rounded-full bg-emerald-500 animate-ping absolute top-0 left-0" />
                <div className="w-4 h-4 rounded-full bg-emerald-500 relative" />
              </div>
              <div>
                <div className="flex items-center gap-2">
                  <h2 className="font-display font-bold text-lg text-white tracking-tight">
                    {subject} ({section})
                  </h2>
                  <span className={`text-xs font-mono font-medium px-2 py-0.5 rounded-full border ${
                    sessionMode === 'exam'
                      ? 'bg-rose-500/20 text-rose-400 border-rose-500/30 font-bold animate-pulse'
                      : 'bg-emerald-500/20 text-emerald-400 border-emerald-500/30'
                  }`}>
                    {sessionMode === 'exam' ? 'LIVE EXAM PROCTORING' : 'LIVE CLASS'}
                  </span>
                </div>
                <p className="text-xs text-dark-muted font-mono mt-0.5 flex items-center gap-3">
                  <span>Teacher: <strong className="text-slate-200">{activeSessionInfo?.teacher_username || 'Teacher'}</strong></span>
                  <span>•</span>
                  <span>Started: <strong className="text-slate-200">{activeSessionInfo?.start_time ? new Date(activeSessionInfo.start_time).toLocaleTimeString([], {hour: '2-digit', minute:'2-digit'}) : 'Just now'}</strong></span>
                  <span>•</span>
                  <span>{sessionMode === 'exam' ? 'Examinees:' : 'Present:'} <strong className="text-emerald-400">{stats.present_count} / {stats.total_enrolled}</strong></span>
                </p>
              </div>
            </div>

            <div className="flex items-center gap-3 shrink-0 w-full md:w-auto justify-end">
              <button
                onClick={() => setIsMirrored(prev => !prev)}
                className={`px-3 py-2 rounded-xl text-xs font-mono flex items-center gap-1.5 border transition-all ${
                  isMirrored
                    ? 'bg-brand-teal text-white border-brand-teal'
                    : 'bg-dark-bg text-slate-300 border-dark-border hover:text-white'
                }`}
                title="Toggle Camera Mirroring"
              >
                <FlipHorizontal className="w-3.5 h-3.5" />
                {isMirrored ? 'Mirrored' : 'Normal View'}
              </button>

              <button
                onClick={handleEndSession}
                className="bg-rose-600 hover:bg-rose-500 text-white font-medium px-5 py-2 rounded-xl text-xs flex items-center gap-2 shadow-lg glow-red transition-all cursor-pointer"
              >
                <Square className="w-4 h-4 fill-white" />
                {sessionMode === 'exam' ? 'Conclude Exam' : 'End Class Session'}
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Main Grid: Video Stream + Panels */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left Column: Live Camera Video Feed (2 Spans) */}
        <div className="lg:col-span-2 space-y-4">
          <div
            ref={containerRef}
            className="relative bg-dark-surface border border-dark-border rounded-2xl overflow-hidden shadow-2xl aspect-video flex items-center justify-center"
          >
            {/* HTML5 Live Video Element */}
            <video
              ref={videoRef}
              autoPlay
              playsInline
              muted
              className={`w-full h-full object-cover transition-transform ${isMirrored ? 'scale-x-[-1]' : ''}`}
            />

            {/* SVG Targeting Reticles Overlay for Student Faces */}
            {faces.map((face, idx) => (
              <TargetingReticle
                key={`face-${idx}`}
                face={face}
                frameWidth={frameDimensions.width}
                frameHeight={frameDimensions.height}
                containerWidth={containerDimensions.width}
                containerHeight={containerDimensions.height}
                isMirrored={isMirrored}
                isExamMode={sessionMode === 'exam'}
              />
            ))}

            {/* SVG Targeting Reticles Overlay for Cell Phones */}
            {phones.map((phone, idx) => (
              <TargetingReticle
                key={`phone-${idx}`}
                face={{
                  box: phone.box,
                  name: 'PHONE',
                  status: 'phone_usage',
                  color: '#EC4899',
                  confidence: phone.confidence
                }}
                frameWidth={frameDimensions.width}
                frameHeight={frameDimensions.height}
                containerWidth={containerDimensions.width}
                containerHeight={containerDimensions.height}
                isMirrored={isMirrored}
              />
            ))}

            {/* Stream Status Overlay Badge */}
            <div className="absolute top-3 left-3 bg-black/60 backdrop-blur-md px-3 py-1.5 rounded-xl border border-white/10 flex items-center gap-2 text-xs font-mono">
              <Camera className="w-3.5 h-3.5 text-brand-accent animate-pulse" />
              <span className="text-slate-200">
                LIVE FEED ({videoDimensions.width}x{videoDimensions.height}) • <span className="text-emerald-400 font-bold">{liveFps} FPS</span>
              </span>
            </div>

            {/* Top Right Live Attentiveness Badge Overlay */}
            <div className="absolute top-3 right-3 bg-black/60 backdrop-blur-md px-3 py-1.5 rounded-xl border border-white/10 flex items-center gap-2 text-xs font-mono">
              <Sparkles className="w-3.5 h-3.5 text-emerald-400" />
              <span className="text-slate-300">ATTENTIVENESS:</span>
              <span className={`font-bold ${
                (stats.attentiveness_pct || 100) >= 80 ? 'text-emerald-400' :
                (stats.attentiveness_pct || 100) >= 60 ? 'text-amber-400' : 'text-rose-400'
              }`}>
                {stats.attentiveness_pct ?? 100}%
              </span>
            </div>
          </div>

          {/* Quick Realtime Stats Summary Bar */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="bg-dark-card border border-dark-border rounded-xl p-4 flex items-center justify-between">
              <div>
                <p className="text-[11px] font-mono uppercase text-dark-muted">Present Roster</p>
                <p className="text-2xl font-bold font-mono text-emerald-400 mt-1">
                  {stats.present_count} <span className="text-xs text-slate-500">/ {stats.total_enrolled}</span>
                </p>
              </div>
              <Users className="w-6 h-6 text-emerald-400/80" />
            </div>

            <div className="bg-dark-card border border-dark-border rounded-xl p-4 flex items-center justify-between">
              <div className="w-full">
                <div className="flex items-center justify-between">
                  <p className="text-[11px] font-mono uppercase text-dark-muted">Class Attentiveness</p>
                  <span className={`text-xs font-mono font-bold px-2 py-0.5 rounded ${
                    (stats.attentiveness_pct || 100) >= 80 ? 'bg-emerald-500/20 text-emerald-400' :
                    (stats.attentiveness_pct || 100) >= 60 ? 'bg-amber-500/20 text-amber-400' : 'bg-rose-500/20 text-rose-400'
                  }`}>
                    {stats.attentiveness_pct ?? 100}%
                  </span>
                </div>
                <div className="w-full bg-dark-bg h-2 rounded-full overflow-hidden mt-2.5 border border-dark-border">
                  <div
                    className={`h-full transition-all duration-300 ${
                      (stats.attentiveness_pct || 100) >= 80 ? 'bg-emerald-500' :
                      (stats.attentiveness_pct || 100) >= 60 ? 'bg-amber-500' : 'bg-rose-500'
                    }`}
                    style={{ width: `${stats.attentiveness_pct ?? 100}%` }}
                  />
                </div>
                <p className="text-[10px] font-mono text-slate-400 mt-1.5 flex justify-between">
                  <span>{stats.attentive_count ?? 0} Attentive</span>
                  <span>{stats.not_attentive_count ?? 0} Distracted</span>
                </p>
              </div>
            </div>

            <div className="bg-dark-card border border-dark-border rounded-xl p-4 flex items-center justify-between">
              <div>
                <p className="text-[11px] font-mono uppercase text-dark-muted">Behaviour Alerts</p>
                <p className="text-2xl font-bold font-mono text-pink-400 mt-1">{stats.alert_count}</p>
              </div>
              <ShieldAlert className="w-6 h-6 text-pink-400/80" />
            </div>
          </div>
        </div>

        {/* Right Column: Panels */}
        <div className="space-y-6 flex flex-col">
          {sessionMode === 'exam' ? (
            /* EXAM INTEGRITY & MALPRACTICE METRICS PANEL */
            <div className="bg-dark-card border border-indigo-500/30 rounded-2xl p-5 shadow-xl flex flex-col items-center justify-between text-center space-y-3">
              <div className="w-full flex items-center justify-between border-b border-dark-border/60 pb-2.5">
                <h3 className="font-display font-bold text-xs uppercase tracking-wider text-slate-200 flex items-center gap-2">
                  <ShieldCheck className="w-4 h-4 text-indigo-400" />
                  EXAM INTEGRITY
                </h3>
                <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-indigo-500/20 text-indigo-300 border border-indigo-500/30 font-semibold">
                  PROCTORING
                </span>
              </div>

              <div className="my-1">
                <span className="text-4xl font-bold font-mono text-white tracking-tight">
                  {stats.integrity_score !== undefined ? `${stats.integrity_score}%` : '100%'}
                </span>
              </div>

              <div className="w-full bg-dark-bg h-2.5 rounded-full overflow-hidden border border-dark-border">
                <div
                  className={`h-full transition-all duration-500 ${
                    (stats.integrity_score ?? 100) >= 85 ? 'bg-emerald-500' :
                    (stats.integrity_score ?? 100) >= 70 ? 'bg-amber-500' : 'bg-rose-500'
                  }`}
                  style={{ width: `${stats.integrity_score ?? 100}%` }}
                />
              </div>

              <div className="w-full text-xs font-mono space-y-2 py-2.5 border-t border-b border-dark-border/40">
                <div className="flex items-center justify-between text-slate-300">
                  <span className="flex items-center gap-1.5"><Compass className="w-3.5 h-3.5 text-amber-400" /> Head Turns (Side)</span>
                  <span className="font-bold text-amber-400">
                    {eventLogs.filter(e => e.event_type?.includes('head_turn')).length}
                  </span>
                </div>
                <div className="flex items-center justify-between text-slate-300">
                  <span className="flex items-center gap-1.5"><RotateCcw className="w-3.5 h-3.5 text-rose-400" /> Turning Back</span>
                  <span className="font-bold text-rose-400">
                    {eventLogs.filter(e => e.event_type?.includes('turning_back')).length}
                  </span>
                </div>
                <div className="flex items-center justify-between text-slate-300">
                  <span className="flex items-center gap-1.5"><Eye className="w-3.5 h-3.5 text-rose-400" /> Peeping at Paper</span>
                  <span className="font-bold text-rose-400">
                    {eventLogs.filter(e => e.event_type?.includes('peeping')).length}
                  </span>
                </div>
                <div className="flex items-center justify-between text-slate-300">
                  <span className="flex items-center gap-1.5"><Smartphone className="w-3.5 h-3.5 text-pink-400" /> Phone Violations</span>
                  <span className="font-bold text-pink-400">
                    {eventLogs.filter(e => e.event_type?.includes('phone')).length}
                  </span>
                </div>
              </div>

              <div className="w-full text-[11px] font-mono text-dark-muted flex items-center justify-between pt-1">
                <span>Threshold: Yaw &ge; 20°</span>
                <span className="text-emerald-400 font-bold">AI Active</span>
              </div>
            </div>
          ) : (
            <>
              {/* CLASS ENGAGEMENT CARD */}
              <div className="bg-dark-card border border-dark-border rounded-2xl p-5 shadow-xl flex flex-col items-center justify-between text-center">
                <div className="w-full flex items-center justify-between border-b border-dark-border/60 pb-2.5 mb-2">
                  <h3 className="font-display font-bold text-xs uppercase tracking-wider text-slate-300 flex items-center gap-2">
                    <Sparkles className="w-4 h-4 text-brand-teal" />
                    CLASS ENGAGEMENT
                  </h3>
                  <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-brand-teal/20 text-brand-teal border border-brand-teal/30 font-semibold">
                    ANALYTICS
                  </span>
                </div>

                <div className="my-2">
                  <span className="text-4xl font-bold font-mono text-white tracking-tight">{engagementScore}%</span>
                </div>

                <div className="w-full bg-dark-bg h-2.5 rounded-full overflow-hidden border border-dark-border my-2">
                  <div
                    className={`h-full transition-all duration-500 ${
                      engagementScore >= 85 ? 'bg-emerald-500' :
                      engagementScore >= 70 ? 'bg-amber-500' : 'bg-rose-500'
                    }`}
                    style={{ width: `${engagementScore}%` }}
                  />
                </div>

                <div className="w-full text-xs font-mono space-y-1.5 py-3 border-t border-b border-dark-border/40 my-2">
                  <div className="flex items-center justify-between text-slate-300">
                    <span>Attendance</span>
                    <span className="font-bold text-emerald-400">{attendanceScore}%</span>
                  </div>
                  <div className="flex items-center justify-between text-slate-300">
                    <span>Phone-Free</span>
                    <span className="font-bold text-pink-400">{phoneFreeScore}%</span>
                  </div>
                  <div className="flex items-center justify-between text-slate-300">
                    <span>Posture</span>
                    <span className="font-bold text-brand-teal">{postureScore}%</span>
                  </div>
                  <div className="flex items-center justify-between text-slate-400">
                    <span>Attentiveness</span>
                    <span className="text-slate-500 italic">N/A</span>
                  </div>
                </div>

                <div className="mt-1">
                  <span className={`px-3 py-1 rounded-full text-xs font-bold font-mono ${
                    engagementScore >= 85 ? 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/30' :
                    engagementScore >= 70 ? 'bg-amber-500/20 text-amber-400 border border-amber-500/30' :
                    'bg-rose-500/20 text-rose-400 border border-rose-500/30'
                  }`}>
                    {engagementScore >= 85 ? 'Excellent Engagement' :
                     engagementScore >= 70 ? 'Good Engagement' : 'Needs Attention'}
                  </span>
                </div>
              </div>

              {/* CLASS POSTURE ANALYTICS CARD */}
              <div className="bg-dark-card border border-dark-border rounded-2xl p-4 shadow-xl space-y-3">
                <div className="flex items-center justify-between border-b border-dark-border/60 pb-2">
                  <h3 className="font-display font-bold text-xs uppercase tracking-wider text-slate-300 flex items-center gap-2">
                    <Activity className="w-4 h-4 text-brand-teal" />
                    CLASS POSTURE
                  </h3>
                  <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-400 border border-emerald-500/30 font-semibold">
                    LIVE
                  </span>
                </div>

                <div className="grid grid-cols-2 gap-2 text-xs font-mono">
                  <div className="bg-dark-bg/80 border border-emerald-500/30 p-2.5 rounded-xl flex items-center justify-between">
                    <span className="text-slate-300 flex items-center gap-1.5">
                      <span className="w-2 h-2 rounded-full bg-emerald-500 inline-block" /> Upright:
                    </span>
                    <strong className="text-emerald-400 text-sm font-bold">{stats.class_posture_stats?.upright ?? 0}</strong>
                  </div>

                  <div className="bg-dark-bg/80 border border-amber-500/30 p-2.5 rounded-xl flex items-center justify-between">
                    <span className="text-slate-300 flex items-center gap-1.5">
                      <span className="w-2 h-2 rounded-full bg-amber-400 inline-block" /> Leaning:
                    </span>
                    <strong className="text-amber-400 text-sm font-bold">{stats.class_posture_stats?.leaning ?? 0}</strong>
                  </div>

                  <div className="bg-dark-bg/80 border border-orange-500/30 p-2.5 rounded-xl flex items-center justify-between">
                    <span className="text-slate-300 flex items-center gap-1.5">
                      <span className="w-2 h-2 rounded-full bg-orange-500 inline-block" /> Head Down:
                    </span>
                    <strong className="text-orange-400 text-sm font-bold">{stats.class_posture_stats?.head_down ?? 0}</strong>
                  </div>

                  <div className="bg-dark-bg/80 border border-rose-500/30 p-2.5 rounded-xl flex items-center justify-between">
                    <span className="text-slate-300 flex items-center gap-1.5">
                      <span className="w-2 h-2 rounded-full bg-rose-500 inline-block" /> Poor Posture:
                    </span>
                    <strong className="text-rose-400 text-sm font-bold">{stats.class_posture_stats?.poor_posture ?? 0}</strong>
                  </div>
                </div>
              </div>
            </>
          )}

          {/* Live Roster Panel with Actions Column */}
          <div className="bg-dark-card border border-dark-border rounded-2xl p-4 flex-1 flex flex-col shadow-xl min-h-[280px]">
            <div className="flex items-center justify-between mb-3 pb-2 border-b border-dark-border/60">
              <h3 className="font-display font-bold text-sm text-white flex items-center gap-2">
                <Users className="w-4 h-4 text-brand-accent" />
                Student Roster & Actions
              </h3>
              <span className="text-[11px] font-mono text-dark-muted">
                {roster.filter(r => r.status === 'present').length} Present
              </span>
            </div>

            <div className="flex-1 overflow-y-auto space-y-2 pr-1 max-h-[230px]">
              {roster.length === 0 ? (
                <p className="text-xs text-slate-500 text-center py-6">No enrolled students found.</p>
              ) : (
                roster.map((st) => (
                  <div
                    key={st.id}
                    className="flex items-center justify-between p-2.5 rounded-xl bg-dark-bg/60 border border-dark-border/40 text-xs gap-2"
                  >
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-2">
                        <p className="font-semibold text-slate-200 truncate">{st.name}</p>
                        {st.status === 'present' && (
                          <span className={`text-[9px] font-mono font-medium px-1.5 py-0.5 rounded border ${
                            st.posture === 'LEANING' ? 'bg-amber-500/20 text-amber-400 border-amber-500/30' :
                            st.posture === 'HEAD_DOWN' ? 'bg-orange-500/20 text-orange-400 border-orange-500/30' :
                            st.posture === 'POOR_POSTURE' ? 'bg-rose-500/20 text-rose-400 border-rose-500/30' :
                            'bg-emerald-500/20 text-emerald-400 border-emerald-500/30'
                          }`}>
                            {st.posture === 'LEANING' ? '🟡 LEANING' :
                             st.posture === 'HEAD_DOWN' ? '🟠 HEAD DOWN' :
                             st.posture === 'POOR_POSTURE' ? '🔴 POOR' :
                             '🟢 UPRIGHT'}
                          </span>
                        )}
                      </div>
                      <p className="font-mono text-[10px] text-slate-400">{st.usn}</p>
                    </div>

                    <div className="flex items-center gap-2 shrink-0">
                      {st.status === 'present' ? (
                        <span className="flex items-center gap-1 text-[10px] font-mono font-medium px-2 py-0.5 rounded-full bg-emerald-500/20 text-emerald-400 border border-emerald-500/30">
                          <CheckCircle2 className="w-3 h-3" /> PRESENT
                        </span>
                      ) : (
                        <span className="flex items-center gap-1 text-[10px] font-mono font-medium px-2 py-0.5 rounded-full bg-slate-800 text-slate-400 border border-slate-700">
                          <XCircle className="w-3 h-3" /> ABSENT
                        </span>
                      )}

                      <button
                        onClick={() => openAttendanceOverrideModal(st)}
                        className="px-2 py-1 bg-brand-teal/20 text-brand-accent hover:bg-brand-teal/40 rounded-lg text-[10px] font-mono flex items-center gap-1 border border-brand-teal/30 transition-all cursor-pointer"
                        title="Manually Override Attendance"
                      >
                        <Edit3 className="w-3 h-3" /> Edit
                      </button>
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>

          {/* Live Behaviour Alert Log Feed with Confirm/Dismiss Actions */}
          <div className="bg-dark-card border border-dark-border rounded-2xl p-4 flex-1 flex flex-col shadow-xl min-h-[260px]">
            <div className="flex items-center justify-between mb-3 pb-2 border-b border-dark-border/60">
              <h3 className="font-display font-bold text-sm text-white flex items-center gap-2">
                <ShieldAlert className="w-4 h-4 text-pink-400" />
                Behaviour Event Log
              </h3>
              <span className="text-[11px] font-mono text-dark-muted">Actions</span>
            </div>

            <div className="flex-1 overflow-y-auto space-y-2.5 pr-1 max-h-[210px]">
              {(() => {
                const displayedLogs = eventLogs.filter(evt => {
                  const isExam = evt.event_type?.startsWith('exam_') || evt.event_type?.includes('head_turn') || evt.event_type?.includes('turning_back') || evt.event_type?.includes('peeping');
                  return sessionMode === 'exam' ? (isExam || evt.event_type?.includes('phone')) : !isExam;
                });

                if (displayedLogs.length === 0) {
                  return (
                    <div className="text-center py-8 text-xs text-slate-500">
                      <Activity className="w-5 h-5 mx-auto mb-1.5 opacity-40 text-brand-teal" />
                      {sessionMode === 'exam' ? 'No exam malpractice alerts flagged.' : 'No behavior alerts flagged yet.'}
                    </div>
                  );
                }

                return displayedLogs.map((evt, idx) => {
                  const isDismissed = evt.status === 'dismissed';
                  const isExamEvt = evt.event_type?.startsWith('exam_') || evt.event_type?.includes('head_turn') || evt.event_type?.includes('turning_back') || evt.event_type?.includes('peeping');
                  const isCrit = evt.severity === 'critical' || evt.event_type?.includes('turning_back') || evt.event_type?.includes('peeping');

                    return (
                      <div
                        key={evt.id || idx}
                        className={`p-3 rounded-xl border text-xs space-y-2 shadow-md transition-all ${
                          isDismissed
                            ? 'bg-slate-900/60 border-slate-800 text-slate-500 opacity-60'
                            : isExamEvt
                            ? isCrit
                              ? 'bg-rose-950/50 border-rose-500/50 text-rose-200'
                              : 'bg-amber-950/50 border-amber-500/40 text-amber-200'
                            : evt.event_type === 'drowsiness'
                            ? 'bg-rose-950/50 border-rose-500/40 text-rose-200'
                            : 'bg-pink-950/50 border-pink-500/40 text-pink-200'
                        }`}
                      >
                        <div className="flex items-start justify-between gap-2">
                          <div>
                            <div className="flex items-center gap-1.5 font-bold text-slate-100">
                              {isExamEvt ? (
                                isCrit ? <AlertTriangle className="w-4 h-4 text-rose-400 shrink-0" /> : <Compass className="w-4 h-4 text-amber-400 shrink-0" />
                              ) : evt.event_type === 'drowsiness' ? (
                                <Moon className="w-4 h-4 text-rose-400 shrink-0" />
                              ) : (
                                <Smartphone className="w-4 h-4 text-pink-400 shrink-0" />
                              )}
                              <span>
                                {isExamEvt
                                  ? (evt.details || 'Suspicious Head Movement')
                                  : evt.event_type === 'drowsiness'
                                  ? 'Drowsiness Detected'
                                  : 'Phone Detected'}
                              </span>
                            </div>
                            <p className="text-[11px] font-mono text-slate-300 mt-1">
                              {sessionMode === 'exam' ? 'Examinee' : 'Student'} <strong className="text-white">{evt.student_name}</strong> {evt.usn && evt.usn !== 'N/A' && `(${evt.usn})`}
                            </p>
                          </div>
                          <span className="font-mono text-[10px] text-slate-400 shrink-0">{evt.timestamp}</span>
                        </div>

                      {/* Confirm / Dismiss Buttons */}
                      <div className="flex items-center justify-end gap-2 pt-1 border-t border-white/10">
                        {isDismissed ? (
                          <span className="text-[10px] font-mono text-slate-500 italic">Dismissed by teacher</span>
                        ) : (
                          <>
                            <button
                              onClick={() => handleBehaviourOverride(evt.id, 'dismiss')}
                              className="px-2.5 py-1 bg-slate-800 hover:bg-slate-700 text-slate-300 rounded-lg text-[10px] font-mono flex items-center gap-1 border border-slate-700 transition-colors"
                            >
                              <X className="w-3 h-3 text-rose-400" /> Dismiss
                            </button>
                            <button
                              onClick={() => handleBehaviourOverride(evt.id, 'confirm')}
                              className="px-2.5 py-1 bg-emerald-600/30 hover:bg-emerald-600/50 text-emerald-300 rounded-lg text-[10px] font-mono flex items-center gap-1 border border-emerald-500/40 transition-colors font-semibold"
                            >
                              <Check className="w-3 h-3 text-emerald-400" /> Confirm
                            </button>
                          </>
                        )}
                      </div>
                    </div>
                  );
                });
              })()}
            </div>
          </div>
        </div>
      </div>

      {/* TEACHER MANUAL ATTENDANCE OVERRIDE MODAL */}
      {overrideModalOpen && selectedStudentForOverride && (
        <div className="fixed inset-0 z-50 bg-black/75 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-dark-card border border-dark-border rounded-2xl p-6 max-w-md w-full shadow-2xl space-y-4">
            <div className="flex items-center justify-between pb-3 border-b border-dark-border">
              <h3 className="font-display font-bold text-lg text-white flex items-center gap-2">
                <Edit3 className="w-5 h-5 text-brand-teal" />
                Edit Student Attendance
              </h3>
              <button
                onClick={() => setOverrideModalOpen(false)}
                className="p-1 text-slate-400 hover:text-white rounded-lg"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="space-y-3 text-xs">
              <div className="bg-dark-bg p-3 rounded-xl border border-dark-border space-y-1">
                <p className="text-slate-400">Student Name:</p>
                <p className="font-bold text-white text-sm">{selectedStudentForOverride.name}</p>
                <p className="font-mono text-dark-muted">USN: {selectedStudentForOverride.usn}</p>
              </div>

              <div>
                <label className="block text-slate-400 mb-1 font-mono uppercase text-[11px]">Current Status</label>
                <span className={`inline-block px-2.5 py-1 rounded-full text-xs font-mono font-bold ${
                  selectedStudentForOverride.status === 'present'
                    ? 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/30'
                    : 'bg-slate-800 text-slate-400 border border-slate-700'
                }`}>
                  {selectedStudentForOverride.status.toUpperCase()}
                </span>
              </div>

              <div>
                <label className="block text-slate-400 mb-1 font-mono uppercase text-[11px]">New Status</label>
                <select
                  value={overrideStatus}
                  onChange={(e) => setOverrideStatus(e.target.value)}
                  className="w-full bg-dark-bg border border-dark-border rounded-xl p-2.5 text-xs text-white focus:outline-none focus:border-brand-teal"
                >
                  <option value="present">Present</option>
                  <option value="absent">Absent</option>
                </select>
              </div>

              <div>
                <label className="block text-slate-400 mb-1 font-mono uppercase text-[11px]">Reason for Override</label>
                <input
                  type="text"
                  value={overrideReason}
                  onChange={(e) => setOverrideReason(e.target.value)}
                  placeholder="e.g. Face recognition missed student"
                  className="w-full bg-dark-bg border border-dark-border rounded-xl p-2.5 text-xs text-white placeholder-slate-500 focus:outline-none focus:border-brand-teal"
                />
              </div>

              <div className="p-3 bg-amber-950/40 border border-amber-500/30 text-amber-300 rounded-xl text-[11px]">
                <p className="font-bold mb-0.5">Confirmation Notice:</p>
                <p>Are you sure you want to change attendance for this student? This action will be logged in the teacher audit trail.</p>
              </div>
            </div>

            <div className="flex items-center justify-end gap-3 pt-2">
              <button
                onClick={() => setOverrideModalOpen(false)}
                className="px-4 py-2 bg-dark-bg border border-dark-border text-slate-300 hover:text-white rounded-xl text-xs transition-all"
              >
                Cancel
              </button>
              <button
                onClick={handleSaveAttendanceOverride}
                disabled={overrideLoading}
                className="px-5 py-2 bg-brand-teal hover:bg-teal-600 text-white font-medium rounded-xl text-xs shadow-lg glow-teal transition-all flex items-center gap-1.5"
              >
                {overrideLoading ? 'Saving...' : 'Save Changes'}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* SESSION END ENGAGEMENT SUMMARY MODAL */}
      {sessionSummaryModalOpen && sessionSummaryData && (
        <div className="fixed inset-0 z-50 bg-black/75 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-dark-card border border-dark-border rounded-2xl p-6 max-w-md w-full shadow-2xl space-y-4">
            <div className="flex items-center justify-between pb-3 border-b border-dark-border">
              <h3 className="font-display font-bold text-base text-white flex items-center gap-2">
                <Sparkles className="w-5 h-5 text-brand-teal" />
                Class Engagement Summary
              </h3>
              <button
                onClick={() => setSessionSummaryModalOpen(false)}
                className="p-1 text-slate-400 hover:text-white rounded-lg"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="space-y-3 font-mono text-xs text-slate-200">
              <div className="p-4 bg-dark-bg/80 border border-dark-border rounded-xl space-y-2.5">
                <div className="flex justify-between items-center text-sm pb-2 border-b border-dark-border/40">
                  <span className="text-slate-400">Attendance:</span>
                  <strong className="text-emerald-400 font-bold text-base">{sessionSummaryData.attendance_pct}%</strong>
                </div>
                <div className="flex justify-between items-center text-sm pb-2 border-b border-dark-border/40">
                  <span className="text-slate-400">Phone-Free:</span>
                  <strong className="text-pink-400 font-bold text-base">{sessionSummaryData.phone_free_pct}%</strong>
                </div>
                <div className="flex justify-between items-center text-sm pb-2 border-b border-dark-border/40">
                  <span className="text-slate-400">Posture:</span>
                  <strong className="text-brand-teal font-bold text-base">{sessionSummaryData.posture_pct ?? postureScore}%</strong>
                </div>
                <div className="flex justify-between items-center text-sm pt-1">
                  <span className="text-white font-bold">Overall Engagement:</span>
                  <strong className="text-brand-teal font-extrabold text-lg">{sessionSummaryData.overall_engagement}%</strong>
                </div>
              </div>

              {/* Teaching Analytics Spotlight & In-Depth Pedagogical Feedback Button */}
              <div className="p-3.5 bg-gradient-to-r from-indigo-950/70 via-dark-bg to-brand-teal/20 border border-indigo-500/40 rounded-xl space-y-2">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-1.5 font-sans font-bold text-slate-100 text-xs">
                    <Brain className="w-4 h-4 text-brand-teal" />
                    <span>Post-Class Pedagogical Feedback</span>
                  </div>
                  <span className="px-2 py-0.5 rounded-full text-[10px] font-mono font-bold bg-emerald-950/80 text-emerald-300 border border-emerald-500/30">
                    {teachingAnalysisData?.rating || 'Good Focus'}
                  </span>
                </div>

                <p className="text-[11px] font-sans text-slate-300 italic leading-snug">
                  "{teachingAnalysisData?.summary_verdict || 'Students maintained focused participation. Review actionable teaching tips to sustain engagement.'}"
                </p>

                <button
                  onClick={() => setTeachingModalOpen(true)}
                  className="w-full mt-1 py-2 px-3 bg-gradient-to-r from-brand-teal to-teal-600 hover:from-teal-500 hover:to-teal-600 text-white font-medium rounded-xl text-xs shadow-md transition-all flex items-center justify-center gap-1.5 cursor-pointer group"
                >
                  <Sparkles className="w-3.5 h-3.5 text-amber-300 group-hover:rotate-12 transition-transform" />
                  <span>View Full Teaching Analysis &amp; Action Plan</span>
                </button>
              </div>

              <p className="text-[11px] text-slate-400 text-center font-sans">
                Class session finalized and saved to classroom database.
              </p>

              {/* Email Attendance & Behaviour Reports */}
              <div className="p-3 bg-dark-bg/80 border border-dark-border rounded-xl space-y-2">
                <p className="text-[11px] text-slate-300 font-sans flex items-center gap-1.5">
                  <Mail className="w-3.5 h-3.5 text-brand-teal shrink-0" />
                  Email attendance &amp; behaviour reports to every student and their parent/guardian on file.
                </p>
                <button
                  onClick={handleSendReports}
                  disabled={sendingReports || !finishedSessionId}
                  className="w-full py-2 bg-brand-accent/90 hover:bg-brand-accent text-white font-medium rounded-xl text-xs shadow-md transition-all flex items-center justify-center gap-1.5 disabled:opacity-50 cursor-pointer"
                >
                  {sendingReports ? (
                    <span className="w-3.5 h-3.5 border-2 border-white/20 border-t-white rounded-full animate-spin" />
                  ) : (
                    <Send className="w-3.5 h-3.5" />
                  )}
                  {sendingReports ? 'Sending Reports...' : 'Send Reports to Students & Parents'}
                </button>

                {reportSendResult && (
                  reportSendResult.error ? (
                    <p className="text-[11px] text-rose-400 font-mono">{reportSendResult.error}</p>
                  ) : (
                    <div className="text-[11px] font-mono space-y-1 pt-1 border-t border-dark-border/40">
                      {reportSendResult.dry_run && (
                        <p className="text-amber-400">
                          DRY-RUN mode (SMTP not configured) — reports saved as .html files under backend/sent_emails/ instead of being delivered for real.
                        </p>
                      )}
                      <p className="text-slate-300">
                        <span className="text-emerald-400 font-bold">{reportSendResult.emails_sent}</span> email(s) sent
                        {reportSendResult.emails_failed > 0 && (
                          <span className="text-rose-400"> · {reportSendResult.emails_failed} failed</span>
                        )}
                        {reportSendResult.students_skipped_no_email > 0 && (
                          <span className="text-slate-500"> · {reportSendResult.students_skipped_no_email} student(s) skipped (no email on file)</span>
                        )}
                      </p>
                    </div>
                  )
                )}
              </div>
            </div>

            <div className="flex justify-end pt-2">
              <button
                onClick={() => setSessionSummaryModalOpen(false)}
                className="w-full py-2.5 bg-brand-teal hover:bg-teal-600 text-white font-medium rounded-xl text-xs shadow-lg glow-teal transition-all"
              >
                Close Summary
              </button>
            </div>
          </div>
        </div>
      )}

      {/* FULL TEACHING PEDAGOGICAL ANALYSIS MODAL */}
      <TeachingAnalyticsModal
        analysis={teachingAnalysisData || sessionSummaryData?.teaching_analysis}
        isOpen={teachingModalOpen}
        onClose={() => setTeachingModalOpen(false)}
      />
    </div>
  );
}

