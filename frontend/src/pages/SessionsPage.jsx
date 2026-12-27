import React, { useEffect, useState } from 'react';
import { History, FileText, Download, Calendar, CheckCircle2, ShieldAlert, ChevronRight, X, Filter, Edit3, Check, RefreshCw, Mail, Send, Brain, Sparkles, GraduationCap } from 'lucide-react';
import TeachingAnalyticsModal from '../components/TeachingAnalyticsModal';
import { apiRequest } from '../api/client';

export default function SessionsPage() {
  const [sessions, setSessions] = useState([]);
  const [selectedSession, setSelectedSession] = useState(null);
  const [loading, setLoading] = useState(false);
  const [teachingModalOpen, setTeachingModalOpen] = useState(false);
  const [activeAnalysisData, setActiveAnalysisData] = useState(null);

  // Filter States
  const [subjectFilter, setSubjectFilter] = useState('');
  const [sectionFilter, setSectionFilter] = useState('');
  const [dateFilter, setDateFilter] = useState('');

  // Options State
  const [subjectOptions, setSubjectOptions] = useState([
    'Machine Learning',
    'Computer Networks',
    'DBMS',
    'Software Engineering',
    'Data Structures & Algorithms'
  ]);
  const [sectionOptions, setSectionOptions] = useState(['CSE-A', 'CSE-B', 'CSE-C', 'ISE-A', 'ECE-A']);

  // Override Modal State for Past Sessions
  const [overrideModalOpen, setOverrideModalOpen] = useState(false);
  const [selectedStudentForOverride, setSelectedStudentForOverride] = useState(null);
  const [overrideStatus, setOverrideStatus] = useState('present');
  const [overrideReason, setOverrideReason] = useState('Face recognition missed student');
  const [overrideLoading, setOverrideLoading] = useState(false);

  // Email Reports State for Past Sessions
  const [sendingReports, setSendingReports] = useState(false);
  const [reportSendResult, setReportSendResult] = useState(null);

  useEffect(() => {
    apiRequest('/sessions/options')
      .then((opts) => {
        if (opts.subjects?.length) setSubjectOptions(opts.subjects);
        if (opts.sections?.length) setSectionOptions(opts.sections);
      })
      .catch((err) => console.error(err));
  }, []);

  const loadSessions = async () => {
    try {
      setLoading(true);
      let queryParams = [];
      if (subjectFilter) queryParams.push(`subject=${encodeURIComponent(subjectFilter)}`);
      if (sectionFilter) queryParams.push(`section=${encodeURIComponent(sectionFilter)}`);
      if (dateFilter) queryParams.push(`date=${encodeURIComponent(dateFilter)}`);

      const queryString = queryParams.length > 0 ? `?${queryParams.join('&')}` : '';
      const data = await apiRequest(`/sessions${queryString}`);
      setSessions(data);
    } catch (e) {
      console.error("Failed to fetch sessions:", e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadSessions();
  }, [subjectFilter, sectionFilter, dateFilter]);

  const handleSelectSession = async (sessionId) => {
    setLoading(true);
    setReportSendResult(null);
    try {
      const data = await apiRequest(`/sessions/${sessionId}`);
      setSelectedSession(data);
    } catch (e) {
      alert(`Failed to load session details: ${e.message}`);
    } finally {
      setLoading(false);
    }
  };

  const handleExportPDF = async (sessionId) => {
    try {
      const blob = await apiRequest(`/sessions/${sessionId}/export/pdf`);
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `session_${sessionId}_report.pdf`;
      document.body.appendChild(a);
      a.click();
      a.remove();
    } catch (e) {
      alert(`PDF Export failed: ${e.message}`);
    }
  };

  const handleExportCSV = async (sessionId) => {
    try {
      const blob = await apiRequest(`/sessions/${sessionId}/export/csv`);
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `session_${sessionId}_report.csv`;
      document.body.appendChild(a);
      a.click();
      a.remove();
    } catch (e) {
      alert(`CSV Export failed: ${e.message}`);
    }
  };

  // ---------------------------------------------------------------------------
  // Email Attendance & Behaviour Reports for a Past Session
  // ---------------------------------------------------------------------------
  const handleSendReports = async (sessionId) => {
    setSendingReports(true);
    setReportSendResult(null);
    try {
      const res = await apiRequest(`/sessions/${sessionId}/send-reports`, { method: 'POST' });
      setReportSendResult(res);
    } catch (e) {
      setReportSendResult({ error: e.message || 'Failed to send reports.' });
    } finally {
      setSendingReports(false);
    }
  };

  // ---------------------------------------------------------------------------
  // Attendance Override in Session Detail
  // ---------------------------------------------------------------------------
  const openOverrideModal = (st) => {
    setSelectedStudentForOverride(st);
    setOverrideStatus(st.status === 'present' ? 'absent' : 'present');
    setOverrideReason('Teacher manual correction');
    setOverrideModalOpen(true);
  };

  const handleSaveAttendanceOverride = async () => {
    if (!selectedStudentForOverride || !selectedSession) return;

    setOverrideLoading(true);
    try {
      await apiRequest('/attendance/override', {
        method: 'POST',
        body: JSON.stringify({
          student_id: selectedStudentForOverride.id,
          session_id: selectedSession.id,
          status: overrideStatus,
          reason: overrideReason
        })
      });

      // Reload selected session details & list
      await handleSelectSession(selectedSession.id);
      await loadSessions();
      setOverrideModalOpen(false);
    } catch (err) {
      alert(`Override failed: ${err.message}`);
    } finally {
      setOverrideLoading(false);
    }
  };

  // ---------------------------------------------------------------------------
  // Behaviour Override in Session Detail (Confirm / Dismiss)
  // ---------------------------------------------------------------------------
  const handleBehaviourOverride = async (eventId, action) => {
    if (!selectedSession) return;
    try {
      await apiRequest('/behaviour/override', {
        method: 'POST',
        body: JSON.stringify({
          event_id: eventId,
          action: action,
          reason: `Teacher ${action}ed alert in session details`
        })
      });

      await handleSelectSession(selectedSession.id);
      await loadSessions();
    } catch (err) {
      alert(`Alert update failed: ${err.message}`);
    }
  };

  // ---------------------------------------------------------------------------
  // Post-Class Pedagogical Teaching Analysis
  // ---------------------------------------------------------------------------
  const handleOpenTeachingAnalysis = async (sess) => {
    try {
      setLoading(true);
      const res = await apiRequest(`/sessions/${sess.id}/teaching-analysis`);
      setActiveAnalysisData(res);
      setTeachingModalOpen(true);
    } catch (err) {
      console.error("Failed to load teaching analysis:", err);
      if (selectedSession && selectedSession.id === sess.id && selectedSession.teaching_analysis) {
        setActiveAnalysisData(selectedSession.teaching_analysis);
        setTeachingModalOpen(true);
      } else {
        alert("Failed to load teaching analysis: " + err.message);
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-7xl mx-auto px-4 py-6 space-y-6">
      <div className="flex flex-col md:flex-row md:items-center justify-between border-b border-dark-border pb-4 gap-4">
        <div>
          <h2 className="font-display text-xl font-bold text-white tracking-tight flex items-center gap-2">
            <History className="w-5 h-5 text-brand-accent" />
            Classroom Session History & Reports
          </h2>
          <p className="text-xs text-dark-muted mt-0.5">
            Filter classroom sessions by subject, section, and date. View detailed audit logs and export PDF/CSV reports.
          </p>
        </div>

        <button
          onClick={loadSessions}
          className="self-start md:self-auto px-3 py-1.5 bg-dark-card border border-dark-border text-slate-300 hover:text-white rounded-xl text-xs flex items-center gap-1.5 transition-all"
        >
          <RefreshCw className="w-3.5 h-3.5" /> Refresh List
        </button>
      </div>

      {/* REPORT FILTERING BAR */}
      <div className="bg-dark-card border border-dark-border rounded-2xl p-4 shadow-xl space-y-3">
        <div className="flex items-center gap-2 text-xs font-mono uppercase text-slate-400 border-b border-dark-border/60 pb-2">
          <Filter className="w-4 h-4 text-brand-teal" />
          Filter Reports & Sessions
        </div>

        <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
          <div>
            <label className="block text-[11px] font-mono text-slate-400 mb-1">Filter by Subject</label>
            <select
              value={subjectFilter}
              onChange={(e) => setSubjectFilter(e.target.value)}
              className="w-full bg-dark-bg border border-dark-border rounded-xl px-3 py-2 text-xs text-white focus:outline-none focus:border-brand-teal"
            >
              <option value="">All Subjects</option>
              {subjectOptions.map((s, idx) => (
                <option key={idx} value={s}>{s}</option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-[11px] font-mono text-slate-400 mb-1">Filter by Section</label>
            <select
              value={sectionFilter}
              onChange={(e) => setSectionFilter(e.target.value)}
              className="w-full bg-dark-bg border border-dark-border rounded-xl px-3 py-2 text-xs text-white focus:outline-none focus:border-brand-teal"
            >
              <option value="">All Sections</option>
              {sectionOptions.map((sec, idx) => (
                <option key={idx} value={sec}>{sec}</option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-[11px] font-mono text-slate-400 mb-1">Filter by Date</label>
            <input
              type="date"
              value={dateFilter}
              onChange={(e) => setDateFilter(e.target.value)}
              className="w-full bg-dark-bg border border-dark-border rounded-xl px-3 py-2 text-xs text-white focus:outline-none focus:border-brand-teal"
            />
          </div>

          <div className="flex items-end">
            <button
              onClick={() => {
                setSubjectFilter('');
                setSectionFilter('');
                setDateFilter('');
              }}
              className="w-full py-2 px-3 bg-dark-bg hover:bg-dark-surface border border-dark-border text-slate-400 hover:text-white rounded-xl text-xs transition-all"
            >
              Reset Filters
            </button>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Sessions Table List (2 Spans) */}
        <div className="lg:col-span-2 bg-dark-card border border-dark-border rounded-2xl p-5 shadow-xl">
          <h3 className="font-display font-bold text-sm text-white mb-4 flex items-center justify-between">
            <span className="flex items-center gap-2">
              <Calendar className="w-4 h-4 text-brand-teal" />
              Recorded Classroom Sessions
            </span>
            <span className="text-xs font-mono text-slate-400">{sessions.length} Sessions Found</span>
          </h3>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs border-collapse">
              <thead>
                <tr className="border-b border-dark-border text-dark-muted font-mono uppercase tracking-wider">
                  <th className="py-2.5 px-3">Date & Time</th>
                  <th className="py-2.5 px-3">Subject / Section</th>
                  <th className="py-2.5 px-3">Attendance</th>
                  <th className="py-2.5 px-3">Attentiveness</th>
                  <th className="py-2.5 px-3">Alerts</th>
                  <th className="py-2.5 px-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-dark-border/60">
                {sessions.length === 0 ? (
                  <tr>
                    <td colSpan="6" className="text-center py-8 text-slate-500">
                      No matching classroom sessions found.
                    </td>
                  </tr>
                ) : (
                  sessions.map((sess) => (
                    <tr
                      key={sess.id}
                      onClick={() => handleSelectSession(sess.id)}
                      className={`hover:bg-dark-surface/80 cursor-pointer transition-colors ${
                        selectedSession && selectedSession.id === sess.id ? 'bg-dark-surface border-l-2 border-l-brand-accent' : ''
                      }`}
                    >
                      <td className="py-3 px-3 font-mono text-slate-300">
                        {sess.start_time ? new Date(sess.start_time).toLocaleString() : 'N/A'}
                      </td>
                      <td className="py-3 px-3">
                        <p className="font-semibold text-white">{sess.subject}</p>
                        <p className="text-[10px] text-dark-muted font-mono">{sess.section} • {sess.session_type}</p>
                      </td>
                      <td className="py-3 px-3 font-mono">
                        <span className="text-emerald-400 font-bold">{sess.attendance_percentage}%</span>
                        <span className="text-[10px] text-slate-500 ml-1">({sess.present_count}/{sess.total_enrolled})</span>
                      </td>
                      <td className="py-3 px-3 font-mono">
                        <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                          (sess.attentiveness_score ?? 80) >= 80 ? 'bg-emerald-950/60 text-emerald-400 border border-emerald-500/30' :
                          (sess.attentiveness_score ?? 80) >= 65 ? 'bg-teal-950/60 text-teal-400 border border-teal-500/30' :
                          'bg-amber-950/60 text-amber-400 border border-amber-500/30'
                        }`}>
                          {sess.attentiveness_score ?? sess.engagement_score ?? 85}% Focus
                        </span>
                      </td>
                      <td className="py-3 px-3 font-mono">
                        <span className={`px-2 py-0.5 rounded-full text-[10px] ${
                          sess.alert_count > 0 ? 'bg-amber-950/60 text-amber-400 border border-amber-500/30' : 'text-slate-400'
                        }`}>
                          {sess.alert_count} alerts
                        </span>
                      </td>
                      <td className="py-3 px-3 text-right">
                        <div className="flex items-center justify-end gap-1.5" onClick={(e) => e.stopPropagation()}>
                          <button
                            onClick={() => handleOpenTeachingAnalysis(sess)}
                            className="p-1.5 bg-indigo-950/70 text-indigo-300 hover:bg-indigo-900/80 rounded-lg text-[10px] font-mono flex items-center gap-1 border border-indigo-500/30 transition-colors"
                            title="Pedagogical Analysis & Teaching Tips"
                          >
                            <Brain className="w-3 h-3 text-indigo-400" /> Analysis
                          </button>
                          <button
                            onClick={() => handleExportPDF(sess.id)}
                            className="p-1.5 bg-brand-teal/20 text-brand-accent hover:bg-brand-teal/40 rounded-lg text-[10px] font-mono flex items-center gap-1 border border-brand-teal/40 transition-colors"
                            title="Export PDF Report"
                          >
                            <FileText className="w-3 h-3" /> PDF
                          </button>
                          <button
                            onClick={() => handleExportCSV(sess.id)}
                            className="p-1.5 bg-slate-800 text-slate-300 hover:bg-slate-700 rounded-lg text-[10px] font-mono flex items-center gap-1 border border-slate-700 transition-colors"
                            title="Export CSV Data"
                          >
                            <Download className="w-3 h-3" /> CSV
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>

        {/* Selected Session Details Drawer (1 Span) */}
        <div className="bg-dark-card border border-dark-border rounded-2xl p-5 shadow-xl">
          {selectedSession ? (
            <div className="space-y-4">
              <div className="flex items-center justify-between pb-3 border-b border-dark-border">
                <div>
                  <h3 className="font-display font-bold text-base text-white">{selectedSession.subject}</h3>
                  <p className="text-xs text-dark-muted font-mono">{selectedSession.section} • {selectedSession.session_type} • Teacher: {selectedSession.teacher_username}</p>
                </div>
                <button
                  onClick={() => setSelectedSession(null)}
                  className="p-1 text-slate-400 hover:text-white rounded-lg"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>

              {/* Action Export Downloads */}
              <div className="flex items-center gap-2">
                <button
                  onClick={() => handleExportPDF(selectedSession.id)}
                  className="flex-1 bg-brand-teal hover:bg-teal-600 text-white font-medium py-2 rounded-xl text-xs shadow-md flex items-center justify-center gap-1.5 transition-all"
                >
                  <FileText className="w-3.5 h-3.5" /> PDF Report
                </button>
                <button
                  onClick={() => handleExportCSV(selectedSession.id)}
                  className="bg-dark-bg hover:bg-dark-surface border border-dark-border text-slate-300 font-medium py-2 px-3 rounded-xl text-xs flex items-center justify-center gap-1.5 transition-all"
                >
                  <Download className="w-3.5 h-3.5" /> CSV
                </button>
              </div>

              {/* Email Attendance & Behaviour Reports */}
              <div className="space-y-2">
                <button
                  onClick={() => handleSendReports(selectedSession.id)}
                  disabled={sendingReports}
                  className="w-full bg-brand-accent/90 hover:bg-brand-accent text-white font-medium py-2 rounded-xl text-xs shadow-md flex items-center justify-center gap-1.5 transition-all disabled:opacity-50 cursor-pointer"
                >
                  {sendingReports ? (
                    <span className="w-3.5 h-3.5 border-2 border-white/20 border-t-white rounded-full animate-spin" />
                  ) : (
                    <Send className="w-3.5 h-3.5" />
                  )}
                  {sendingReports ? 'Sending Reports...' : 'Email Reports to Students & Parents'}
                </button>

                {reportSendResult && (
                  reportSendResult.error ? (
                    <p className="text-[11px] text-rose-400 font-mono px-1">{reportSendResult.error}</p>
                  ) : (
                    <div className="text-[11px] font-mono space-y-1 p-2.5 bg-dark-bg/80 border border-dark-border rounded-xl">
                      {reportSendResult.dry_run && (
                        <p className="text-amber-400 flex items-start gap-1.5">
                          <Mail className="w-3.5 h-3.5 shrink-0 mt-0.5" />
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

              {/* Teaching Analytics Spotlight */}
              <div className="p-3.5 bg-gradient-to-r from-indigo-950/80 via-dark-bg to-brand-teal/20 border border-indigo-500/40 rounded-xl space-y-2">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-1.5 font-sans font-bold text-slate-100 text-xs">
                    <Brain className="w-4 h-4 text-brand-teal" />
                    <span>Post-Class Pedagogical Feedback</span>
                  </div>
                  <span className="px-2 py-0.5 rounded-full text-[10px] font-mono font-bold bg-emerald-950/80 text-emerald-300 border border-emerald-500/30">
                    {selectedSession.teaching_analysis?.rating || 'Good Focus'}
                  </span>
                </div>

                <p className="text-[11px] font-sans text-slate-300 italic leading-snug">
                  "{selectedSession.teaching_analysis?.summary_verdict || 'Classroom attentiveness and pedagogical coaching processed for this lecture.'}"
                </p>

                <button
                  onClick={() => {
                    setActiveAnalysisData(selectedSession.teaching_analysis);
                    setTeachingModalOpen(true);
                  }}
                  className="w-full mt-1 py-2 px-3 bg-gradient-to-r from-brand-teal to-teal-600 hover:from-teal-500 hover:to-teal-600 text-white font-medium rounded-xl text-xs shadow-md transition-all flex items-center justify-center gap-1.5 cursor-pointer group"
                >
                  <Sparkles className="w-3.5 h-3.5 text-amber-300 group-hover:rotate-12 transition-transform" />
                  <span>View Attentiveness &amp; Teaching Plan</span>
                </button>
              </div>

              {/* Attendance Roster List with Edit Button */}
              <div className="space-y-2 pt-2">
                <h4 className="text-xs font-mono uppercase tracking-wider text-slate-400 flex items-center justify-between">
                  <span>Attendance Roster</span>
                  <span className="text-emerald-400 font-bold">{selectedSession.present_count} / {selectedSession.total_enrolled}</span>
                </h4>
                <div className="space-y-1.5 max-h-[160px] overflow-y-auto pr-1">
                  {selectedSession.roster?.map((st) => (
                    <div key={st.id} className="flex items-center justify-between p-2 rounded-lg bg-dark-bg/60 text-xs gap-2">
                      <div className="truncate">
                        <span className="font-semibold text-slate-200">{st.name}</span>
                        <span className="text-[10px] text-slate-400 font-mono ml-1">({st.usn})</span>
                      </div>
                      <div className="flex items-center gap-2 shrink-0">
                        <span className={`text-[10px] font-mono ${st.status === 'present' ? 'text-emerald-400' : 'text-slate-500'}`}>
                          {st.status.toUpperCase()}
                        </span>
                        <button
                          onClick={() => openOverrideModal(st)}
                          className="px-1.5 py-0.5 bg-brand-teal/20 text-brand-accent hover:bg-brand-teal/40 rounded text-[9px] font-mono"
                        >
                          Edit
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              {/* Behavior Events with Confirm/Dismiss */}
              <div className="space-y-2 pt-2 border-t border-dark-border">
                <h4 className="text-xs font-mono uppercase tracking-wider text-slate-400 flex items-center justify-between">
                  <span>Behaviour Alerts</span>
                  <span className="text-amber-400 font-bold">{selectedSession.alert_count}</span>
                </h4>
                <div className="space-y-1.5 max-h-[140px] overflow-y-auto pr-1">
                  {(!selectedSession.events || selectedSession.events.length === 0) ? (
                    <p className="text-[11px] text-slate-500 py-2 text-center">No behaviour flags in this session.</p>
                  ) : (
                    selectedSession.events.map((evt) => (
                      <div key={evt.id} className="p-2 rounded-lg bg-rose-950/30 border border-rose-500/20 text-xs space-y-1">
                        <div className="flex items-center justify-between">
                          <span className="font-semibold text-rose-300">{evt.student_name}</span>
                          <span className="text-[10px] font-mono text-slate-400">{evt.timestamp ? evt.timestamp.split('T')[1]?.substring(0,8) : ''}</span>
                        </div>
                        <div className="flex items-center justify-between pt-0.5">
                          <span className="text-[10px] font-mono text-amber-400 uppercase">{evt.event_type}</span>
                          {evt.status === 'dismissed' ? (
                            <span className="text-[9px] font-mono text-slate-500 italic">Dismissed</span>
                          ) : (
                            <div className="flex items-center gap-1">
                              <button
                                onClick={() => handleBehaviourOverride(evt.id, 'dismiss')}
                                className="px-1.5 py-0.5 bg-slate-800 text-slate-300 text-[9px] font-mono rounded"
                              >
                                Dismiss
                              </button>
                              <button
                                onClick={() => handleBehaviourOverride(evt.id, 'confirm')}
                                className="px-1.5 py-0.5 bg-emerald-600/40 text-emerald-300 text-[9px] font-mono rounded"
                              >
                                Confirm
                              </button>
                            </div>
                          )}
                        </div>
                      </div>
                    ))
                  )}
                </div>
              </div>

              {/* Audit Logs Trail */}
              {selectedSession.audit_logs && selectedSession.audit_logs.length > 0 && (
                <div className="space-y-2 pt-2 border-t border-dark-border">
                  <h4 className="text-xs font-mono uppercase tracking-wider text-slate-400">Teacher Audit Log</h4>
                  <div className="space-y-1 max-h-[120px] overflow-y-auto pr-1">
                    {selectedSession.audit_logs.map((log) => (
                      <div key={log.id} className="p-2 bg-dark-bg rounded-lg border border-dark-border text-[10px] font-mono">
                        <p className="text-slate-300">
                          <strong className="text-brand-accent">{log.teacher_username}</strong>: {log.action_type} on <strong>{log.student_name}</strong> ({log.previous_value} → {log.new_value})
                        </p>
                        {log.reason && <p className="text-slate-500 italic mt-0.5">"{log.reason}"</p>}
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          ) : (
            <div className="text-center py-16 text-xs text-slate-500">
              <FileText className="w-8 h-8 mx-auto mb-2 text-slate-600" />
              Click any session on the left to view detailed attendance, behaviour records, and audit logs.
            </div>
          )}
        </div>
      </div>

      {/* OVERRIDE MODAL FOR SESSIONS PAGE */}
      {overrideModalOpen && selectedStudentForOverride && (
        <div className="fixed inset-0 z-50 bg-black/75 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-dark-card border border-dark-border rounded-2xl p-6 max-w-md w-full shadow-2xl space-y-4 text-xs">
            <div className="flex items-center justify-between pb-3 border-b border-dark-border">
              <h3 className="font-display font-bold text-base text-white">Edit Past Session Attendance</h3>
              <button onClick={() => setOverrideModalOpen(false)} className="p-1 text-slate-400 hover:text-white rounded-lg">
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="space-y-3">
              <p className="text-slate-300">Student: <strong>{selectedStudentForOverride.name}</strong> ({selectedStudentForOverride.usn})</p>
              
              <div>
                <label className="block text-slate-400 mb-1 font-mono uppercase text-[10px]">New Status</label>
                <select
                  value={overrideStatus}
                  onChange={(e) => setOverrideStatus(e.target.value)}
                  className="w-full bg-dark-bg border border-dark-border rounded-xl p-2 text-white"
                >
                  <option value="present">Present</option>
                  <option value="absent">Absent</option>
                </select>
              </div>

              <div>
                <label className="block text-slate-400 mb-1 font-mono uppercase text-[10px]">Reason</label>
                <input
                  type="text"
                  value={overrideReason}
                  onChange={(e) => setOverrideReason(e.target.value)}
                  className="w-full bg-dark-bg border border-dark-border rounded-xl p-2 text-white"
                />
              </div>
            </div>

            <div className="flex items-center justify-end gap-2 pt-2">
              <button onClick={() => setOverrideModalOpen(false)} className="px-3 py-1.5 bg-dark-bg text-slate-300 rounded-xl">
                Cancel
              </button>
              <button
                onClick={handleSaveAttendanceOverride}
                disabled={overrideLoading}
                className="px-4 py-1.5 bg-brand-teal text-white rounded-xl shadow-md"
              >
                {overrideLoading ? 'Saving...' : 'Save Override'}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* TEACHING PEDAGOGICAL ANALYSIS & IMPROVEMENT MODAL */}
      <TeachingAnalyticsModal
        analysis={activeAnalysisData || selectedSession?.teaching_analysis}
        isOpen={teachingModalOpen}
        onClose={() => setTeachingModalOpen(false)}
      />
    </div>
  );
}

