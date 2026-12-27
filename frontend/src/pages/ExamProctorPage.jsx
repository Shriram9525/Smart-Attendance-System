import React, { useEffect, useRef, useState } from 'react';
import {
  ShieldAlert,
  ShieldCheck,
  AlertTriangle,
  Play,
  Square,
  FileDown,
  Volume2,
  VolumeX,
  Users,
  Compass,
  Eye,
  Smartphone,
  RotateCcw,
  FlipHorizontal,
  Clock,
  Sparkles,
  CheckCircle,
  XCircle,
  AlertCircle,
  Sliders
} from 'lucide-react';
import TargetingReticle from '../components/TargetingReticle';
import { apiRequest } from '../api/client';

export default function ExamProctorPage({
  selectedCameraId,
  setLatencyMs,
  setWsConnected
}) {
  const videoRef = useRef(null);
  const canvasRef = useRef(null);
  const wsRef = useRef(null);
  const containerRef = useRef(null);
  const audioCtxRef = useRef(null);

  // Exam Configuration State
  const [examCode, setExamCode] = useState('CS401-FINAL');
  const [subject, setSubject] = useState('Operating Systems');
  const [section, setSection] = useState('Exam Hall A');
  const [roomNumber, setRoomNumber] = useState('Hall-1');
  const [strictness, setStrictness] = useState('standard'); // 'lenient' | 'standard' | 'strict'

  // Exam Session State
  const [examActive, setExamActive] = useState(false);
  const examActiveRef = useRef(false);
  const [examSessionId, setExamSessionId] = useState(null);
  const [sessionElapsedSec, setSessionElapsedSec] = useState(0);

  useEffect(() => {
    examActiveRef.current = examActive;
  }, [examActive]);

  // Live Telemetry
  const [faces, setFaces] = useState([]);
  const [phones, setPhones] = useState([]);
  const [incidents, setIncidents] = useState([]);
  const [integrityScore, setIntegrityScore] = useState(100.0);
  const [presentCount, setPresentCount] = useState(0);
  const [totalEnrolled, setTotalEnrolled] = useState(0);
  const [isMirrored, setIsMirrored] = useState(false);
  const [audioAlertsEnabled, setAudioAlertsEnabled] = useState(true);

  // Dimensions
  const [frameDimensions, setFrameDimensions] = useState({ width: 480, height: 360 });
  const [containerDimensions, setContainerDimensions] = useState({ width: 640, height: 480 });

  // Modals & Summary
  const [startModalOpen, setStartModalOpen] = useState(false);
  const [summaryModalOpen, setSummaryModalOpen] = useState(false);
  const [finalSummary, setFinalSummary] = useState(null);
  const [loading, setLoading] = useState(false);

  // Sound generator using Web Audio API
  const playAlertChime = (severity = 'warning') => {
    if (!audioAlertsEnabled) return;
    try {
      if (!audioCtxRef.current) {
        audioCtxRef.current = new (window.AudioContext || window.webkitAudioContext)();
      }
      const ctx = audioCtxRef.current;
      if (ctx.state === 'suspended') {
        ctx.resume();
      }
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.connect(gain);
      gain.connect(ctx.destination);

      if (severity === 'critical') {
        osc.frequency.setValueAtTime(880, ctx.currentTime); // High pitch A5
        osc.frequency.exponentialRampToValueAtTime(440, ctx.currentTime + 0.35);
        gain.gain.setValueAtTime(0.3, ctx.currentTime);
        gain.gain.exponentialRampToValueAtTime(0.01, ctx.currentTime + 0.35);
        osc.start();
        osc.stop(ctx.currentTime + 0.35);
      } else {
        osc.frequency.setValueAtTime(587.33, ctx.currentTime); // D5
        gain.gain.setValueAtTime(0.2, ctx.currentTime);
        gain.gain.exponentialRampToValueAtTime(0.01, ctx.currentTime + 0.25);
        osc.start();
        osc.stop(ctx.currentTime + 0.25);
      }
    } catch (e) {
      // Audio playback might be restricted before user gesture
    }
  };

  // ---------------------------------------------------------------------------
  // Check Active Exam on Mount
  // ---------------------------------------------------------------------------
  const checkActiveExam = async () => {
    try {
      const res = await apiRequest('/exam/sessions/active');
      if (res.active && res.session) {
        setExamActive(true);
        setExamSessionId(res.session.id);
        setExamCode(res.session.exam_code || 'CS401-FINAL');
        setSubject(res.session.subject || 'Operating Systems');
        setSection(res.session.section || 'Exam Hall A');
        setRoomNumber(res.session.room_number || 'Hall-1');
        setStrictness(res.session.exam_strictness || 'standard');
        setIntegrityScore(res.session.integrity_score ?? 100.0);
        setPresentCount(res.session.present_count || 0);
        setTotalEnrolled(res.session.total_enrolled || 0);
        loadIncidents(res.session.id);
      }
    } catch (e) {
      console.error('Failed to check active exam session:', e);
    }
  };

  const loadIncidents = async (sessionId) => {
    if (!sessionId) return;
    try {
      const data = await apiRequest(`/exam/sessions/${sessionId}/incidents`);
      setIncidents(data);
    } catch (e) {
      console.error('Failed to load incidents:', e);
    }
  };

  useEffect(() => {
    checkActiveExam();
  }, []);

  // ---------------------------------------------------------------------------
  // Session Timer
  // ---------------------------------------------------------------------------
  useEffect(() => {
    let timer = null;
    if (examActive) {
      timer = setInterval(() => {
        setSessionElapsedSec((prev) => prev + 1);
      }, 1000);
    } else {
      setSessionElapsedSec(0);
    }
    return () => {
      if (timer) clearInterval(timer);
    };
  }, [examActive]);

  // ---------------------------------------------------------------------------
  // Container Size Measurement
  // ---------------------------------------------------------------------------
  useEffect(() => {
    const updateSize = () => {
      if (containerRef.current) {
        setContainerDimensions({
          width: containerRef.current.clientWidth,
          height: containerRef.current.clientHeight,
        });
      }
    };
    updateSize();
    window.addEventListener('resize', updateSize);
    return () => window.removeEventListener('resize', updateSize);
  }, []);

  // ---------------------------------------------------------------------------
  // Camera MediaStream
  // ---------------------------------------------------------------------------
  useEffect(() => {
    let stream = null;

    async function startCamera() {
      try {
        const constraints = {
          video: selectedCameraId
            ? { deviceId: { exact: selectedCameraId }, width: { ideal: 640 }, height: { ideal: 480 } }
            : { width: { ideal: 640 }, height: { ideal: 480 } },
        };
        stream = await navigator.mediaDevices.getUserMedia(constraints);
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
        }
      } catch (err) {
        console.error('Failed to access camera in Exam Proctoring:', err);
      }
    }

    startCamera();

    return () => {
      if (stream) {
        stream.getTracks().forEach((track) => track.stop());
      }
    };
  }, [selectedCameraId]);

  // ---------------------------------------------------------------------------
  // WebSocket Frame Streaming (Exam Mode)
  // ---------------------------------------------------------------------------
  useEffect(() => {
    const wsProtocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${wsProtocol}//${window.location.host}/ws/stream`;

    const ws = new WebSocket(wsUrl);
    wsRef.current = ws;

    const captureAndSend = () => {
      if (
        ws &&
        ws.readyState === WebSocket.OPEN &&
        videoRef.current &&
        canvasRef.current &&
        videoRef.current.readyState === 4
      ) {
        const canvas = canvasRef.current;
        const video = videoRef.current;
        const ctx = canvas.getContext('2d');

        const targetWidth = 480;
        const scale = targetWidth / video.videoWidth;
        const targetHeight = Math.round(video.videoHeight * scale);

        canvas.width = targetWidth;
        canvas.height = targetHeight;
        ctx.drawImage(video, 0, 0, targetWidth, targetHeight);

        const jpegData = canvas.toDataURL('image/jpeg', 0.70);
        ws.send(
          JSON.stringify({
            frame: jpegData,
            t_sent: performance.now(),
            mode: examActiveRef.current ? 'exam' : 'preview' // Only run exam monitoring when exam is active
          })
        );
      }
    };

    ws.onopen = () => {
      console.log('[+] WebSocket connected for Exam Proctoring');
      if (setWsConnected) setWsConnected(true);
    };

    ws.onclose = () => {
      if (setWsConnected) setWsConnected(false);
    };

    ws.onerror = (err) => {
      console.error('[X] WebSocket error in Exam Proctoring:', err);
      if (setWsConnected) setWsConnected(false);
    };

    ws.onmessage = (event) => {
      const tNow = performance.now();
      try {
        const data = JSON.parse(event.data);
        if (data.t_sent && setLatencyMs) {
          setLatencyMs(Math.round(tNow - data.t_sent));
        }

        if (data.frame_w && data.frame_h) {
          setFrameDimensions({ width: data.frame_w, height: data.frame_h });
        }

        if (data.faces) {
          setFaces(data.faces);
        }

        if (data.phones) {
          setPhones(data.phones);
        }

        if (data.stats) {
          setPresentCount(data.stats.present_count || 0);
          setTotalEnrolled(data.stats.total_enrolled || 0);
          if (data.stats.integrity_score !== undefined) {
            setIntegrityScore(data.stats.integrity_score);
          }
        }

        // Handle newly triggered exam incidents
        if (data.events && data.events.length > 0) {
          const newEvents = data.events;
          setIncidents((prev) => [...newEvents, ...prev]);

          // Play audio alert
          const hasCritical = newEvents.some((e) => e.severity === 'critical');
          playAlertChime(hasCritical ? 'critical' : 'warning');
        }

        // Request next frame
        requestAnimationFrame(captureAndSend);
      } catch (e) {
        console.error('Failed to parse WS payload:', e);
        requestAnimationFrame(captureAndSend);
      }
    };

    const initialTimer = setTimeout(() => {
      captureAndSend();
    }, 500);

    return () => {
      clearTimeout(initialTimer);
      if (ws.readyState === WebSocket.OPEN) {
        ws.close();
      }
    };
  }, []);

  // ---------------------------------------------------------------------------
  // Action Handlers
  // ---------------------------------------------------------------------------
  const handleStartExam = async (e) => {
    e.preventDefault();
    setLoading(true);
    try {
      const res = await apiRequest('/exam/sessions/start', {
        method: 'POST',
        body: JSON.stringify({
          exam_code: examCode,
          subject: subject,
          section: section,
          room_number: roomNumber,
          strictness: strictness
        })
      });

      setExamActive(true);
      setExamSessionId(res.session.id);
      setStartModalOpen(false);
      setIncidents([]);
      setIntegrityScore(100.0);
      alert(`Exam Proctoring Session Started: [${examCode}] ${subject}`);
    } catch (err) {
      alert(`Error starting exam: ${err.message}`);
    } finally {
      setLoading(false);
    }
  };

  const handleEndExam = async () => {
    if (!window.confirm('Are you sure you want to conclude this exam proctoring session?')) return;
    setLoading(true);
    try {
      const res = await apiRequest('/exam/sessions/end', { method: 'POST' });
      setExamActive(false);
      setFinalSummary(res.summary);
      setSummaryModalOpen(true);
    } catch (err) {
      alert(`Error concluding exam: ${err.message}`);
    } finally {
      setLoading(false);
    }
  };

  const handleUpdateStrictness = async (newStrict) => {
    setStrictness(newStrict);
    try {
      await apiRequest('/exam/strictness', {
        method: 'POST',
        body: JSON.stringify({ strictness: newStrict })
      });
    } catch (err) {
      console.error('Failed to update strictness:', err);
    }
  };

  const handleIncidentAction = async (incidentId, action) => {
    try {
      await apiRequest(`/exam/incidents/${incidentId}/action`, {
        method: 'PUT',
        body: JSON.stringify({ action })
      });
      setIncidents((prev) =>
        prev.map((inc) => (inc.id === incidentId ? { ...inc, status: action } : inc))
      );
      // Recalculate score
      if (examSessionId) {
        const activeRes = await apiRequest('/exam/sessions/active');
        if (activeRes.session) {
          setIntegrityScore(activeRes.session.integrity_score);
        }
      }
    } catch (err) {
      alert(`Error updating incident: ${err.message}`);
    }
  };

  const downloadPdfReport = () => {
    const id = examSessionId || finalSummary?.session_id;
    if (!id) {
      alert('No exam session selected for report download.');
      return;
    }
    window.open(`/api/exam/sessions/${id}/report/pdf`, '_blank');
  };

  const downloadCsvReport = () => {
    const id = examSessionId || finalSummary?.session_id;
    if (!id) {
      alert('No exam session selected for CSV export.');
      return;
    }
    window.open(`/api/exam/sessions/${id}/report/csv`, '_blank');
  };

  const formatSecs = (secs) => {
    const m = Math.floor(secs / 60);
    const s = secs % 60;
    return `${m.toString().padStart(2, '0')}:${s.toString().padStart(2, '0')}`;
  };

  const getIntegrityColor = (score) => {
    if (score >= 85) return 'text-emerald-400 border-emerald-500/40 bg-emerald-500/10';
    if (score >= 70) return 'text-amber-400 border-amber-500/40 bg-amber-500/10';
    return 'text-rose-400 border-rose-500/40 bg-rose-500/10';
  };

  return (
    <div className="max-w-7xl mx-auto p-4 space-y-4">
      {/* Hidden offscreen canvas for fast frame downscaling */}
      <canvas ref={canvasRef} className="hidden" />

      {/* Top Header Bar */}
      <div className="bg-dark-card/90 border border-dark-border rounded-2xl p-4 backdrop-blur-md flex flex-col md:flex-row items-start md:items-center justify-between gap-4 shadow-xl">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-indigo-600/20 border border-indigo-500/30 flex items-center justify-center text-indigo-400">
            <ShieldAlert className="w-5 h-5" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-lg font-bold text-white tracking-tight">
                AI EXAM PROCTORING COCKPIT
              </h1>
              <span className={`text-[10px] font-mono px-2 py-0.5 rounded-full border uppercase ${
                examActive ? 'bg-rose-500/20 text-rose-400 border-rose-500/40 animate-pulse' : 'bg-slate-700/50 text-slate-300 border-slate-600'
              }`}>
                {examActive ? 'LIVE PROCTORING' : 'READY TO START'}
              </span>
            </div>
            <p className="text-xs text-dark-muted font-mono flex items-center gap-2">
              <span>{subject}</span>
              <span>•</span>
              <span className="text-indigo-400 font-bold">{examCode}</span>
              <span>•</span>
              <span>{section} ({roomNumber})</span>
            </p>
          </div>
        </div>

        {/* Action Controls */}
        <div className="flex flex-wrap items-center gap-2.5 w-full md:w-auto">
          {/* Strictness Selector */}
          <div className="flex items-center gap-1 bg-dark-bg p-1 rounded-xl border border-dark-border">
            <span className="text-[10px] font-mono text-dark-muted px-1.5 flex items-center gap-1">
              <Sliders className="w-3 h-3 text-indigo-400" /> Mode:
            </span>
            {['lenient', 'standard', 'strict'].map((lvl) => (
              <button
                key={lvl}
                onClick={() => handleUpdateStrictness(lvl)}
                className={`px-2.5 py-1 text-xs rounded-lg font-mono font-bold capitalize transition-all cursor-pointer ${
                  strictness === lvl
                    ? 'bg-indigo-600 text-white shadow-md'
                    : 'text-dark-muted hover:text-white hover:bg-dark-card'
                }`}
                title={
                  lvl === 'lenient'
                    ? 'Lenient: Yaw ±30°, Pitch ±26°, 2.0s trigger'
                    : lvl === 'standard'
                    ? 'Standard: Yaw ±22°, Pitch ±20°, 1.2s trigger'
                    : 'Strict: Yaw ±17°, Pitch ±15°, 0.8s trigger'
                }
              >
                {lvl}
              </button>
            ))}
          </div>

          {/* Sound Toggle */}
          <button
            onClick={() => setAudioAlertsEnabled(!audioAlertsEnabled)}
            className={`p-2 rounded-xl border transition-all cursor-pointer ${
              audioAlertsEnabled
                ? 'bg-indigo-600/20 border-indigo-500/40 text-indigo-400'
                : 'bg-dark-bg border-dark-border text-dark-muted'
            }`}
            title={audioAlertsEnabled ? 'Malpractice Sound Alerts Active' : 'Sound Alerts Muted'}
          >
            {audioAlertsEnabled ? <Volume2 className="w-4 h-4" /> : <VolumeX className="w-4 h-4" />}
          </button>

          {/* Start / End Exam Button */}
          {!examActive ? (
            <button
              onClick={() => setStartModalOpen(true)}
              className="flex items-center gap-2 px-4 py-2 bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-bold rounded-xl shadow-lg transition-all cursor-pointer"
            >
              <Play className="w-4 h-4 fill-current" />
              Start Exam Session
            </button>
          ) : (
            <button
              onClick={handleEndExam}
              disabled={loading}
              className="flex items-center gap-2 px-4 py-2 bg-rose-600 hover:bg-rose-500 text-white text-xs font-bold rounded-xl shadow-lg transition-all cursor-pointer"
            >
              <Square className="w-4 h-4 fill-current" />
              End Exam ({formatSecs(sessionElapsedSec)})
            </button>
          )}

          {/* Export Report */}
          {examSessionId && (
            <button
              onClick={downloadPdfReport}
              className="flex items-center gap-1.5 px-3 py-2 bg-dark-bg hover:bg-dark-card border border-dark-border text-xs font-medium text-slate-200 rounded-xl transition-all cursor-pointer"
              title="Download Formal PDF Proctoring Report"
            >
              <FileDown className="w-4 h-4 text-indigo-400" />
              PDF Audit
            </button>
          )}
        </div>
      </div>

      {/* Telemetry Stat Cards */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        {/* Integrity Score */}
        <div className={`p-4 rounded-2xl border backdrop-blur-md transition-all ${getIntegrityColor(integrityScore)}`}>
          <div className="flex items-center justify-between text-xs font-mono mb-1">
            <span className="font-bold flex items-center gap-1.5">
              <ShieldCheck className="w-4 h-4" /> EXAM INTEGRITY
            </span>
            <span className="text-[10px] uppercase font-bold px-2 py-0.5 rounded-full bg-black/30">
              {integrityScore >= 85 ? 'HIGH INTEGRITY' : integrityScore >= 70 ? 'MODERATE RISK' : 'BREACH'}
            </span>
          </div>
          <div className="text-3xl font-black font-display tracking-tight">
            {integrityScore.toFixed(1)}%
          </div>
          <p className="text-[11px] opacity-80 mt-1">
            Based on confirmed anomalies
          </p>
        </div>

        {/* Examinees Present */}
        <div className="bg-dark-card/90 border border-dark-border p-4 rounded-2xl">
          <div className="flex items-center justify-between text-xs text-dark-muted font-mono mb-1">
            <span className="flex items-center gap-1.5">
              <Users className="w-4 h-4 text-indigo-400" /> EXAMINEES
            </span>
            <span className={`text-[10px] font-bold ${faces.length > 0 ? 'text-emerald-400' : 'text-slate-400'}`}>
              {faces.length > 0 ? `${faces.length} in view` : 'None in view'}
            </span>
          </div>
          <div className="text-3xl font-black font-display text-white">
            {faces.length} <span className="text-sm font-normal text-dark-muted">detected</span>
          </div>
          <p className="text-[11px] text-dark-muted mt-1">
            Active in camera view
          </p>
        </div>

        {/* Suspicious Head Turns */}
        <div className="bg-dark-card/90 border border-dark-border p-4 rounded-2xl">
          <div className="flex items-center justify-between text-xs text-dark-muted font-mono mb-1">
            <span className="flex items-center gap-1.5">
              <Compass className="w-4 h-4 text-amber-400" /> HEAD TURNS
            </span>
            <span className="text-[10px] text-amber-400 font-bold uppercase">Side glance</span>
          </div>
          <div className="text-3xl font-black font-display text-amber-400">
            {incidents.filter((i) => i.event_type?.includes('head_turn')).length}
          </div>
          <p className="text-[11px] text-dark-muted mt-1">
            Yaw angle past threshold
          </p>
        </div>

        {/* Critical Malpractice Violations */}
        <div className="bg-dark-card/90 border border-dark-border p-4 rounded-2xl">
          <div className="flex items-center justify-between text-xs text-dark-muted font-mono mb-1">
            <span className="flex items-center gap-1.5">
              <AlertTriangle className="w-4 h-4 text-rose-400" /> CRITICAL VIOLATIONS
            </span>
            <span className="text-[10px] text-rose-400 font-bold uppercase">Cheating</span>
          </div>
          <div className="text-3xl font-black font-display text-rose-400">
            {incidents.filter((i) => i.severity === 'critical' || i.event_type?.includes('turning_back') || i.event_type?.includes('peeping') || i.event_type?.includes('phone')).length}
          </div>
          <p className="text-[11px] text-dark-muted mt-1">
            Turning back, peeping, phone
          </p>
        </div>
      </div>

      {/* Main Grid: Live Camera Stream & Malpractice Incident Feed */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        {/* Left: Video Proctoring Canvas (7 cols) */}
        <div className="lg:col-span-7 space-y-3">
          <div
            ref={containerRef}
            className="relative bg-black rounded-2xl overflow-hidden border border-dark-border shadow-2xl aspect-[4/3] flex items-center justify-center group"
          >
            {/* Live Video Element */}
            <video
              ref={videoRef}
              autoPlay
              playsInline
              muted
              className={`w-full h-full object-cover ${isMirrored ? 'scale-x-[-1]' : ''}`}
            />

            {/* Targeting Reticles for Faces */}
            {faces.map((face, idx) => (
              <TargetingReticle
                key={face.usn || idx}
                face={face}
                frameWidth={frameDimensions.width}
                frameHeight={frameDimensions.height}
                containerWidth={containerDimensions.width}
                containerHeight={containerDimensions.height}
                isMirrored={isMirrored}
                isExamMode={true}
              />
            ))}

            {/* Targeting Reticles for Phones */}
            {phones.map((phone, idx) => (
              <TargetingReticle
                key={`phone-${idx}`}
                face={{
                  box: phone.box,
                  name: 'PHONE',
                  recognized: true,
                  status: 'phone_usage',
                  color: '#EF4444',
                  exam_status: 'PHONE_DETECTED'
                }}
                frameWidth={frameDimensions.width}
                frameHeight={frameDimensions.height}
                containerWidth={containerDimensions.width}
                containerHeight={containerDimensions.height}
                isMirrored={isMirrored}
                isExamMode={true}
              />
            ))}

            {/* Top-Right HUD Controls */}
            <div className="absolute top-3 right-3 flex items-center gap-2 z-20">
              <button
                onClick={() => setIsMirrored(!isMirrored)}
                className="p-1.5 rounded-lg bg-black/60 text-white hover:bg-black/90 backdrop-blur-md border border-white/10 transition-all cursor-pointer"
                title="Toggle Mirror View"
              >
                <FlipHorizontal className="w-4 h-4" />
              </button>
            </div>

            {/* Bottom HUD Bar */}
            <div className="absolute bottom-3 left-3 right-3 flex items-center justify-between pointer-events-none z-20">
              <div className="flex items-center gap-2 px-3 py-1.5 rounded-xl bg-black/70 backdrop-blur-md border border-white/10 text-xs font-mono text-slate-300">
                <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
                <span>AI PROCTORING ACTIVE</span>
                <span className="text-dark-muted">•</span>
                <span>{faces.length} DETECTED</span>
              </div>

              {examActive && (
                <div className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-black/70 backdrop-blur-md border border-rose-500/30 text-xs font-mono text-rose-400 font-bold">
                  <Clock className="w-3.5 h-3.5" />
                  <span>{formatSecs(sessionElapsedSec)}</span>
                </div>
              )}
            </div>
          </div>

          {/* Quick Angle Sensitivity Legend */}
          <div className="bg-dark-card/90 border border-dark-border p-3 rounded-xl flex flex-wrap items-center justify-between text-xs font-mono text-dark-muted gap-2">
            <span className="flex items-center gap-1.5 text-white font-medium">
              <Compass className="w-3.5 h-3.5 text-indigo-400" /> Detection Angle Thresholds:
            </span>
            <div className="flex items-center gap-3">
              <span className="flex items-center gap-1">
                <span className="w-2 h-2 rounded-full bg-emerald-500" />
                Writing: Pitch &le; -8° (Desk)
              </span>
              <span className="flex items-center gap-1">
                <span className="w-2 h-2 rounded-full bg-amber-500" />
                Head Turn: Yaw &ge; 20°
              </span>
              <span className="flex items-center gap-1">
                <span className="w-2 h-2 rounded-full bg-rose-500" />
                Turning Back: Yaw &ge; 38°
              </span>
              <span className="flex items-center gap-1">
                <span className="w-2 h-2 rounded-full bg-rose-600" />
                Peeping: Pitch &le; -12° &amp; Yaw &ge; 16°
              </span>
            </div>
          </div>
        </div>

        {/* Right: Live Proctoring Malpractice Incident Stream (5 cols) */}
        <div className="lg:col-span-5 flex flex-col h-[560px] bg-dark-card/90 border border-dark-border rounded-2xl overflow-hidden shadow-2xl backdrop-blur-md">
          {/* Header */}
          <div className="p-3.5 border-b border-dark-border flex items-center justify-between bg-dark-surface/50">
            <div className="flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 text-rose-400" />
              <h2 className="text-sm font-bold text-white tracking-tight">
                MALPRACTICE INCIDENT FEED
              </h2>
            </div>
            <span className="text-[11px] font-mono font-bold px-2 py-0.5 rounded-full bg-rose-500/20 text-rose-400 border border-rose-500/30">
              {incidents.length} EVENTS
            </span>
          </div>

          {/* Scrollable Incident Stream */}
          <div className="flex-1 overflow-y-auto p-3 space-y-2.5">
            {incidents.length === 0 ? (
              <div className="h-full flex flex-col items-center justify-center text-center p-6 text-dark-muted space-y-2">
                <ShieldCheck className="w-12 h-12 text-emerald-500/40" />
                <p className="text-sm font-medium text-slate-300">
                  Clean Proctoring Feed
                </p>
                <p className="text-xs">
                  No suspicious head turns or malpractice detected yet.
                </p>
              </div>
            ) : (
              incidents.map((inc, idx) => {
                const isCrit = inc.severity === 'critical';
                const isHeadTurn = inc.event_type?.includes('head_turn');
                const isTurningBack = inc.event_type?.includes('turning_back');
                const isPeeping = inc.event_type?.includes('peeping');
                const isPhone = inc.event_type?.includes('phone');

                return (
                  <div
                    key={inc.id || idx}
                    className={`p-3 rounded-xl border transition-all ${
                      inc.status === 'dismissed'
                        ? 'bg-slate-900/40 border-slate-800 opacity-50'
                        : isCrit
                        ? 'bg-rose-950/20 border-rose-500/40'
                        : 'bg-amber-950/20 border-amber-500/40'
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span className={`w-6 h-6 rounded-lg flex items-center justify-center shrink-0 ${
                          isCrit ? 'bg-rose-500/20 text-rose-400' : 'bg-amber-500/20 text-amber-400'
                        }`}>
                          {isTurningBack ? (
                            <RotateCcw className="w-3.5 h-3.5" />
                          ) : isPeeping ? (
                            <Eye className="w-3.5 h-3.5" />
                          ) : isPhone ? (
                            <Smartphone className="w-3.5 h-3.5" />
                          ) : (
                            <Compass className="w-3.5 h-3.5" />
                          )}
                        </span>
                        <div>
                          <div className="text-xs font-bold text-white flex items-center gap-1.5">
                            <span>{inc.student_name || 'Examinee'}</span>
                            {inc.usn && (
                              <span className="text-[10px] font-mono text-dark-muted">
                                ({inc.usn})
                              </span>
                            )}
                          </div>
                          <p className="text-[11px] font-mono font-medium text-slate-300">
                            {inc.details || inc.event_type}
                          </p>
                        </div>
                      </div>

                      <span className="text-[10px] font-mono text-dark-muted shrink-0">
                        {inc.timestamp || 'Just now'}
                      </span>
                    </div>

                    {/* Action Bar for Proctor */}
                    <div className="mt-2.5 pt-2 border-t border-white/5 flex items-center justify-between text-[11px] font-mono">
                      <span className="text-[10px] uppercase font-bold text-dark-muted">
                        Status: <span className={inc.status === 'dismissed' ? 'text-slate-400' : 'text-emerald-400'}>{inc.status || 'Confirmed'}</span>
                      </span>

                      {inc.id && inc.status !== 'dismissed' && (
                        <div className="flex items-center gap-1.5">
                          <button
                            onClick={() => handleIncidentAction(inc.id, 'dismissed')}
                            className="px-2 py-0.5 rounded bg-dark-bg hover:bg-slate-700 text-slate-300 border border-dark-border text-[10px] transition-all cursor-pointer"
                          >
                            Dismiss
                          </button>
                          <button
                            onClick={() => handleIncidentAction(inc.id, 'warning_issued')}
                            className="px-2 py-0.5 rounded bg-amber-500/20 hover:bg-amber-500/30 text-amber-300 border border-amber-500/40 text-[10px] transition-all cursor-pointer"
                          >
                            Warn
                          </button>
                        </div>
                      )}
                    </div>
                  </div>
                );
              })
            )}
          </div>

          {/* Footer with CSV / PDF export */}
          <div className="p-3 border-t border-dark-border bg-dark-surface/40 flex items-center justify-between text-xs font-mono">
            <button
              onClick={downloadCsvReport}
              disabled={!examSessionId}
              className="text-indigo-400 hover:text-indigo-300 flex items-center gap-1 cursor-pointer disabled:opacity-40"
            >
              <FileDown className="w-3.5 h-3.5" /> Export Incident CSV
            </button>
            <span className="text-dark-muted">
              Auto-saved to AuditLog
            </span>
          </div>
        </div>
      </div>

      {/* Start Exam Session Modal */}
      {startModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/70 backdrop-blur-sm">
          <div className="bg-dark-card border border-dark-border w-full max-w-md rounded-2xl p-6 shadow-2xl space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-bold text-white flex items-center gap-2">
                <ShieldAlert className="w-5 h-5 text-indigo-400" />
                Configure Exam Session
              </h3>
              <button
                onClick={() => setStartModalOpen(false)}
                className="text-dark-muted hover:text-white"
              >
                ✕
              </button>
            </div>

            <form onSubmit={handleStartExam} className="space-y-3.5 text-xs font-mono">
              <div>
                <label className="block text-slate-300 mb-1 font-bold">Exam Code / Paper ID</label>
                <input
                  type="text"
                  value={examCode}
                  onChange={(e) => setExamCode(e.target.value)}
                  placeholder="e.g. CS401-MIDTERM"
                  required
                  className="w-full bg-dark-bg border border-dark-border rounded-xl px-3 py-2 text-white focus:outline-none focus:border-indigo-500"
                />
              </div>

              <div>
                <label className="block text-slate-300 mb-1 font-bold">Subject / Course</label>
                <input
                  type="text"
                  value={subject}
                  onChange={(e) => setSubject(e.target.value)}
                  placeholder="e.g. Operating Systems"
                  required
                  className="w-full bg-dark-bg border border-dark-border rounded-xl px-3 py-2 text-white focus:outline-none focus:border-indigo-500"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-slate-300 mb-1 font-bold">Section / Batch</label>
                  <input
                    type="text"
                    value={section}
                    onChange={(e) => setSection(e.target.value)}
                    placeholder="e.g. CSE-A"
                    required
                    className="w-full bg-dark-bg border border-dark-border rounded-xl px-3 py-2 text-white focus:outline-none focus:border-indigo-500"
                  />
                </div>
                <div>
                  <label className="block text-slate-300 mb-1 font-bold">Exam Room / Hall</label>
                  <input
                    type="text"
                    value={roomNumber}
                    onChange={(e) => setRoomNumber(e.target.value)}
                    placeholder="e.g. Hall-1"
                    required
                    className="w-full bg-dark-bg border border-dark-border rounded-xl px-3 py-2 text-white focus:outline-none focus:border-indigo-500"
                  />
                </div>
              </div>

              <div>
                <label className="block text-slate-300 mb-1 font-bold">Monitoring Sensitivity</label>
                <select
                  value={strictness}
                  onChange={(e) => setStrictness(e.target.value)}
                  className="w-full bg-dark-bg border border-dark-border rounded-xl px-3 py-2 text-white focus:outline-none focus:border-indigo-500 cursor-pointer"
                >
                  <option value="lenient">Lenient (Yaw ±30°, 2.0s duration trigger)</option>
                  <option value="standard">Standard (Yaw ±22°, 1.2s duration trigger)</option>
                  <option value="strict">Strict (Yaw ±17°, 0.8s duration trigger)</option>
                </select>
              </div>

              <div className="pt-2 flex items-center justify-end gap-2.5">
                <button
                  type="button"
                  onClick={() => setStartModalOpen(false)}
                  className="px-4 py-2 bg-dark-bg hover:bg-dark-border text-slate-300 rounded-xl"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={loading}
                  className="px-5 py-2 bg-indigo-600 hover:bg-indigo-500 text-white font-bold rounded-xl shadow-lg cursor-pointer"
                >
                  Start Monitoring
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Post-Exam Summary Modal */}
      {summaryModalOpen && finalSummary && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/75 backdrop-blur-md">
          <div className="bg-dark-card border border-dark-border w-full max-w-lg rounded-2xl p-6 shadow-2xl space-y-4">
            <div className="flex items-center justify-between border-b border-dark-border pb-3">
              <div className="flex items-center gap-2">
                <CheckCircle className="w-5 h-5 text-emerald-400" />
                <h3 className="text-base font-bold text-white">
                  Exam Session Concluded
                </h3>
              </div>
              <button
                onClick={() => setSummaryModalOpen(false)}
                className="text-dark-muted hover:text-white"
              >
                ✕
              </button>
            </div>

            <div className="space-y-3 font-mono text-xs">
              <div className="p-4 rounded-xl bg-dark-bg border border-dark-border flex items-center justify-between">
                <div>
                  <p className="text-slate-400">Final Integrity Score</p>
                  <p className="text-2xl font-bold font-display text-emerald-400">
                    {finalSummary.integrity_score}%
                  </p>
                </div>
                <div className="text-right">
                  <p className="text-slate-400">Examinees Verified</p>
                  <p className="text-xl font-bold text-white">
                    {finalSummary.present_count} / {finalSummary.total_enrolled}
                  </p>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div className="p-3 bg-dark-bg rounded-xl border border-dark-border">
                  <span className="text-slate-400">Suspicious Head Turns</span>
                  <p className="text-lg font-bold text-amber-400">{finalSummary.suspicious_warnings}</p>
                </div>
                <div className="p-3 bg-dark-bg rounded-xl border border-dark-border">
                  <span className="text-slate-400">Critical Violations</span>
                  <p className="text-lg font-bold text-rose-400">{finalSummary.critical_violations}</p>
                </div>
              </div>
            </div>

            <div className="pt-3 border-t border-dark-border flex items-center justify-end gap-3">
              <button
                onClick={downloadPdfReport}
                className="flex items-center gap-2 px-4 py-2 bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-bold rounded-xl shadow-lg cursor-pointer"
              >
                <FileDown className="w-4 h-4" /> Download Official PDF Report
              </button>
              <button
                onClick={() => setSummaryModalOpen(false)}
                className="px-4 py-2 bg-dark-bg hover:bg-dark-border text-slate-300 text-xs rounded-xl"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
