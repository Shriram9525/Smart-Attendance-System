import React from 'react';
import { UserCheck, AlertTriangle, Moon, ShieldQuestion, Smartphone, Eye, Compass, ShieldCheck, AlertCircle, MoveDown, MoveHorizontal, AlertOctagon, EyeOff } from 'lucide-react';

export default function TargetingReticle({
  face,
  frameWidth = 480,
  frameHeight = 360,
  containerWidth = 640,
  containerHeight = 480,
  isMirrored = false,
  isExamMode = false
}) {
  if (!face || !face.box) return null;

  const [rawX, rawY, rawW, rawH] = face.box;
  const isPhoneItem = face.name === 'PHONE' || face.label === 'PHONE';
  const color = isPhoneItem ? '#EC4899' : (face.color || '#10B981');

  // Calculate scale factor from backend frame size to DOM video container size
  const fW = frameWidth || 480;
  const fH = frameHeight || 360;
  const cW = containerWidth || 640;
  const cH = containerHeight || 480;

  const scaleX = cW / fW;
  const scaleY = cH / fH;

  let x = rawX * scaleX;
  const y = rawY * scaleY;
  const w = rawW * scaleX;
  const h = rawH * scaleY;

  if (isMirrored) {
    x = cW - (x + w);
  }

  // Corner bracket size proportional to scaled face size
  const cornerLength = Math.max(10, Math.min(w, h) * 0.25);
  const strokeWidth = 3.5;

  let Icon = UserCheck;
  let statusText = 'PRESENT';
  const isExamFlagged = isExamMode && face.exam_status && face.exam_status !== 'NORMAL' && face.exam_status !== 'WRITING';

  if (isExamMode && face.exam_status) {
    switch (face.exam_status) {
      case 'TURNING_BACK':
        Icon = AlertTriangle;
        statusText = 'TURNING BACK';
        break;
      case 'PEEPING_PAPER':
        Icon = Eye;
        statusText = 'PEEPING PAPER';
        break;
      case 'SUSPICIOUS_HEAD_TURN':
        Icon = AlertCircle;
        statusText = 'HEAD TURN';
        break;
      case 'PHONE_DETECTED':
        Icon = Smartphone;
        statusText = 'PHONE DETECTED';
        break;
      case 'WRITING':
        Icon = ShieldCheck;
        statusText = 'WRITING (DESK)';
        break;
      case 'NORMAL':
        Icon = ShieldCheck;
        statusText = 'FOCUSED';
        break;
      default:
        Icon = UserCheck;
        statusText = face.exam_status;
    }
  } else if (isPhoneItem) {
    Icon = Smartphone;
    statusText = 'PHONE';
  } else if (face.status === 'phone_usage') {
    Icon = Smartphone;
    statusText = 'USING PHONE';
  } else if (face.status === 'drowsiness') {
    Icon = Moon;
    statusText = 'DROWSY';
  } else if (face.status === 'head_down') {
    Icon = MoveDown;
    statusText = 'HEAD DOWN';
  } else if (face.status === 'poor_posture') {
    Icon = AlertOctagon;
    statusText = 'POOR POSTURE';
  } else if (face.status === 'leaning') {
    Icon = MoveHorizontal;
    statusText = 'LEANING';
  } else if (face.status === 'looking_away') {
    Icon = EyeOff;
    statusText = 'LOOKING AWAY';
  } else if (!face.recognized) {
    Icon = ShieldQuestion;
    statusText = 'UNKNOWN';
  }

  // Similarity percentage string
  const simPct = face.similarity != null ? Math.round(face.similarity * 100) : null;

  // Show bottom angle HUD in both exam mode and normal mode when angles exist
  const showAngleHud = face.pitch !== undefined && face.roll !== undefined;
  const pitchLabel = face.pitch != null ? (face.pitch > 0 ? `+${face.pitch}` : `${face.pitch}`) : '0';
  const rollLabel = face.roll != null ? (face.roll > 0 ? `+${face.roll}` : `${face.roll}`) : '0';
  const yawLabel = face.yaw != null ? (face.yaw > 0 ? `+${face.yaw}` : `${face.yaw}`) : '0';

  // Pulsing for exam alerts or posture alerts
  const shouldPulse = isExamFlagged || ['head_down', 'poor_posture', 'drowsiness'].includes(face.status);

  return (
    <div
      className={`absolute pointer-events-none transition-all duration-75 ${
        shouldPulse ? 'animate-pulse' : ''
      }`}
      style={{
        left: `${x}px`,
        top: `${y}px`,
        width: `${w}px`,
        height: `${h}px`,
      }}
    >
      {/* Reticle Full Bounding Box + Corner Brackets SVG */}
      <svg className="w-full h-full overflow-visible">
        {/* Full Bounding Outer Box */}
        <rect
          x="0"
          y="0"
          width={w}
          height={h}
          fill={
            isPhoneItem || face.exam_status === 'PHONE_DETECTED'
              ? '#EC48991A'
              : shouldPulse
              ? `${color}1A`
              : 'none'
          }
          stroke={color}
          strokeWidth={shouldPulse ? 2.5 : 2}
          rx="4"
        />

        {/* Top-Left Corner */}
        <path
          d={`M 0 ${cornerLength} L 0 0 L ${cornerLength} 0`}
          fill="none"
          stroke={color}
          strokeWidth={strokeWidth}
        />
        {/* Top-Right Corner */}
        <path
          d={`M ${w - cornerLength} 0 L ${w} 0 L ${w} ${cornerLength}`}
          fill="none"
          stroke={color}
          strokeWidth={strokeWidth}
        />
        {/* Bottom-Right Corner */}
        <path
          d={`M ${w} ${h - cornerLength} L ${w} ${h} L ${w - cornerLength} ${h}`}
          fill="none"
          stroke={color}
          strokeWidth={strokeWidth}
        />
        {/* Bottom-Left Corner */}
        <path
          d={`M ${cornerLength} ${h} L 0 ${h} L 0 ${h - cornerLength}`}
          fill="none"
          stroke={color}
          strokeWidth={strokeWidth}
        />

        {/* Center Crosshair Dot */}
        <circle cx={w / 2} cy={h / 2} r="2.5" fill={color} opacity="0.8" />
      </svg>

      {/* Reticle Tag Badge Header */}
      <div
        className="absolute -top-9 left-0 flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-mono font-bold shadow-lg backdrop-blur-md border border-white/20 whitespace-nowrap z-10"
        style={{
          backgroundColor: color,
          color: '#FFFFFF',
        }}
      >
        <Icon className="w-3.5 h-3.5 shrink-0" />
        {isPhoneItem ? (
          <span>PHONE</span>
        ) : (
          <>
            <span className="truncate max-w-[110px]">{face.name}</span>
            {face.usn && face.usn !== 'N/A' && (
              <span className="opacity-90">({face.usn})</span>
            )}
            {simPct != null && (
              <span className="text-[9px] px-1 py-0.5 rounded bg-black/30 tabular-nums">
                {simPct}%
              </span>
            )}
            <span className="ml-1 text-[9px] uppercase px-1.5 py-0.5 rounded bg-black/40 tracking-wider">
              {statusText}
            </span>
          </>
        )}
      </div>

      {/* Head Pose Angle Bottom Chip — shown in both normal and exam mode */}
      {showAngleHud && (
        <div
          className="absolute -bottom-6 left-1/2 -translate-x-1/2 flex items-center gap-1.5 px-2 py-0.5 rounded text-[10px] font-mono font-bold shadow-md backdrop-blur-md border whitespace-nowrap z-10"
          style={{
            backgroundColor: 'rgba(15, 23, 42, 0.85)',
            borderColor: color,
            color: color
          }}
        >
          <Compass className="w-3 h-3 shrink-0" />
          <span>
            {isExamMode
              ? `Yaw: ${yawLabel}° | Pitch: ${pitchLabel}°`
              : `P: ${pitchLabel}° R: ${rollLabel}°`}
          </span>
        </div>
      )}
    </div>
  );
}
