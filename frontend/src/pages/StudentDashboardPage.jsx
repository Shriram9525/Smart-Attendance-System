import React, { useEffect, useState } from 'react';
import { GraduationCap, ShieldAlert, CheckCircle2, AlertTriangle, Calendar, Moon, Smartphone, Clock, Award, Activity, BookOpen, XCircle } from 'lucide-react';
import { apiRequest } from '../api/client';

export default function StudentDashboardPage({ currentUser }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    async function loadDashboard() {
      try {
        setLoading(true);
        const res = await apiRequest('/student/dashboard');
        setData(res);
      } catch (err) {
        setError(err.message || 'Failed to load student dashboard data.');
      } finally {
        setLoading(false);
      }
    }

    loadDashboard();
  }, []);

  if (loading) {
    return (
      <div className="max-w-7xl mx-auto px-4 py-16 text-center">
        <Activity className="w-8 h-8 text-brand-accent animate-spin mx-auto mb-3" />
        <p className="text-xs font-mono text-slate-400">Loading student attendance & behaviour record...</p>
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="max-w-4xl mx-auto px-4 py-12">
        <div className="bg-rose-950/60 border border-rose-500/30 text-rose-300 p-6 rounded-2xl text-center">
          <AlertTriangle className="w-8 h-8 text-rose-400 mx-auto mb-2" />
          <h3 className="font-bold text-lg mb-1">Student Portal Error</h3>
          <p className="text-xs text-slate-300 font-mono">{error || 'No student data found for this account.'}</p>
        </div>
      </div>
    );
  }

  const { student, stats, subject_wise, warnings, history } = data;

  return (
    <div className="max-w-7xl mx-auto px-4 py-6 space-y-6">
      {/* Top Header Card */}
      <div className="bg-dark-card border border-dark-border rounded-2xl p-6 shadow-xl flex flex-col md:flex-row items-center justify-between gap-6">
        <div className="flex items-center gap-5">
          <div className="relative">
            {student.photo_path ? (
              <img
                src={student.photo_path}
                alt={student.name}
                className="w-16 h-16 rounded-2xl object-cover border-2 border-brand-teal shadow-lg"
              />
            ) : (
              <div className="w-16 h-16 rounded-2xl bg-brand-teal/20 border-2 border-brand-teal flex items-center justify-center text-brand-teal font-bold text-xl">
                {student.name.charAt(0)}
              </div>
            )}
            <div className="absolute -bottom-1 -right-1 bg-emerald-500 w-4 h-4 rounded-full border-2 border-dark-card" />
          </div>

          <div>
            <div className="flex items-center gap-2">
              <h2 className="font-display text-2xl font-bold text-white tracking-tight">{student.name}</h2>
              <span className="text-xs font-mono px-2 py-0.5 rounded-full bg-emerald-500/20 text-emerald-400 border border-emerald-500/30 font-medium">
                ACTIVE STUDENT
              </span>
            </div>
            <p className="text-xs text-dark-muted font-mono mt-0.5">USN: {student.usn}</p>
          </div>
        </div>

        {/* Overall Attendance Rate Gauge Card */}
        <div className="flex items-center gap-6 bg-dark-bg/80 border border-dark-border/60 rounded-xl px-6 py-4">
          <div>
            <p className="text-[11px] font-mono uppercase text-dark-muted">Overall Attendance Rate</p>
            <p className="text-3xl font-bold font-mono text-emerald-400 mt-0.5">
              {stats.attendance_pct}%
            </p>
            <p className="text-[10px] font-mono text-slate-400 mt-1">
              {stats.attended_sessions} / {stats.total_sessions} Total Classes Attended
            </p>
          </div>
          <div className="w-14 h-14 rounded-full border-4 border-emerald-500/30 flex items-center justify-center text-emerald-400 font-bold font-mono text-sm shadow-inner">
            {stats.attendance_pct}%
          </div>
        </div>
      </div>

      {/* Summary Stats Grid (4 Cards) */}
      <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-4">
        <div className="bg-dark-card border border-dark-border rounded-xl p-4 flex items-center justify-between shadow-lg">
          <div>
            <p className="text-[11px] font-mono uppercase text-dark-muted">Total Classes</p>
            <p className="text-2xl font-bold font-mono text-white mt-1">{stats.total_sessions}</p>
          </div>
          <Calendar className="w-6 h-6 text-brand-accent/80" />
        </div>

        <div className="bg-dark-card border border-dark-border rounded-xl p-4 flex items-center justify-between shadow-lg">
          <div>
            <p className="text-[11px] font-mono uppercase text-dark-muted">Classes Attended</p>
            <p className="text-2xl font-bold font-mono text-emerald-400 mt-1">{stats.attended_sessions}</p>
          </div>
          <CheckCircle2 className="w-6 h-6 text-emerald-400/80" />
        </div>

        <div className="bg-dark-card border border-dark-border rounded-xl p-4 flex items-center justify-between shadow-lg">
          <div>
            <p className="text-[11px] font-mono uppercase text-dark-muted">Classes Missed</p>
            <p className="text-2xl font-bold font-mono text-amber-400 mt-1">{stats.missed_sessions ?? (stats.total_sessions - stats.attended_sessions)}</p>
          </div>
          <XCircle className="w-6 h-6 text-amber-400/80" />
        </div>

        <div className="bg-dark-card border border-dark-border rounded-xl p-4 flex items-center justify-between shadow-lg">
          <div>
            <p className="text-[11px] font-mono uppercase text-dark-muted">Attendance Pct</p>
            <p className="text-2xl font-bold font-mono text-brand-teal mt-1">{stats.attendance_pct}%</p>
          </div>
          <Award className="w-6 h-6 text-brand-teal/80" />
        </div>
      </div>

      {/* SUBJECT-WISE ATTENDANCE BREAKDOWN */}
      <div className="bg-dark-card border border-dark-border rounded-2xl p-6 shadow-xl space-y-4">
        <div className="flex items-center justify-between border-b border-dark-border/60 pb-3">
          <h3 className="font-display font-bold text-base text-white flex items-center gap-2">
            <BookOpen className="w-5 h-5 text-brand-teal" />
            Subject-Wise Attendance Breakdown
          </h3>
          <span className="text-xs font-mono text-slate-400">Course Overview</span>
        </div>

        {(!subject_wise || subject_wise.length === 0) ? (
          <p className="text-xs text-slate-500 text-center py-6">No subject attendance records found.</p>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
            {subject_wise.map((item, idx) => (
              <div key={idx} className="bg-dark-bg/80 border border-dark-border/60 rounded-xl p-4 space-y-2">
                <div className="flex items-center justify-between">
                  <h4 className="font-bold text-sm text-slate-100 truncate" title={item.subject}>{item.subject}</h4>
                  <span className={`text-xs font-mono font-bold px-2 py-0.5 rounded-full ${
                    item.attendance_pct >= 85 ? 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/30' :
                    item.attendance_pct >= 75 ? 'bg-amber-500/20 text-amber-400 border border-amber-500/30' :
                    'bg-rose-500/20 text-rose-400 border border-rose-500/30'
                  }`}>
                    {item.attendance_pct}%
                  </span>
                </div>

                <div className="w-full bg-dark-card h-2 rounded-full overflow-hidden border border-dark-border">
                  <div
                    className={`h-full transition-all duration-300 ${
                      item.attendance_pct >= 85 ? 'bg-emerald-500' :
                      item.attendance_pct >= 75 ? 'bg-amber-500' : 'bg-rose-500'
                    }`}
                    style={{ width: `${item.attendance_pct}%` }}
                  />
                </div>

                <div className="flex items-center justify-between text-[10px] font-mono text-slate-400 pt-1">
                  <span>Attended: <strong className="text-emerald-400">{item.attended_classes}</strong></span>
                  <span>Total: <strong className="text-white">{item.total_classes}</strong></span>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Main Grid: Warnings Feed & Class History Table */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Class Session Attendance History Table (2 Spans) */}
        <div className="lg:col-span-2 bg-dark-card border border-dark-border rounded-2xl p-6 shadow-xl space-y-4">
          <div className="flex items-center justify-between pb-3 border-b border-dark-border/60">
            <h3 className="font-display font-bold text-base text-white flex items-center gap-2">
              <Clock className="w-5 h-5 text-brand-accent" />
              Detailed Class Attendance History
            </h3>
            <span className="text-[11px] font-mono text-slate-400">{history.length} Session Logs</span>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs border-collapse">
              <thead>
                <tr className="border-b border-dark-border text-dark-muted font-mono uppercase tracking-wider">
                  <th className="py-2.5 px-3">Date</th>
                  <th className="py-2.5 px-3">Time</th>
                  <th className="py-2.5 px-3">Subject</th>
                  <th className="py-2.5 px-3">Section</th>
                  <th className="py-2.5 px-3 text-right">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-dark-border/60">
                {history.length === 0 ? (
                  <tr>
                    <td colSpan="5" className="text-center py-8 text-slate-500">
                      No attendance records logged yet.
                    </td>
                  </tr>
                ) : (
                  history.map((h, idx) => (
                    <tr key={h.id || idx} className="hover:bg-dark-surface/60 transition-colors">
                      <td className="py-3 px-3 font-mono text-slate-300">{h.date || 'N/A'}</td>
                      <td className="py-3 px-3 font-mono text-slate-400">{h.time || 'N/A'}</td>
                      <td className="py-3 px-3 font-semibold text-white">{h.subject}</td>
                      <td className="py-3 px-3 font-mono text-slate-400">{h.section || 'CSE-A'}</td>
                      <td className="py-3 px-3 text-right font-mono">
                        {h.status === 'Present' ? (
                          <span className="inline-flex items-center gap-1 text-[10px] font-mono font-medium px-2.5 py-0.5 rounded-full bg-emerald-500/20 text-emerald-400 border border-emerald-500/30">
                            <CheckCircle2 className="w-3 h-3" /> PRESENT
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 text-[10px] font-mono font-medium px-2.5 py-0.5 rounded-full bg-slate-800 text-slate-400 border border-slate-700">
                            <XCircle className="w-3 h-3" /> ABSENT
                          </span>
                        )}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>

        {/* Flagged Behaviour Warning Feed (1 Span) */}
        <div className="bg-dark-card border border-dark-border rounded-2xl p-6 shadow-xl space-y-4">
          <div className="flex items-center justify-between pb-3 border-b border-dark-border/60">
            <h3 className="font-display font-bold text-base text-white flex items-center gap-2">
              <ShieldAlert className="w-5 h-5 text-pink-400" />
              Confirmed Warnings ({warnings.length})
            </h3>
            <span className="text-[11px] font-mono text-slate-400">Class Feed</span>
          </div>

          <div className="space-y-3 max-h-[350px] overflow-y-auto pr-1">
            {warnings.length === 0 ? (
              <div className="text-center py-10 text-slate-500 text-xs">
                <CheckCircle2 className="w-8 h-8 text-emerald-400/60 mx-auto mb-2" />
                No confirmed behaviour warnings flagged! Keep up the good work.
              </div>
            ) : (
              warnings.map((w) => (
                <div
                  key={w.id}
                  className={`p-3.5 rounded-xl border text-xs flex items-start justify-between shadow-md ${
                    w.event_type === 'drowsiness'
                      ? 'bg-rose-950/50 border-rose-500/40 text-rose-200'
                      : 'bg-pink-950/50 border-pink-500/40 text-pink-200'
                  }`}
                >
                  <div className="space-y-1">
                    <div className="flex items-center gap-1.5 font-bold text-slate-100">
                      {w.event_type === 'drowsiness' ? (
                        <Moon className="w-4 h-4 text-rose-400 shrink-0" />
                      ) : (
                        <Smartphone className="w-4 h-4 text-pink-400 shrink-0" />
                      )}
                      <span>{w.event_type === 'drowsiness' ? 'Drowsiness Warning' : 'Cell Phone Warning'}</span>
                    </div>
                    <p className="text-[11px] font-mono text-slate-300">
                      {w.subject ? `${w.subject} (${w.section || 'CSE-A'})` : 'Live Classroom'}
                    </p>
                    <p className="text-[10px] text-slate-400 font-mono">
                      {w.details || 'Detected during live session'}
                    </p>
                  </div>
                  <span className="font-mono text-[10px] text-slate-400 shrink-0">{w.timestamp}</span>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

