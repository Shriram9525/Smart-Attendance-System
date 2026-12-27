import React, { useEffect, useState } from 'react';
import Navbar from './components/Navbar';
import LoginPage from './pages/LoginPage';
import DashboardPage from './pages/DashboardPage';
import EnrollmentPage from './pages/EnrollmentPage';
import SessionsPage from './pages/SessionsPage';
import AdminPage from './pages/AdminPage';
import StudentDashboardPage from './pages/StudentDashboardPage';
import { getAuthToken, setAuthToken, apiRequest } from './api/client';

export default function App() {
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [currentUser, setCurrentUser] = useState(null); // { username, role, usn }
  const [currentView, setCurrentView] = useState('dashboard'); // 'admin' | 'dashboard' | 'enrollment' | 'sessions' | 'student_dashboard'
  
  // Camera selection state
  const [cameras, setCameras] = useState([]);
  const [selectedCameraId, setSelectedCameraId] = useState('');

  // Real-time Session state
  const [sessionActive, setSessionActive] = useState(false);
  const [sessionMode, setSessionMode] = useState('regular'); // 'regular' | 'exam'
  const [sessionElapsedSec, setSessionElapsedSec] = useState(0);
  const [latencyMs, setLatencyMs] = useState(0);
  const [wsConnected, setWsConnected] = useState(false);

  // ---------------------------------------------------------------------------
  // Check auth session status
  // ---------------------------------------------------------------------------
  useEffect(() => {
    const token = getAuthToken();
    if (token) {
      apiRequest('/auth/me')
        .then((data) => {
          setIsAuthenticated(true);
          setCurrentUser(data);
          if (data.role === 'admin') setCurrentView('admin');
          else if (data.role === 'student') setCurrentView('student_dashboard');
          else setCurrentView('dashboard');
        })
        .catch(() => {
          setIsAuthenticated(false);
          setCurrentUser(null);
          setAuthToken(null);
        });
    }
  }, []);

  // ---------------------------------------------------------------------------
  // Enumerate video devices via navigator.mediaDevices.enumerateDevices()
  // ---------------------------------------------------------------------------
  useEffect(() => {
    async function getCameraDevices() {
      if (!navigator.mediaDevices || !navigator.mediaDevices.enumerateDevices) {
        return;
      }
      try {
        const initialStream = await navigator.mediaDevices.getUserMedia({ video: true }).catch(() => null);
        const devices = await navigator.mediaDevices.enumerateDevices();
        const videoDevices = devices.filter((device) => device.kind === 'videoinput');
        setCameras(videoDevices);
        if (videoDevices.length > 0 && !selectedCameraId) {
          setSelectedCameraId(videoDevices[0].deviceId);
        }
        if (initialStream) {
          initialStream.getTracks().forEach((t) => t.stop());
        }
      } catch (err) {
        console.error("Failed to enumerate camera devices:", err);
      }
    }

    if (isAuthenticated && currentUser?.role !== 'student') {
      getCameraDevices();
    }
  }, [isAuthenticated, currentUser]);

  // ---------------------------------------------------------------------------
  // Active session timer counter
  // ---------------------------------------------------------------------------
  useEffect(() => {
    let timer = null;
    if (sessionActive) {
      timer = setInterval(() => {
        setSessionElapsedSec((prev) => prev + 1);
      }, 1000);
    } else {
      setSessionElapsedSec(0);
    }
    return () => {
      if (timer) clearInterval(timer);
    };
  }, [sessionActive]);

  const handleLoginSuccess = (userObj) => {
    setIsAuthenticated(true);
    setCurrentUser(userObj);
    if (userObj.role === 'admin') setCurrentView('admin');
    else if (userObj.role === 'student') setCurrentView('student_dashboard');
    else setCurrentView('dashboard');
  };

  const handleLogout = () => {
    setAuthToken(null);
    setIsAuthenticated(false);
    setCurrentUser(null);
  };

  if (!isAuthenticated) {
    return <LoginPage onLoginSuccess={handleLoginSuccess} />;
  }

  return (
    <div className="min-h-screen bg-dark-bg text-slate-100 flex flex-col font-body selection:bg-brand-teal selection:text-white">
      <Navbar
        currentView={currentView}
        setCurrentView={setCurrentView}
        cameras={cameras}
        selectedCameraId={selectedCameraId}
        onSelectCamera={setSelectedCameraId}
        sessionActive={sessionActive}
        sessionMode={sessionMode}
        setSessionMode={setSessionMode}
        sessionElapsedSec={sessionElapsedSec}
        latencyMs={latencyMs}
        wsConnected={wsConnected}
        currentUser={currentUser}
        onLogout={handleLogout}
      />

      <main className="flex-1">
        {currentView === 'admin' && (
          <AdminPage selectedCameraId={selectedCameraId} />
        )}
        {currentView === 'dashboard' && (
          <DashboardPage
            selectedCameraId={selectedCameraId}
            sessionActive={sessionActive}
            setSessionActive={setSessionActive}
            sessionMode={sessionMode}
            setSessionMode={setSessionMode}
            setLatencyMs={setLatencyMs}
            setWsConnected={setWsConnected}
          />
        )}
        {currentView === 'enrollment' && (
          <EnrollmentPage selectedCameraId={selectedCameraId} />
        )}
        {currentView === 'sessions' && <SessionsPage />}
        {currentView === 'student_dashboard' && (
          <StudentDashboardPage currentUser={currentUser} />
        )}
      </main>
    </div>
  );
}
