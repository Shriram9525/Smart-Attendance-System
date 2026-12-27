import React, { useState } from 'react';
import { Camera, Activity, Users, History, LogOut, Clock, Wifi, ShieldCheck, ShieldAlert, GraduationCap, KeyRound, X, AlertCircle } from 'lucide-react';
import PasswordInput, { checkPasswordCriteria } from './PasswordInput';
import { apiRequest } from '../api/client';

export default function Navbar({
  currentView,
  setCurrentView,
  cameras,
  selectedCameraId,
  onSelectCamera,
  sessionActive,
  sessionMode = 'regular',
  setSessionMode = () => {},
  sessionElapsedSec,
  latencyMs,
  wsConnected,
  currentUser,
  onLogout
}) {
  const userRole = currentUser?.role || 'teacher';
  const username = currentUser?.username || 'User';

  // Change Password Modal State
  const [changePwdModalOpen, setChangePwdModalOpen] = useState(false);
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [pwdLoading, setPwdLoading] = useState(false);
  const [pwdError, setPwdError] = useState('');

  const formatTime = (secs) => {
    const hrs = Math.floor(secs / 3600);
    const mins = Math.floor((secs % 3600) / 60);
    const s = secs % 60;
    if (hrs > 0) {
      return `${hrs.toString().padStart(2, '0')}:${mins.toString().padStart(2, '0')}:${s.toString().padStart(2, '0')}`;
    }
    return `${mins.toString().padStart(2, '0')}:${s.toString().padStart(2, '0')}`;
  };

  const handleOpenPwdModal = () => {
    setCurrentPassword('');
    setNewPassword('');
    setConfirmPassword('');
    setPwdError('');
    setChangePwdModalOpen(true);
  };

  const handleChangePasswordSubmit = async (e) => {
    e.preventDefault();
    setPwdError('');

    if (!currentPassword || !newPassword || !confirmPassword) {
      setPwdError('All fields are required.');
      return;
    }

    const { isValid } = checkPasswordCriteria(newPassword);
    if (!isValid) {
      setPwdError('New password must satisfy all policy requirements.');
      return;
    }

    if (newPassword !== confirmPassword) {
      setPwdError('New password and confirm password do not match.');
      return;
    }

    setPwdLoading(true);

    try {
      await apiRequest('/auth/change-password', {
        method: 'POST',
        body: JSON.stringify({
          current_password: currentPassword,
          new_password: newPassword,
          confirm_password: confirmPassword
        })
      });

      alert('Your password has been changed successfully!');
      setChangePwdModalOpen(false);
    } catch (err) {
      setPwdError(err.message || 'Failed to change password.');
    } finally {
      setPwdLoading(false);
    }
  };

  return (
    <header className="bg-dark-surface/90 border-b border-dark-border backdrop-blur-md sticky top-0 z-50 px-4 py-2.5">
      <div className="max-w-7xl mx-auto flex flex-col md:flex-row items-center justify-between gap-3">
        {/* Brand Header */}
        <div className="flex items-center gap-3 w-full md:w-auto justify-between">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-brand-teal flex items-center justify-center text-white shadow-lg glow-teal">
              <Activity className="w-5 h-5 text-brand-accent" />
            </div>
            <div>
              <h1 className="font-display font-bold text-base text-white tracking-tight flex items-center gap-2">
                SMART ATTENDANCE
                <span className={`text-[10px] font-mono font-bold px-2 py-0.5 rounded-full border uppercase ${
                  userRole === 'admin'
                    ? 'bg-amber-500/20 text-amber-400 border-amber-500/30'
                    : userRole === 'teacher'
                    ? 'bg-brand-teal/20 text-brand-accent border-brand-teal/40'
                    : 'bg-emerald-500/20 text-emerald-400 border-emerald-500/30'
                }`}>
                  {userRole}
                </span>
              </h1>
              <p className="text-[11px] text-dark-muted font-mono">
                Logged in as <span className="text-white font-medium">{username}</span>
              </p>
            </div>
          </div>

          {/* Mobile Actions */}
          <div className="flex md:hidden items-center gap-1">
            <button
              onClick={handleOpenPwdModal}
              title="Change Password"
              className="p-2 text-slate-400 hover:text-brand-accent rounded-lg hover:bg-dark-card"
            >
              <KeyRound className="w-4 h-4" />
            </button>
            <button
              onClick={onLogout}
              className="p-2 text-slate-400 hover:text-rose-400 rounded-lg hover:bg-dark-card"
            >
              <LogOut className="w-4 h-4" />
            </button>
          </div>
        </div>

        {/* Middle Navigation Tabs based on Role */}
        <div className="flex items-center gap-1 bg-dark-bg p-1 rounded-xl border border-dark-border/60">
          {userRole === 'admin' && (
            <>
              <button
                onClick={() => setCurrentView('admin')}
                className={`flex items-center gap-2 px-3.5 py-1.5 rounded-lg text-xs font-medium transition-all cursor-pointer ${
                  currentView === 'admin'
                    ? 'bg-amber-500 text-black font-bold shadow-md'
                    : 'text-dark-muted hover:text-white hover:bg-dark-card'
                }`}
              >
                <ShieldCheck className="w-3.5 h-3.5" />
                Admin Console
              </button>

              <button
                onClick={() => setCurrentView('dashboard')}
                className={`flex items-center gap-2 px-3.5 py-1.5 rounded-lg text-xs font-medium transition-all cursor-pointer ${
                  currentView === 'dashboard'
                    ? 'bg-brand-teal text-white shadow-md'
                    : 'text-dark-muted hover:text-white hover:bg-dark-card'
                }`}
              >
                <Camera className="w-3.5 h-3.5" />
                Live Camera
              </button>

              <button
                onClick={() => setCurrentView('sessions')}
                className={`flex items-center gap-2 px-3.5 py-1.5 rounded-lg text-xs font-medium transition-all cursor-pointer ${
                  currentView === 'sessions'
                    ? 'bg-brand-teal text-white shadow-md'
                    : 'text-dark-muted hover:text-white hover:bg-dark-card'
                }`}
              >
                <History className="w-3.5 h-3.5" />
                Past Sessions
              </button>
            </>
          )}

          {userRole === 'teacher' && (
            <>
              <button
                onClick={() => {
                  setCurrentView('dashboard');
                  setSessionMode('regular');
                }}
                className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold transition-all cursor-pointer ${
                  currentView === 'dashboard' && sessionMode === 'regular'
                    ? 'bg-brand-teal text-white shadow-md'
                    : 'text-dark-muted hover:text-white hover:bg-dark-card'
                }`}
                title="Classroom Attendance & Engagement"
              >
                <Camera className="w-3.5 h-3.5" />
                Attendance Mode
              </button>

              <button
                onClick={() => {
                  setCurrentView('dashboard');
                  setSessionMode('exam');
                }}
                className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-bold transition-all cursor-pointer ${
                  currentView === 'dashboard' && sessionMode === 'exam'
                    ? 'bg-indigo-600 text-white shadow-md shadow-indigo-500/30'
                    : 'text-indigo-400 hover:text-white hover:bg-indigo-950/40'
                }`}
                title="AI Exam Proctoring & Anti-Cheat"
              >
                <ShieldAlert className="w-3.5 h-3.5 text-indigo-300" />
                Exam Mode
              </button>

              <button
                onClick={() => setCurrentView('enrollment')}
                className={`flex items-center gap-2 px-3.5 py-1.5 rounded-lg text-xs font-medium transition-all cursor-pointer ${
                  currentView === 'enrollment'
                    ? 'bg-brand-teal text-white shadow-md'
                    : 'text-dark-muted hover:text-white hover:bg-dark-card'
                }`}
              >
                <Users className="w-3.5 h-3.5" />
                Student Roster
              </button>

              <button
                onClick={() => setCurrentView('sessions')}
                className={`flex items-center gap-2 px-3.5 py-1.5 rounded-lg text-xs font-medium transition-all cursor-pointer ${
                  currentView === 'sessions'
                    ? 'bg-brand-teal text-white shadow-md'
                    : 'text-dark-muted hover:text-white hover:bg-dark-card'
                }`}
              >
                <History className="w-3.5 h-3.5" />
                History & Reports
              </button>
            </>
          )}

          {userRole === 'student' && (
            <button
              onClick={() => setCurrentView('student_dashboard')}
              className="flex items-center gap-2 px-4 py-1.5 rounded-lg text-xs font-bold bg-emerald-500 text-black shadow-md cursor-pointer"
            >
              <GraduationCap className="w-4 h-4" />
              My Attendance & Warnings
            </button>
          )}
        </div>

        {/* Right Status Controls */}
        <div className="flex items-center gap-3 w-full md:w-auto justify-end">
          {userRole !== 'student' && (
            <div className="relative flex items-center gap-1.5 bg-dark-card px-2.5 py-1 rounded-lg border border-dark-border">
              <Camera className="w-3.5 h-3.5 text-brand-accent shrink-0" />
              <select
                value={selectedCameraId || ''}
                onChange={(e) => onSelectCamera(e.target.value)}
                className="bg-transparent text-xs text-slate-200 focus:outline-none cursor-pointer max-w-[140px] truncate"
              >
                {cameras.length === 0 && <option value="">Default Camera</option>}
                {cameras.map((cam, idx) => (
                  <option key={cam.deviceId || idx} value={cam.deviceId} className="bg-dark-card text-slate-200">
                    {cam.label || `Camera ${idx + 1}`}
                  </option>
                ))}
              </select>
            </div>
          )}

          {/* Session Timer */}
          {sessionActive && (
            <div className="flex items-center gap-1.5 bg-emerald-950/60 border border-emerald-500/30 text-emerald-400 px-2.5 py-1 rounded-lg font-mono text-xs">
              <Clock className="w-3.5 h-3.5 animate-pulse" />
              <span>{formatTime(sessionElapsedSec)}</span>
            </div>
          )}

          {/* Latency Indicator */}
          {userRole !== 'student' && (
            <div className={`flex items-center gap-1.5 px-2.5 py-1 rounded-lg font-mono text-xs border ${
              wsConnected 
                ? 'bg-dark-card text-emerald-400 border-emerald-500/20'
                : 'bg-rose-950/40 text-rose-400 border-rose-500/30'
            }`}>
              <Wifi className={`w-3.5 h-3.5 ${wsConnected ? 'text-emerald-400' : 'text-rose-400'}`} />
              <span>{wsConnected ? `${latencyMs} ms` : 'Disconnected'}</span>
            </div>
          )}

          {/* Change Password Button */}
          <button
            onClick={handleOpenPwdModal}
            title="Change Password"
            className="hidden md:flex items-center gap-1.5 px-3 py-1.5 text-xs text-slate-300 hover:text-brand-accent hover:bg-dark-card rounded-lg transition-colors border border-transparent hover:border-brand-teal/30 cursor-pointer"
          >
            <KeyRound className="w-3.5 h-3.5 text-brand-accent" />
            Password
          </button>

          {/* Logout Button */}
          <button
            onClick={onLogout}
            title="Logout Account"
            className="hidden md:flex items-center gap-1.5 px-3 py-1.5 text-xs text-slate-300 hover:text-rose-400 hover:bg-dark-card rounded-lg transition-colors border border-transparent hover:border-rose-500/30 cursor-pointer"
          >
            <LogOut className="w-3.5 h-3.5" />
            Logout
          </button>
        </div>
      </div>

      {/* Self-Service Change Password Modal */}
      {changePwdModalOpen && (
        <div className="fixed inset-0 z-50 bg-black/75 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-dark-card border border-dark-border rounded-2xl p-6 max-w-md w-full shadow-2xl space-y-4">
            <div className="flex items-center justify-between pb-3 border-b border-dark-border">
              <h3 className="font-display font-bold text-sm text-white flex items-center gap-2">
                <KeyRound className="w-4 h-4 text-brand-accent" />
                Change Password ({username})
              </h3>
              <button onClick={() => setChangePwdModalOpen(false)} className="p-1 text-slate-400 hover:text-white rounded-lg cursor-pointer">
                <X className="w-4 h-4" />
              </button>
            </div>

            {pwdError && (
              <div className="p-3 bg-rose-950/60 border border-rose-500/30 text-rose-300 rounded-xl text-xs flex items-center gap-2 font-mono">
                <AlertCircle className="w-4 h-4 shrink-0 text-rose-400" />
                <span>{pwdError}</span>
              </div>
            )}

            <form onSubmit={handleChangePasswordSubmit} className="space-y-4">
              <div>
                <label className="block text-slate-300 text-xs font-mono uppercase tracking-wider mb-1.5 font-semibold">
                  Current Password *
                </label>
                <input
                  type="password"
                  required
                  value={currentPassword}
                  onChange={(e) => setCurrentPassword(e.target.value)}
                  placeholder="Enter your current password"
                  className="w-full bg-dark-bg/90 border border-dark-border rounded-xl px-3.5 py-2.5 text-xs text-white placeholder-slate-500 focus:outline-none focus:border-brand-teal transition-all font-mono"
                />
              </div>

              <PasswordInput
                password={newPassword}
                setPassword={setNewPassword}
                confirmPassword={confirmPassword}
                setConfirmPassword={setConfirmPassword}
                showConfirm={true}
                label="New Password"
                placeholder="Enter strong new password"
                required={true}
              />

              <div className="flex justify-end gap-3 pt-2">
                <button
                  type="button"
                  onClick={() => setChangePwdModalOpen(false)}
                  className="px-4 py-2 bg-dark-bg border border-dark-border text-slate-300 hover:text-white rounded-xl text-xs transition-all cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={pwdLoading}
                  className="px-5 py-2 bg-brand-teal hover:bg-teal-600 text-white font-medium rounded-xl text-xs shadow-lg glow-teal transition-all flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
                >
                  {pwdLoading ? 'Updating...' : 'Update Password'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </header>
  );
}
