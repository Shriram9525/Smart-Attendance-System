import React, { useState, useEffect } from 'react';
import EnrollmentPage from './EnrollmentPage';
import { ShieldCheck, Users, GraduationCap, Video, Activity } from 'lucide-react';
import { apiRequest } from '../api/client';

export default function AdminPage({ selectedCameraId }) {
  const [stats, setStats] = useState({ totalStudents: 0, totalSessions: 0 });

  useEffect(() => {
    async function loadAdminStats() {
      try {
        const students = await apiRequest('/students');
        const sessions = await apiRequest('/sessions');
        setStats({
          totalStudents: students.length,
          totalSessions: sessions.length
        });
      } catch (e) {
        console.error("Error loading admin stats:", e);
      }
    }
    loadAdminStats();
  }, []);

  return (
    <div className="space-y-6">
      {/* Admin Header Banner */}
      <div className="max-w-7xl mx-auto px-4 pt-6">
        <div className="bg-dark-card border border-dark-border rounded-2xl p-6 shadow-xl flex flex-col md:flex-row items-center justify-between gap-4">
          <div className="flex items-center gap-4">
            <div className="w-12 h-12 rounded-2xl bg-amber-500/20 border border-amber-500/30 flex items-center justify-center text-amber-400">
              <ShieldCheck className="w-6 h-6" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="font-display text-xl font-bold text-white tracking-tight">Admin Management Console</h1>
                <span className="text-xs font-mono font-medium px-2.5 py-0.5 rounded-full bg-amber-500/20 text-amber-400 border border-amber-500/30">
                  SYSTEM ADMIN ACCESS
                </span>
              </div>
              <p className="text-xs text-dark-muted font-mono mt-0.5">
                Manage student database roster, enroll face embeddings, and oversee system sessions.
              </p>
            </div>
          </div>

          <div className="flex items-center gap-4 font-mono text-xs">
            <div className="bg-dark-bg/80 border border-dark-border/60 px-4 py-2 rounded-xl">
              <span className="text-slate-400">Enrolled Students: </span>
              <span className="font-bold text-amber-400">{stats.totalStudents}</span>
            </div>
            <div className="bg-dark-bg/80 border border-dark-border/60 px-4 py-2 rounded-xl">
              <span className="text-slate-400">Class Sessions: </span>
              <span className="font-bold text-brand-teal">{stats.totalSessions}</span>
            </div>
          </div>
        </div>
      </div>

      {/* Embedded Student Enrollment & Roster Management */}
      <EnrollmentPage selectedCameraId={selectedCameraId} />
    </div>
  );
}
