import React, { useState } from 'react';
import { Activity, Lock, User, KeyRound, AlertCircle, ShieldCheck, GraduationCap, Users, Eye, EyeOff, Zap, Cpu, Sparkles, CheckCircle2, Shield } from 'lucide-react';
import { apiRequest, setAuthToken } from '../api/client';

export default function LoginPage({ onLoginSuccess }) {
  const [activeRole, setActiveRole] = useState('admin'); // 'admin' | 'teacher' | 'student'
  const [username, setUsername] = useState('admin');
  const [password, setPassword] = useState('Admin@12345');
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const handleRoleChange = (role) => {
    setActiveRole(role);
    setError('');
    if (role === 'admin') {
      setUsername('admin');
      setPassword('Admin@12345');
    } else if (role === 'teacher') {
      setUsername('teacher');
      setPassword('Teacher@12345');
    } else if (role === 'student') {
      setUsername('1');
      setPassword('Student@12345');
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setLoading(true);

    try {
      const data = await apiRequest('/auth/login', {
        method: 'POST',
        body: JSON.stringify({ username, password }),
      });

      if (data.access_token) {
        setAuthToken(data.access_token);
        onLoginSuccess({
          username: data.username,
          role: data.role,
          usn: data.usn
        });
      }
    } catch (err) {
      setError(err.message || 'Invalid username or password.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-[calc(100vh-60px)] flex items-center justify-center p-4 sm:p-6 bg-gradient-to-br from-dark-bg via-[#0B132B] to-dark-bg relative overflow-hidden">
      {/* Background Animated Gradient Orbs */}
      <div className="absolute top-1/4 left-1/4 w-96 h-96 bg-brand-teal/15 rounded-full blur-[120px] pointer-events-none animate-pulse" />
      <div className="absolute bottom-1/4 right-1/4 w-96 h-96 bg-brand-accent/15 rounded-full blur-[120px] pointer-events-none animate-pulse" />

      {/* Main Split Glassmorphism Card */}
      <div className="w-full max-w-4xl bg-dark-card/90 backdrop-blur-xl border border-dark-border/80 rounded-3xl shadow-2xl overflow-hidden grid grid-cols-1 lg:grid-cols-12 relative z-10">
        
        {/* Left Visual Hero Section (5 Columns on Large Screens) */}
        <div className="lg:col-span-5 p-8 bg-gradient-to-b from-dark-surface/90 via-dark-bg/80 to-dark-surface/90 border-b lg:border-b-0 lg:border-r border-dark-border/60 flex flex-col justify-between relative overflow-hidden">
          {/* Subtle Cyber Grid Overlay */}
          <div className="absolute inset-0 bg-[radial-gradient(#10B981_1px,transparent_1px)] [background-size:16px_16px] opacity-10 pointer-events-none" />

          <div className="relative z-10 space-y-6">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-xl bg-brand-teal/20 border border-brand-teal/40 flex items-center justify-center text-brand-teal shadow-md glow-teal">
                <Activity className="w-5 h-5 animate-pulse text-brand-accent" />
              </div>
              <div>
                <h1 className="font-display font-bold text-sm tracking-wider text-white uppercase">Smart Attendance</h1>
                <p className="text-[10px] font-mono text-brand-teal font-semibold">AI MONITORING SYSTEM</p>
              </div>
            </div>

            <div className="space-y-3 pt-2">
              <h2 className="font-display text-xl font-bold text-white leading-tight">
                Real-Time Attendance & Behaviour Analytics
              </h2>
              <p className="text-xs text-slate-400 font-sans leading-relaxed">
                Powered by YuNet face detection, OpenCV SFace 128D embeddings, and MediaPipe posture & drowsiness tracking.
              </p>
            </div>

            {/* Feature Highlights List */}
            <div className="space-y-2.5 pt-3 font-mono text-xs">
              <div className="flex items-center gap-2.5 text-slate-300">
                <Zap className="w-4 h-4 text-brand-teal shrink-0" />
                <span>Sub-25ms WebSocket Frame Streaming</span>
              </div>
              <div className="flex items-center gap-2.5 text-slate-300">
                <Cpu className="w-4 h-4 text-amber-400 shrink-0" />
                <span>YuNet + SFace Face Recognition</span>
              </div>
              <div className="flex items-center gap-2.5 text-slate-300">
                <Sparkles className="w-4 h-4 text-pink-400 shrink-0" />
                <span>Phone Detection & Drowsiness Alerting</span>
              </div>
              <div className="flex items-center gap-2.5 text-slate-300">
                <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
                <span>Asynchronous Posture & Engagement</span>
              </div>
            </div>
          </div>

          {/* System Status Footer */}
          <div className="relative z-10 pt-6 mt-6 border-t border-dark-border/40 flex items-center justify-between font-mono text-[11px]">
            <span className="text-slate-400 flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-full bg-emerald-500 animate-ping inline-block" /> AI Engine Active
            </span>
            <span className="text-slate-500">v2.4 LTS</span>
          </div>
        </div>

        {/* Right Form Section (7 Columns on Large Screens) */}
        <div className="lg:col-span-7 p-8 flex flex-col justify-center space-y-6 bg-dark-card/60">
          <div>
            <h3 className="font-display text-xl font-bold text-white tracking-tight">Portal Authentication</h3>
            <p className="text-xs text-slate-400 mt-1">Select your user role to sign into the system</p>
          </div>

          {/* Role Switcher Pills */}
          <div className="grid grid-cols-3 gap-2 p-1.5 bg-dark-bg/90 rounded-2xl border border-dark-border/80">
            <button
              type="button"
              onClick={() => handleRoleChange('admin')}
              className={`py-2 px-3 rounded-xl text-xs font-semibold flex items-center justify-center gap-1.5 transition-all cursor-pointer ${
                activeRole === 'admin'
                  ? 'bg-amber-500 text-black shadow-lg glow-amber'
                  : 'text-slate-400 hover:text-white hover:bg-dark-surface/50'
              }`}
            >
              <ShieldCheck className="w-3.5 h-3.5" />
              Admin
            </button>

            <button
              type="button"
              onClick={() => handleRoleChange('teacher')}
              className={`py-2 px-3 rounded-xl text-xs font-semibold flex items-center justify-center gap-1.5 transition-all cursor-pointer ${
                activeRole === 'teacher'
                  ? 'bg-brand-teal text-white shadow-lg glow-teal'
                  : 'text-slate-400 hover:text-white hover:bg-dark-surface/50'
              }`}
            >
              <Users className="w-3.5 h-3.5" />
              Teacher
            </button>

            <button
              type="button"
              onClick={() => handleRoleChange('student')}
              className={`py-2 px-3 rounded-xl text-xs font-semibold flex items-center justify-center gap-1.5 transition-all cursor-pointer ${
                activeRole === 'student'
                  ? 'bg-emerald-500 text-black shadow-lg glow-emerald'
                  : 'text-slate-400 hover:text-white hover:bg-dark-surface/50'
              }`}
            >
              <GraduationCap className="w-3.5 h-3.5" />
              Student
            </button>
          </div>

          {/* Clean Quick Demo Preset Buttons (No raw password strings!) */}
          <div className="flex items-center gap-2 p-2 bg-dark-bg/50 border border-dark-border/40 rounded-xl font-mono text-[11px]">
            <span className="text-slate-400 shrink-0 flex items-center gap-1">
              <Zap className="w-3 h-3 text-brand-teal" /> Demo Account:
            </span>
            <div className="flex items-center gap-1.5 flex-1 justify-end">
              <button
                type="button"
                onClick={() => handleRoleChange('admin')}
                className={`px-2.5 py-1 rounded-lg text-[10px] font-bold transition-all cursor-pointer border ${
                  activeRole === 'admin'
                    ? 'bg-amber-500/20 text-amber-400 border-amber-500/40'
                    : 'bg-dark-bg text-slate-400 border-dark-border hover:text-slate-200'
                }`}
              >
                Admin
              </button>
              <button
                type="button"
                onClick={() => handleRoleChange('teacher')}
                className={`px-2.5 py-1 rounded-lg text-[10px] font-bold transition-all cursor-pointer border ${
                  activeRole === 'teacher'
                    ? 'bg-teal-500/20 text-teal-300 border-teal-500/40'
                    : 'bg-dark-bg text-slate-400 border-dark-border hover:text-slate-200'
                }`}
              >
                Teacher
              </button>
              <button
                type="button"
                onClick={() => handleRoleChange('student')}
                className={`px-2.5 py-1 rounded-lg text-[10px] font-bold transition-all cursor-pointer border ${
                  activeRole === 'student'
                    ? 'bg-emerald-500/20 text-emerald-400 border-emerald-500/40'
                    : 'bg-dark-bg text-slate-400 border-dark-border hover:text-slate-200'
                }`}
              >
                Student
              </button>
            </div>
          </div>

          {error && (
            <div className="p-3.5 bg-rose-950/60 border border-rose-500/30 text-rose-300 rounded-xl text-xs flex items-center gap-2.5 font-mono">
              <AlertCircle className="w-4 h-4 shrink-0 text-rose-400" />
              <span>{error}</span>
            </div>
          )}

          {/* Form Controls */}
          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-xs font-mono text-slate-300 mb-1.5 uppercase tracking-wider font-semibold">
                {activeRole === 'student' ? 'Student Name or USN' : `${activeRole} Username`}
              </label>
              <div className="relative">
                <User className="w-4 h-4 text-slate-400 absolute left-3.5 top-3.5" />
                <input
                  type="text"
                  required
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  placeholder={activeRole === 'student' ? '1 or USN' : activeRole}
                  className="w-full bg-dark-bg/90 border border-dark-border rounded-xl py-3 pl-10 pr-4 text-xs text-white placeholder-slate-500 focus:outline-none focus:border-brand-teal transition-all font-mono shadow-inner"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-mono text-slate-300 mb-1.5 uppercase tracking-wider font-semibold">
                Password
              </label>
              <div className="relative">
                <KeyRound className="w-4 h-4 text-slate-400 absolute left-3.5 top-3.5" />
                <input
                  type={showPassword ? 'text' : 'password'}
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  className="w-full bg-dark-bg/90 border border-dark-border rounded-xl py-3 pl-10 pr-10 text-xs text-white placeholder-slate-500 focus:outline-none focus:border-brand-teal transition-all font-mono shadow-inner"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  className="absolute right-3.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-white transition-colors cursor-pointer"
                  title={showPassword ? 'Hide password' : 'Show password'}
                >
                  {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
            </div>

            <button
              type="submit"
              disabled={loading}
              className={`w-full mt-2 font-semibold py-3.5 rounded-xl text-xs transition-all shadow-xl flex items-center justify-center gap-2 text-white cursor-pointer active:scale-[0.99] ${
                activeRole === 'admin'
                  ? 'bg-amber-500 hover:bg-amber-600 text-black glow-amber'
                  : activeRole === 'teacher'
                  ? 'bg-brand-teal hover:bg-teal-600 glow-teal'
                  : 'bg-emerald-500 hover:bg-emerald-600 text-black glow-emerald'
              } disabled:opacity-50`}
            >
              {loading ? (
                <span className="w-4 h-4 border-2 border-white/20 border-t-white rounded-full animate-spin" />
              ) : (
                <>
                  <Lock className="w-4 h-4" />
                  Sign In as {activeRole.toUpperCase()}
                </>
              )}
            </button>
          </form>

          {/* Security Footer Badge */}
          <div className="pt-2 text-center">
            <span className="text-[10px] font-mono text-slate-500 flex items-center justify-center gap-1">
              <Shield className="w-3 h-3 text-slate-500" />
              Secured with 256-Bit JWT & PBKDF2 Password Encryption
            </span>
          </div>
        </div>

      </div>
    </div>
  );
}
