import React, { useState } from 'react';
import {
  Brain,
  Sparkles,
  Clock,
  Users,
  Smartphone,
  Activity,
  CheckCircle2,
  AlertTriangle,
  Lightbulb,
  X,
  GraduationCap,
  Award,
  ChevronRight,
  Printer,
  Compass,
  ArrowUpRight,
  Layers,
  Zap,
  Check
} from 'lucide-react';

export default function TeachingAnalyticsModal({ analysis, isOpen, onClose }) {
  if (!isOpen || !analysis) return null;

  const [checkedItems, setCheckedItems] = useState({});
  const [activeCohortTab, setActiveCohortTab] = useState('distracted');

  const toggleCheck = (idx) => {
    setCheckedItems(prev => ({ ...prev, [idx]: !prev[idx] }));
  };

  const score = analysis.attentiveness_score ?? 85;
  const rating = analysis.rating || (score >= 80 ? 'Excellent' : score >= 70 ? 'Good Focus' : 'Moderate Attention');
  const ratingColor = analysis.rating_color || (score >= 80 ? 'emerald' : score >= 70 ? 'teal' : 'amber');

  const metrics = analysis.metrics || {
    attendance_pct: 100,
    phone_free_pct: 100,
    active_energy_pct: 100,
    alert_posture_pct: 95,
    present_count: 1,
    total_enrolled: 1,
    phone_alert_count: 0,
    drowsiness_count: 0,
    posture_alert_count: 0,
  };

  const cohorts = analysis.cohorts || {
    attentive_count: 0,
    distracted_count: 0,
    attentive_students: [],
    distracted_students: []
  };

  const adaptations = analysis.teaching_adaptations || [];
  const checklist = analysis.actionable_checklist || [];

  const handlePrint = () => {
    window.print();
  };

  return (
    <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur-md flex items-center justify-center p-3 sm:p-5 overflow-y-auto">
      <div className="bg-dark-card border border-dark-border/80 rounded-3xl max-w-4xl w-full my-auto shadow-2xl overflow-hidden flex flex-col max-h-[92vh]">
        {/* Top Header Banner */}
        <div className="relative px-6 py-5 bg-gradient-to-r from-slate-900 via-indigo-950/40 to-slate-900 border-b border-dark-border flex items-center justify-between">
          <div className="flex items-center gap-3.5">
            <div className="p-3 bg-brand-teal/20 text-brand-teal border border-brand-teal/30 rounded-2xl shadow-lg">
              <GraduationCap className="w-6 h-6" />
            </div>
            <div>
              <div className="flex items-center gap-2 flex-wrap">
                <span className="text-xs font-mono uppercase tracking-wider px-2 py-0.5 rounded-full bg-brand-teal/20 text-brand-teal border border-brand-teal/40 font-bold">
                  {analysis.subject || 'Classroom Lecture'}
                </span>
                <span className="text-xs font-mono text-slate-400">
                  {analysis.section || 'Section A'}
                </span>
                <span className="text-xs font-mono text-slate-500">•</span>
                <span className="text-xs font-mono text-slate-400 flex items-center gap-1">
                  <Clock className="w-3.5 h-3.5 text-slate-500" />
                  {analysis.duration_minutes || 45} mins
                </span>
              </div>
              <h2 className="font-display font-extrabold text-xl text-white tracking-tight mt-1 flex items-center gap-2">
                Teacher Pedagogical Analysis & Action Plan
                <Sparkles className="w-4 h-4 text-amber-400 animate-pulse" />
              </h2>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={handlePrint}
              className="hidden sm:flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-dark-bg border border-dark-border text-slate-300 hover:text-white text-xs font-mono transition-all"
              title="Print or Save PDF"
            >
              <Printer className="w-3.5 h-3.5" />
              Print
            </button>
            <button
              onClick={onClose}
              className="p-2 text-slate-400 hover:text-white hover:bg-dark-surface rounded-xl transition-all"
            >
              <X className="w-5 h-5" />
            </button>
          </div>
        </div>

        {/* Scrollable Content Body */}
        <div className="p-6 overflow-y-auto space-y-6 text-xs text-slate-300">
          
          {/* Section 1: Hero Score Card & Verdict */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {/* Attentiveness Gauge Card */}
            <div className="bg-dark-bg/90 border border-dark-border rounded-2xl p-5 flex flex-col justify-between items-center text-center relative overflow-hidden group hover:border-brand-teal/40 transition-all">
              <div className="absolute -top-12 -right-12 w-28 h-28 bg-brand-teal/10 rounded-full blur-2xl pointer-events-none" />
              
              <span className="text-[11px] font-mono uppercase tracking-wider text-slate-400 flex items-center gap-1.5">
                <Brain className="w-4 h-4 text-brand-teal" /> Class Attentiveness Score
              </span>

              <div className="my-3">
                <div className="text-5xl font-extrabold font-display text-white tracking-tight flex items-baseline justify-center">
                  {score}
                  <span className="text-xl text-brand-teal ml-1 font-mono">%</span>
                </div>
                <div className="mt-2 inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-emerald-950/60 text-emerald-400 border border-emerald-500/30">
                  <Award className="w-3.5 h-3.5" />
                  {rating}
                </div>
              </div>

              <div className="w-full bg-dark-surface/60 rounded-xl p-2 text-[11px] text-slate-400 font-mono flex items-center justify-between">
                <span>Room Engagement:</span>
                <span className="text-white font-bold">{metrics.present_count} / {metrics.total_enrolled} Students</span>
              </div>
            </div>

            {/* Verdict Summary & AI Coach Note */}
            <div className="md:col-span-2 bg-dark-bg/90 border border-dark-border rounded-2xl p-5 flex flex-col justify-between space-y-3">
              <div>
                <div className="flex items-center justify-between mb-2">
                  <span className="text-[11px] font-mono uppercase tracking-wider text-slate-400 flex items-center gap-1.5">
                    <Compass className="w-4 h-4 text-indigo-400" /> Room Verdict & Pedagogical Assessment
                  </span>
                  <span className="text-[10px] font-mono text-slate-500">Auto-Generated After Class</span>
                </div>

                <p className="text-sm font-medium text-slate-200 leading-relaxed bg-dark-surface/40 p-3 rounded-xl border border-dark-border/40">
                  "{analysis.summary_verdict || 'Students exhibited focused engagement during the lecture with active participation.'}"
                </p>
              </div>

              {/* AI Pedagogical Coach Callout */}
              {analysis.ai_enhanced_feedback ? (
                <div className="p-3.5 rounded-xl bg-gradient-to-r from-indigo-950/50 to-teal-950/40 border border-brand-teal/30 space-y-1">
                  <div className="flex items-center gap-1.5 text-brand-teal font-mono text-[11px] font-bold uppercase">
                    <Sparkles className="w-3.5 h-3.5 text-amber-400" />
                    AI Teaching Coach Recommendation
                  </div>
                  <p className="text-xs text-slate-200 leading-relaxed italic">
                    "{analysis.ai_enhanced_feedback}"
                  </p>
                </div>
              ) : (
                <div className="p-3 rounded-xl bg-dark-surface/40 border border-dark-border/50 text-[11px] text-slate-400 flex items-center gap-2">
                  <Zap className="w-4 h-4 text-amber-400 shrink-0" />
                  <span>Pro-tip: Connect Gemini API key in backend environment for real-time generative coaching nuances.</span>
                </div>
              )}
            </div>
          </div>

          {/* Section 2: Key Telemetry Pillars */}
          <div>
            <h3 className="text-xs font-mono uppercase tracking-wider text-slate-400 mb-3 flex items-center gap-2">
              <Layers className="w-4 h-4 text-brand-teal" />
              Classroom Attention Pillars Breakdown
            </h3>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              <div className="bg-dark-bg/60 border border-dark-border rounded-xl p-3 space-y-1 hover:border-emerald-500/40 transition-all">
                <div className="flex items-center justify-between text-slate-400">
                  <span className="text-[11px]">Attendance</span>
                  <Users className="w-3.5 h-3.5 text-emerald-400" />
                </div>
                <div className="text-xl font-bold font-display text-white">{metrics.attendance_pct}%</div>
                <p className="text-[10px] text-emerald-400 font-mono">{metrics.present_count} present in session</p>
              </div>

              <div className="bg-dark-bg/60 border border-dark-border rounded-xl p-3 space-y-1 hover:border-pink-500/40 transition-all">
                <div className="flex items-center justify-between text-slate-400">
                  <span className="text-[11px]">Phone-Free Focus</span>
                  <Smartphone className="w-3.5 h-3.5 text-pink-400" />
                </div>
                <div className="text-xl font-bold font-display text-white">{metrics.phone_free_pct}%</div>
                <p className="text-[10px] text-slate-400 font-mono">{metrics.phone_alert_count} phone alert(s)</p>
              </div>

              <div className="bg-dark-bg/60 border border-dark-border rounded-xl p-3 space-y-1 hover:border-amber-500/40 transition-all">
                <div className="flex items-center justify-between text-slate-400">
                  <span className="text-[11px]">Alert Energy / Wake</span>
                  <Activity className="w-3.5 h-3.5 text-amber-400" />
                </div>
                <div className="text-xl font-bold font-display text-white">{metrics.active_energy_pct}%</div>
                <p className="text-[10px] text-slate-400 font-mono">{metrics.drowsiness_count} drowsiness flag(s)</p>
              </div>

              <div className="bg-dark-bg/60 border border-dark-border rounded-xl p-3 space-y-1 hover:border-cyan-500/40 transition-all">
                <div className="flex items-center justify-between text-slate-400">
                  <span className="text-[11px]">Posture Alertness</span>
                  <ArrowUpRight className="w-3.5 h-3.5 text-cyan-400" />
                </div>
                <div className="text-xl font-bold font-display text-white">{metrics.alert_posture_pct}%</div>
                <p className="text-[10px] text-slate-400 font-mono">{metrics.posture_alert_count} slump/lean flag(s)</p>
              </div>
            </div>
          </div>

          {/* Section 3: Timeline & Attention Flow Narrative */}
          {analysis.timeline_insight && (
            <div className="p-4 bg-gradient-to-r from-slate-900 to-indigo-950/30 border border-dark-border rounded-2xl space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-[11px] font-mono uppercase tracking-wider text-indigo-400 flex items-center gap-1.5 font-bold">
                  <Clock className="w-4 h-4" /> Attention Arc & Timeline Insight
                </span>
                <span className="text-[10px] font-mono text-slate-400">Session Duration: {analysis.duration_minutes}m</span>
              </div>
              <p className="text-xs text-slate-200 leading-relaxed">
                {analysis.timeline_insight}
              </p>
              
              {/* Micro visual timeline */}
              <div className="pt-2">
                <div className="grid grid-cols-3 gap-2 text-center text-[10px] font-mono">
                  <div className="p-1.5 rounded-lg bg-emerald-950/40 border border-emerald-500/20 text-emerald-300">
                    0-15m: Introduction (Peak Attention)
                  </div>
                  <div className="p-1.5 rounded-lg bg-amber-950/40 border border-amber-500/20 text-amber-300">
                    15-35m: Core Deep Dive (Attention Dip)
                  </div>
                  <div className="p-1.5 rounded-lg bg-indigo-950/40 border border-indigo-500/20 text-indigo-300">
                    35-45m+: Summary & Close
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* Section 4: Student Engagement Cohorts */}
          <div className="bg-dark-bg/80 border border-dark-border rounded-2xl p-4 space-y-3">
            <div className="flex items-center justify-between border-b border-dark-border/60 pb-2">
              <div className="flex items-center gap-2">
                <Users className="w-4 h-4 text-brand-teal" />
                <span className="text-xs font-mono uppercase tracking-wider font-bold text-white">Student Attention Cohorts</span>
              </div>
              <div className="flex items-center gap-1">
                <button
                  onClick={() => setActiveCohortTab('distracted')}
                  className={`px-2.5 py-1 rounded-lg text-[11px] font-mono transition-all ${
                    activeCohortTab === 'distracted'
                      ? 'bg-rose-950/80 text-rose-300 border border-rose-500/30'
                      : 'text-slate-400 hover:text-white'
                  }`}
                >
                  Needs Focus Support ({cohorts.distracted_students?.length || 0})
                </button>
                <button
                  onClick={() => setActiveCohortTab('attentive')}
                  className={`px-2.5 py-1 rounded-lg text-[11px] font-mono transition-all ${
                    activeCohortTab === 'attentive'
                      ? 'bg-emerald-950/80 text-emerald-300 border border-emerald-500/30'
                      : 'text-slate-400 hover:text-white'
                  }`}
                >
                  Highly Attentive ({cohorts.attentive_students?.length || 0})
                </button>
              </div>
            </div>

            {activeCohortTab === 'distracted' ? (
              <div>
                {(!cohorts.distracted_students || cohorts.distracted_students.length === 0) ? (
                  <div className="py-4 text-center text-slate-500 text-xs">
                    🎉 Outstanding! No students flagged for prolonged inattention or phone usage.
                  </div>
                ) : (
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                    {cohorts.distracted_students.map((st, idx) => (
                      <div key={idx} className="p-2.5 rounded-xl bg-dark-surface/60 border border-rose-500/20 flex items-center justify-between">
                        <div>
                          <p className="font-semibold text-slate-200 text-xs">{st.name}</p>
                          <div className="flex items-center gap-1 mt-0.5 flex-wrap">
                            {st.distractions?.map((d, dIdx) => (
                              <span key={dIdx} className="px-1.5 py-0.5 bg-rose-950/80 text-rose-400 rounded text-[9px] font-mono border border-rose-500/30">
                                {d}
                              </span>
                            ))}
                          </div>
                        </div>
                        <span className="text-[10px] font-mono text-amber-400 px-2 py-0.5 bg-amber-950/40 rounded border border-amber-500/20">
                          {st.flag_count} alert(s)
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            ) : (
              <div>
                {(!cohorts.attentive_students || cohorts.attentive_students.length === 0) ? (
                  <div className="py-4 text-center text-slate-500 text-xs">
                    No attending student records found.
                  </div>
                ) : (
                  <div className="flex flex-wrap gap-2">
                    {cohorts.attentive_students.map((st, idx) => (
                      <div key={idx} className="px-3 py-1.5 rounded-xl bg-dark-surface/60 border border-emerald-500/20 flex items-center gap-2">
                        <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
                        <span className="font-medium text-slate-200 text-xs">{st.name}</span>
                        {st.usn && <span className="text-[10px] font-mono text-slate-500">({st.usn})</span>}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>

          {/* Section 5: Concrete Actionable Teaching Adaptations (What to Adapt & Improve) */}
          <div className="space-y-3">
            <div className="flex items-center gap-2">
              <Lightbulb className="w-4 h-4 text-amber-400" />
              <h3 className="text-xs font-mono uppercase tracking-wider font-bold text-white">
                What the Teacher Can Adapt &amp; Improve in Next Class
              </h3>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
              {adaptations.map((item, idx) => (
                <div
                  key={idx}
                  className="bg-dark-bg/90 border border-dark-border hover:border-brand-teal/40 rounded-2xl p-4 space-y-2.5 transition-all flex flex-col justify-between"
                >
                  <div className="space-y-1.5">
                    <div className="flex items-center justify-between">
                      <span className="font-bold text-slate-200 text-xs flex items-center gap-1.5">
                        <span className="w-2 h-2 rounded-full bg-brand-teal" />
                        {item.category}
                      </span>
                    </div>

                    <div className="p-2 rounded-lg bg-dark-surface/40 border border-dark-border/40 text-[11px] text-slate-400">
                      <strong className="text-slate-300">Observed: </strong> {item.finding}
                    </div>

                    <p className="text-xs text-slate-200 leading-relaxed font-sans pt-0.5">
                      <strong className="text-brand-teal font-mono uppercase text-[10px] block mb-1">
                        Pedagogical Adaptation:
                      </strong>
                      {item.recommendation}
                    </p>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Section 6: Actionable Teacher Preparation Checklist */}
          {checklist.length > 0 && (
            <div className="bg-gradient-to-r from-slate-900 via-dark-card to-slate-900 border border-dark-border rounded-2xl p-4 space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-mono uppercase tracking-wider font-bold text-white flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                  Next Class Action Checklist for Professor {analysis.teacher_username || 'Teacher'}
                </span>
                <span className="text-[10px] font-mono text-slate-400">Click to check off</span>
              </div>

              <div className="space-y-2">
                {checklist.map((item, idx) => {
                  const isChecked = !!checkedItems[idx];
                  return (
                    <button
                      key={idx}
                      onClick={() => toggleCheck(idx)}
                      className={`w-full text-left p-3 rounded-xl border transition-all flex items-start gap-3 ${
                        isChecked
                          ? 'bg-emerald-950/30 border-emerald-500/30 text-emerald-300'
                          : 'bg-dark-bg/60 border-dark-border/60 text-slate-300 hover:border-slate-500'
                      }`}
                    >
                      <div className={`mt-0.5 w-4 h-4 rounded border flex items-center justify-center shrink-0 ${
                        isChecked ? 'bg-emerald-500 border-emerald-500 text-black' : 'border-slate-500 bg-dark-bg'
                      }`}>
                        {isChecked && <Check className="w-3 h-3 stroke-[3]" />}
                      </div>
                      <span className={`text-xs ${isChecked ? 'line-through text-slate-400' : ''}`}>
                        {item}
                      </span>
                    </button>
                  );
                })}
              </div>
            </div>
          )}

        </div>

        {/* Modal Footer Controls */}
        <div className="p-4 bg-dark-bg/95 border-t border-dark-border flex items-center justify-between">
          <span className="text-[11px] font-mono text-slate-500">
            Analytics generated on {analysis.generated_at || 'Just now'}
          </span>
          <div className="flex items-center gap-2">
            <button
              onClick={handlePrint}
              className="px-4 py-2 rounded-xl bg-dark-surface border border-dark-border text-slate-300 hover:text-white text-xs font-medium transition-all"
            >
              Export / Print
            </button>
            <button
              onClick={onClose}
              className="px-5 py-2 rounded-xl bg-brand-teal hover:bg-teal-600 text-white font-medium text-xs shadow-lg glow-teal transition-all"
            >
              Close Feedback
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
