import React, { useEffect, useRef, useState } from 'react';
import { UserPlus, Trash2, Camera, Upload, CheckCircle2, AlertCircle, Users, RefreshCw, KeyRound, X, Mail, Save } from 'lucide-react';
import { apiRequest } from '../api/client';
import PasswordInput, { checkPasswordCriteria } from '../components/PasswordInput';

export default function EnrollmentPage({ selectedCameraId }) {
  const [students, setStudents] = useState([]);
  const [name, setName] = useState('');
  const [usn, setUsn] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [studentEmail, setStudentEmail] = useState('');
  const [parentEmail, setParentEmail] = useState('');
  const [photoFile, setPhotoFile] = useState(null);
  const [photoPreview, setPhotoPreview] = useState(null);
  const [captureMode, setCaptureMode] = useState('upload'); // 'upload' | 'camera'
  
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState(null);

  // Admin Reset Password Modal State
  const [resetModalOpen, setResetModalOpen] = useState(false);
  const [resetStudent, setResetStudent] = useState(null);
  const [resetPassword, setResetPassword] = useState('');
  const [resetConfirmPassword, setResetConfirmPassword] = useState('');
  const [resetLoading, setResetLoading] = useState(false);
  const [resetError, setResetError] = useState('');

  // Edit Contact Emails Modal State
  const [contactModalOpen, setContactModalOpen] = useState(false);
  const [contactStudent, setContactStudent] = useState(null);
  const [contactStudentEmail, setContactStudentEmail] = useState('');
  const [contactParentEmail, setContactParentEmail] = useState('');
  const [contactLoading, setContactLoading] = useState(false);
  const [contactError, setContactError] = useState('');

  const videoRef = useRef(null);

  const loadStudents = async () => {
    try {
      const data = await apiRequest('/students');
      setStudents(data);
    } catch (e) {
      console.error("Failed to load students:", e);
    }
  };

  useEffect(() => {
    loadStudents();
  }, []);

  // WebCam setup for photo capture
  useEffect(() => {
    let stream = null;
    if (captureMode === 'camera') {
      async function startCam() {
        try {
          stream = await navigator.mediaDevices.getUserMedia({
            video: selectedCameraId
              ? { deviceId: { exact: selectedCameraId } }
              : true,
          });
          if (videoRef.current) {
            videoRef.current.srcObject = stream;
            videoRef.current.play();
          }
        } catch (e) {
          console.error("Camera access failed:", e);
        }
      }
      startCam();
    }

    return () => {
      if (stream) stream.getTracks().forEach((t) => t.stop());
    };
  }, [captureMode, selectedCameraId]);

  const handleFileChange = (e) => {
    const file = e.target.files[0];
    if (file) {
      setPhotoFile(file);
      const reader = new FileReader();
      reader.onloadend = () => setPhotoPreview(reader.result);
      reader.readAsDataURL(file);
    }
  };

  const handleCaptureSnapshot = () => {
    if (videoRef.current) {
      const video = videoRef.current;
      const canvas = document.createElement('canvas');
      canvas.width = video.videoWidth || 640;
      canvas.height = video.videoHeight || 480;
      const ctx = canvas.getContext('2d');
      ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
      const dataUrl = canvas.toDataURL('image/jpeg', 0.9);
      setPhotoPreview(dataUrl);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setMessage(null);

    if (!name || !usn) {
      setMessage({ type: 'error', text: 'Name and USN are required fields.' });
      return;
    }

    if (password) {
      const { isValid } = checkPasswordCriteria(password);
      if (!isValid) {
        setMessage({ type: 'error', text: 'Password must satisfy all policy requirements.' });
        return;
      }
      if (password !== confirmPassword) {
        setMessage({ type: 'error', text: 'Passwords do not match.' });
        return;
      }
    }

    if (!photoFile && !photoPreview) {
      setMessage({ type: 'error', text: 'Please upload or capture a frontal face photo.' });
      return;
    }

    if (studentEmail && !studentEmail.includes('@')) {
      setMessage({ type: 'error', text: 'Please enter a valid student email address.' });
      return;
    }
    if (parentEmail && !parentEmail.includes('@')) {
      setMessage({ type: 'error', text: 'Please enter a valid parent/guardian email address.' });
      return;
    }

    setLoading(true);

    try {
      const formData = new FormData();
      formData.append('name', name);
      formData.append('usn', usn);
      if (password) {
        formData.append('password', password);
      }
      if (studentEmail) formData.append('student_email', studentEmail.trim());
      if (parentEmail) formData.append('parent_email', parentEmail.trim());

      if (photoFile) {
        formData.append('photo', photoFile);
      } else if (photoPreview) {
        formData.append('photo_base64', photoPreview);
      }

      const res = await apiRequest('/students/enroll', {
        method: 'POST',
        body: formData,
      });

      setMessage({ type: 'success', text: `Student '${res.student.name}' successfully enrolled!` });
      setName('');
      setUsn('');
      setPassword('');
      setConfirmPassword('');
      setStudentEmail('');
      setParentEmail('');
      setPhotoFile(null);
      setPhotoPreview(null);
      loadStudents();
    } catch (err) {
      setMessage({ type: 'error', text: err.message || 'Enrollment failed.' });
    } finally {
      setLoading(false);
    }
  };

  const handleDelete = async (studentId, studentName) => {
    if (!window.confirm(`Are you sure you want to delete ${studentName}?`)) return;

    try {
      await apiRequest(`/students/${studentId}`, { method: 'DELETE' });
      loadStudents();
    } catch (e) {
      alert(`Failed to delete student: ${e.message}`);
    }
  };

  const openContactModal = (st) => {
    setContactStudent(st);
    setContactStudentEmail(st.student_email || '');
    setContactParentEmail(st.parent_email || '');
    setContactError('');
    setContactModalOpen(true);
  };

  const handleSaveContact = async (e) => {
    e.preventDefault();
    setContactError('');

    if (contactStudentEmail && !contactStudentEmail.includes('@')) {
      setContactError('Please enter a valid student email address.');
      return;
    }
    if (contactParentEmail && !contactParentEmail.includes('@')) {
      setContactError('Please enter a valid parent/guardian email address.');
      return;
    }

    setContactLoading(true);
    try {
      await apiRequest(`/students/${contactStudent.id}/contact`, {
        method: 'PUT',
        body: JSON.stringify({
          student_email: contactStudentEmail.trim(),
          parent_email: contactParentEmail.trim()
        })
      });
      setContactModalOpen(false);
      loadStudents();
    } catch (err) {
      setContactError(err.message || 'Failed to update contact details.');
    } finally {
      setContactLoading(false);
    }
  };

  const openResetModal = (st) => {
    setResetStudent(st);
    setResetPassword('');
    setResetConfirmPassword('');
    setResetError('');
    setResetModalOpen(true);
  };

  const handleAdminResetPassword = async (e) => {
    e.preventDefault();
    setResetError('');

    const { isValid } = checkPasswordCriteria(resetPassword);
    if (!isValid) {
      setResetError('Password must satisfy all policy requirements.');
      return;
    }
    if (resetPassword !== resetConfirmPassword) {
      setResetError('Passwords do not match.');
      return;
    }

    setResetLoading(true);
    try {
      await apiRequest('/admin/reset-password', {
        method: 'POST',
        body: JSON.stringify({
          target_type: 'student',
          target_id: resetStudent.id,
          new_password: resetPassword
        })
      });
      alert(`Password for student '${resetStudent.name}' updated successfully!`);
      setResetModalOpen(false);
    } catch (err) {
      setResetError(err.message || 'Password reset failed.');
    } finally {
      setResetLoading(false);
    }
  };

  return (
    <div className="max-w-7xl mx-auto px-4 py-6 space-y-6">
      <div className="flex items-center justify-between border-b border-dark-border pb-4">
        <div>
          <h2 className="font-display text-xl font-bold text-white tracking-tight flex items-center gap-2">
            <UserPlus className="w-5 h-5 text-brand-accent" />
            Student Face Enrollment
          </h2>
          <p className="text-xs text-dark-muted mt-0.5">
            Register students into the SFace embedding database for real-time recognition.
          </p>
        </div>
        <button
          onClick={loadStudents}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-dark-card border border-dark-border text-xs text-slate-300 hover:text-white transition-colors cursor-pointer"
        >
          <RefreshCw className="w-3.5 h-3.5" /> Reload Roster
        </button>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left Column: Enrollment Form (1 Span) */}
        <div className="bg-dark-card border border-dark-border rounded-2xl p-5 shadow-xl h-fit">
          <h3 className="font-display font-bold text-sm text-white mb-4 flex items-center gap-2">
            <UserPlus className="w-4 h-4 text-brand-teal" />
            New Student Form
          </h3>

          {message && (
            <div
              className={`mb-4 p-3 rounded-xl text-xs flex items-center gap-2 border font-mono ${
                message.type === 'success'
                  ? 'bg-emerald-950/60 border-emerald-500/30 text-emerald-300'
                  : 'bg-rose-950/60 border-rose-500/30 text-rose-300'
              }`}
            >
              {message.type === 'success' ? (
                <CheckCircle2 className="w-4 h-4 shrink-0" />
              ) : (
                <AlertCircle className="w-4 h-4 shrink-0" />
              )}
              <span>{message.text}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-xs font-mono text-slate-300 mb-1 font-semibold">Student Full Name *</label>
              <input
                type="text"
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="e.g. Jane Doe"
                className="w-full bg-dark-bg border border-dark-border rounded-xl px-3 py-2 text-xs text-white placeholder-slate-500 focus:outline-none focus:border-brand-accent font-mono"
              />
            </div>

            <div>
              <label className="block text-xs font-mono text-slate-300 mb-1 font-semibold">USN / Student Roll ID *</label>
              <input
                type="text"
                required
                value={usn}
                onChange={(e) => setUsn(e.target.value)}
                placeholder="e.g. 1MS21CS001"
                className="w-full bg-dark-bg border border-dark-border rounded-xl px-3 py-2 text-xs text-white placeholder-slate-500 focus:outline-none focus:border-brand-accent font-mono"
              />
            </div>

            {/* Custom Student Password Input */}
            <div className="pt-1 border-t border-dark-border/40">
              <p className="text-[11px] font-mono text-slate-400 mb-2">
                Optional: Custom Password (Defaults to <code className="text-brand-accent">Student@12345</code> if blank)
              </p>
              <PasswordInput
                password={password}
                setPassword={setPassword}
                confirmPassword={confirmPassword}
                setConfirmPassword={setConfirmPassword}
                showConfirm={password.length > 0}
                label="Student Login Password"
                placeholder="Leave blank for default (Student@12345)"
                required={false}
              />
            </div>

            {/* Student & Parent Email for Attendance/Behaviour Report Delivery */}
            <div className="pt-1 border-t border-dark-border/40 space-y-3">
              <p className="text-[11px] font-mono text-slate-400 flex items-center gap-1.5">
                <Mail className="w-3.5 h-3.5 text-brand-teal" />
                Optional: Report Delivery Emails
              </p>
              <div>
                <label className="block text-xs font-mono text-slate-300 mb-1 font-semibold">Student Email</label>
                <input
                  type="email"
                  value={studentEmail}
                  onChange={(e) => setStudentEmail(e.target.value)}
                  placeholder="student@example.com"
                  className="w-full bg-dark-bg border border-dark-border rounded-xl px-3 py-2 text-xs text-white placeholder-slate-500 focus:outline-none focus:border-brand-accent font-mono"
                />
              </div>
              <div>
                <label className="block text-xs font-mono text-slate-300 mb-1 font-semibold">Parent / Guardian Email</label>
                <input
                  type="email"
                  value={parentEmail}
                  onChange={(e) => setParentEmail(e.target.value)}
                  placeholder="parent@example.com"
                  className="w-full bg-dark-bg border border-dark-border rounded-xl px-3 py-2 text-xs text-white placeholder-slate-500 focus:outline-none focus:border-brand-accent font-mono"
                />
              </div>
              <p className="text-[10px] text-slate-500 font-sans leading-snug">
                Used to automatically email attendance &amp; behaviour reports to the student and their parent/guardian after a class ends.
              </p>
            </div>

            {/* Photo Capture Mode Switch */}
            <div>
              <label className="block text-xs font-mono text-slate-300 mb-1.5 font-semibold">Frontal Face Photo *</label>
              <div className="grid grid-cols-2 gap-2 mb-3">
                <button
                  type="button"
                  onClick={() => setCaptureMode('upload')}
                  className={`py-1.5 px-3 rounded-lg text-xs font-medium flex items-center justify-center gap-1.5 border transition-all cursor-pointer ${
                    captureMode === 'upload'
                      ? 'bg-brand-teal text-white border-brand-teal'
                      : 'bg-dark-bg text-slate-400 border-dark-border hover:text-white'
                  }`}
                >
                  <Upload className="w-3.5 h-3.5" /> Upload File
                </button>
                <button
                  type="button"
                  onClick={() => setCaptureMode('camera')}
                  className={`py-1.5 px-3 rounded-lg text-xs font-medium flex items-center justify-center gap-1.5 border transition-all cursor-pointer ${
                    captureMode === 'camera'
                      ? 'bg-brand-teal text-white border-brand-teal'
                      : 'bg-dark-bg text-slate-400 border-dark-border hover:text-white'
                  }`}
                >
                  <Camera className="w-3.5 h-3.5" /> Live Camera
                </button>
              </div>

              {captureMode === 'upload' ? (
                <div>
                  <input
                    type="file"
                    accept="image/*"
                    onChange={handleFileChange}
                    className="w-full text-xs text-slate-400 file:mr-3 file:py-2 file:px-4 file:rounded-xl file:border-0 file:text-xs file:font-semibold file:bg-dark-bg file:text-brand-accent hover:file:bg-dark-surface cursor-pointer"
                  />
                </div>
              ) : (
                <div className="space-y-2">
                  <div className="relative aspect-video rounded-xl bg-black overflow-hidden border border-dark-border">
                    <video ref={videoRef} className="w-full h-full object-cover" muted />
                  </div>
                  <button
                    type="button"
                    onClick={handleCaptureSnapshot}
                    className="w-full py-1.5 bg-dark-bg border border-dark-border text-slate-200 hover:text-white rounded-xl text-xs flex items-center justify-center gap-1.5 cursor-pointer"
                  >
                    <Camera className="w-3.5 h-3.5 text-brand-teal" /> Capture Snapshot
                  </button>
                </div>
              )}

              {photoPreview && (
                <div className="mt-3 p-2 bg-dark-bg rounded-xl border border-dark-border flex items-center gap-3">
                  <img src={photoPreview} alt="Preview" className="w-12 h-12 rounded-lg object-cover" />
                  <span className="text-[11px] text-emerald-400 font-mono flex items-center gap-1">
                    <CheckCircle2 className="w-3.5 h-3.5" /> Photo Ready
                  </span>
                </div>
              )}
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full bg-brand-teal hover:bg-teal-600 text-white font-medium py-2.5 rounded-xl text-xs shadow-lg glow-teal transition-all flex items-center justify-center gap-2 cursor-pointer disabled:opacity-50"
            >
              {loading ? (
                <span className="w-4 h-4 border-2 border-white/20 border-t-white rounded-full animate-spin" />
              ) : (
                <>
                  <UserPlus className="w-4 h-4" /> Enroll Student into SFace Database
                </>
              )}
            </button>
          </form>
        </div>

        {/* Right Column: Enrolled Students List (2 Spans) */}
        <div className="lg:col-span-2 bg-dark-card border border-dark-border rounded-2xl p-5 shadow-xl flex flex-col">
          <div className="flex items-center justify-between mb-4 pb-2 border-b border-dark-border">
            <h3 className="font-display font-bold text-sm text-white flex items-center gap-2">
              <Users className="w-4 h-4 text-brand-accent" />
              Enrolled Roster Database
            </h3>
            <span className="text-xs font-mono text-dark-muted">{students.length} Total Students</span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 overflow-y-auto max-h-[520px] pr-1">
            {students.length === 0 ? (
              <p className="col-span-2 text-xs text-slate-500 text-center py-12">
                No enrolled students found. Use the form on the left to add students.
              </p>
            ) : (
              students.map((student) => (
                <div
                  key={student.id}
                  className="flex items-center justify-between p-3 rounded-xl bg-dark-bg/80 border border-dark-border/80 hover:border-brand-teal/40 transition-colors"
                >
                  <div className="flex items-center gap-3">
                    <div className="w-12 h-12 rounded-xl bg-dark-surface border border-dark-border overflow-hidden shrink-0">
                      {student.photo_path ? (
                        <img src={student.photo_path} alt={student.name} className="w-full h-full object-cover" />
                      ) : (
                        <Users className="w-6 h-6 m-3 text-slate-500" />
                      )}
                    </div>
                    <div>
                      <h4 className="font-semibold text-xs text-white">{student.name}</h4>
                      <p className="font-mono text-[11px] text-brand-accent mt-0.5">{student.usn}</p>
                      <p className="text-[10px] text-slate-500 font-mono mt-0.5">
                        Enrolled: {student.created_at ? new Date(student.created_at).toLocaleDateString() : 'N/A'}
                      </p>
                      <p className={`text-[10px] font-mono mt-0.5 flex items-center gap-1 ${(student.student_email || student.parent_email) ? 'text-emerald-400' : 'text-slate-500'}`}>
                        <Mail className="w-3 h-3" />
                        {student.student_email || student.parent_email
                          ? `${[student.student_email && 'Student', student.parent_email && 'Parent'].filter(Boolean).join(' + ')} email on file`
                          : 'No report emails on file'}
                      </p>
                    </div>
                  </div>

                  <div className="flex items-center gap-1">
                    <button
                      onClick={() => openContactModal(student)}
                      className="p-2 text-slate-400 hover:text-brand-teal hover:bg-teal-950/30 rounded-lg transition-colors cursor-pointer"
                      title="Edit Report Delivery Emails"
                    >
                      <Mail className="w-4 h-4" />
                    </button>
                    <button
                      onClick={() => openResetModal(student)}
                      className="p-2 text-slate-400 hover:text-amber-400 hover:bg-amber-950/30 rounded-lg transition-colors cursor-pointer"
                      title="Reset Student Password"
                    >
                      <KeyRound className="w-4 h-4" />
                    </button>
                    <button
                      onClick={() => handleDelete(student.id, student.name)}
                      className="p-2 text-slate-400 hover:text-rose-400 hover:bg-rose-950/30 rounded-lg transition-colors cursor-pointer"
                      title="Delete Student"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      </div>

      {/* Edit Report Delivery Emails Modal */}
      {contactModalOpen && contactStudent && (
        <div className="fixed inset-0 z-50 bg-black/75 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-dark-card border border-dark-border rounded-2xl p-6 max-w-md w-full shadow-2xl space-y-4">
            <div className="flex items-center justify-between pb-3 border-b border-dark-border">
              <h3 className="font-display font-bold text-sm text-white flex items-center gap-2">
                <Mail className="w-4 h-4 text-brand-teal" />
                Report Emails: {contactStudent.name} ({contactStudent.usn})
              </h3>
              <button onClick={() => setContactModalOpen(false)} className="p-1 text-slate-400 hover:text-white rounded-lg">
                <X className="w-4 h-4" />
              </button>
            </div>

            {contactError && (
              <div className="p-3 bg-rose-950/60 border border-rose-500/30 text-rose-300 rounded-xl text-xs flex items-center gap-2 font-mono">
                <AlertCircle className="w-4 h-4 shrink-0 text-rose-400" />
                <span>{contactError}</span>
              </div>
            )}

            <form onSubmit={handleSaveContact} className="space-y-4">
              <div>
                <label className="block text-xs font-mono text-slate-300 mb-1 font-semibold">Student Email</label>
                <input
                  type="email"
                  value={contactStudentEmail}
                  onChange={(e) => setContactStudentEmail(e.target.value)}
                  placeholder="student@example.com"
                  className="w-full bg-dark-bg border border-dark-border rounded-xl px-3 py-2 text-xs text-white placeholder-slate-500 focus:outline-none focus:border-brand-accent font-mono"
                />
              </div>
              <div>
                <label className="block text-xs font-mono text-slate-300 mb-1 font-semibold">Parent / Guardian Email</label>
                <input
                  type="email"
                  value={contactParentEmail}
                  onChange={(e) => setContactParentEmail(e.target.value)}
                  placeholder="parent@example.com"
                  className="w-full bg-dark-bg border border-dark-border rounded-xl px-3 py-2 text-xs text-white placeholder-slate-500 focus:outline-none focus:border-brand-accent font-mono"
                />
              </div>

              <div className="flex justify-end gap-3 pt-2">
                <button
                  type="button"
                  onClick={() => setContactModalOpen(false)}
                  className="px-4 py-2 bg-dark-bg border border-dark-border text-slate-300 hover:text-white rounded-xl text-xs transition-all cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={contactLoading}
                  className="px-5 py-2 bg-brand-teal hover:bg-teal-600 text-white font-semibold rounded-xl text-xs shadow-lg transition-all flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
                >
                  <Save className="w-3.5 h-3.5" /> {contactLoading ? 'Saving...' : 'Save Emails'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Admin Reset Password Modal */}
      {resetModalOpen && resetStudent && (
        <div className="fixed inset-0 z-50 bg-black/75 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-dark-card border border-dark-border rounded-2xl p-6 max-w-md w-full shadow-2xl space-y-4">
            <div className="flex items-center justify-between pb-3 border-b border-dark-border">
              <h3 className="font-display font-bold text-sm text-white flex items-center gap-2">
                <KeyRound className="w-4 h-4 text-amber-400" />
                Reset Password: {resetStudent.name} ({resetStudent.usn})
              </h3>
              <button onClick={() => setResetModalOpen(false)} className="p-1 text-slate-400 hover:text-white rounded-lg">
                <X className="w-4 h-4" />
              </button>
            </div>

            {resetError && (
              <div className="p-3 bg-rose-950/60 border border-rose-500/30 text-rose-300 rounded-xl text-xs flex items-center gap-2 font-mono">
                <AlertCircle className="w-4 h-4 shrink-0 text-rose-400" />
                <span>{resetError}</span>
              </div>
            )}

            <form onSubmit={handleAdminResetPassword} className="space-y-4">
              <PasswordInput
                password={resetPassword}
                setPassword={setResetPassword}
                confirmPassword={resetConfirmPassword}
                setConfirmPassword={setResetConfirmPassword}
                showConfirm={true}
                label="New Password"
                placeholder="Enter new compliant password"
                required={true}
              />

              <div className="flex justify-end gap-3 pt-2">
                <button
                  type="button"
                  onClick={() => setResetModalOpen(false)}
                  className="px-4 py-2 bg-dark-bg border border-dark-border text-slate-300 hover:text-white rounded-xl text-xs transition-all cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={resetLoading}
                  className="px-5 py-2 bg-amber-500 hover:bg-amber-600 text-black font-semibold rounded-xl text-xs shadow-lg transition-all flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
                >
                  {resetLoading ? 'Resetting...' : 'Reset Password'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
