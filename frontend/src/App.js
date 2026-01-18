import React, { useState, useEffect, useCallback, Suspense, lazy } from 'react';
import axios from 'axios';
import { cacheUtils } from './cacheUtils';
import './index.css';

const API_URL = process.env.REACT_APP_API_URL || 'http://backend-api:8000';

const AuthSection = lazy(() => import('./AuthSection'));
const QuerySection = lazy(() => import('./QuerySection'));
const ObjectsEditor = lazy(() => import('./ObjectsEditor'));
const ChatHistory = lazy(() => import('./ChatHistory'));

const LoadingSpinner = () => (
  <div className="flex flex-col items-center justify-center py-12">
    <div className="loading-spinner"></div>
    <p className="mt-4 text-sm text-slate-600">Loading...</p>
  </div>
);

function App() {
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [authMode, setAuthMode] = useState('login');
  const [token, setToken] = useState(() => localStorage.getItem('token') || '');
  const [userFullnames, setUserFullnames] = useState(() => localStorage.getItem('user_fullnames') || '');
  const [objects, setObjects] = useState([]);
  const [objectsJson, setObjectsJson] = useState('[]');
  const [chatHistory, setChatHistory] = useState([]);
  const [notifications, setNotifications] = useState([]);

  const addNotification = useCallback((message, type = 'error') => {
    const id = Date.now();
    setNotifications(prev => [...prev, { id, message, type }]);
    setTimeout(() => {
      setNotifications(prev => prev.filter(n => n.id !== id));
    }, 5000);
  }, []);

  const loadSession = useCallback(async () => {
    if (!token) return;
    try {
      const response = await axios.get(`${API_URL}/session-noauth`, {
        headers: { Authorization: `Bearer ${token}` }
      });

      if (response.data.objects) {
        setObjects(response.data.objects);
        setObjectsJson(JSON.stringify(response.data.objects, null, 2));
        cacheUtils.setSessionObjects(response.data.objects);
      }

      if (response.data.chat_history) {
        setChatHistory(response.data.chat_history);
        cacheUtils.setChatHistory(response.data.chat_history);
      }
    } catch (err) {
      console.error('Session load failed', err);
    }
  }, [token]);

  useEffect(() => {
    if (token) {
      setIsAuthenticated(true);
      loadSession();
    }
  }, [token, loadSession]);

  const handleLogin = (newToken, fullnames) => {
    localStorage.setItem('token', newToken);
    localStorage.setItem('user_fullnames', fullnames);
    setToken(newToken);
    setUserFullnames(fullnames);
    setIsAuthenticated(true);
  };

  const handleLogout = () => {
    localStorage.clear();
    cacheUtils.clear();
    setToken('');
    setUserFullnames('');
    setIsAuthenticated(false);
    setObjects([]);
    setObjectsJson('[]');
    setChatHistory([]);
    addNotification('Logged out successfully', 'success');
  };

  const getInitials = (name) => {
    return name.split(' ').map(n => n[0]).join('').toUpperCase().slice(0, 2);
  };

  return (
    <div className="app-container">
      {/* Notifications */}
      <div className="notification-container">
        {notifications.map(notif => (
          <div key={notif.id} className={`notification ${notif.type === 'error' ? 'notification-error' : 'notification-success'}`}>
            {notif.message}
            <button onClick={() => setNotifications(prev => prev.filter(n => n.id !== notif.id))} className="notification-close">×</button>
          </div>
        ))}
      </div>

      {/* Header */}
      <header className="app-header">
        <div className="header-content">
          <div className="header-left">
            <div className="logo-icon">
              <svg viewBox="0 0 24 24" fill="currentColor">
                <path d="M4 7v10c0 2.21 3.582 4 8 4s8-1.79 8-4V7M4 7c0 2.21 3.582 4 8 4s8-1.79 8-4M4 7c0-2.21 3.582-4 8-4s8 1.79 8 4"/>
              </svg>
            </div>
            <div>
              <h1 className="app-title">Hybrid RAG System</h1>
              <p className="app-subtitle">Intelligent Knowledge Retrieval</p>
            </div>
          </div>
          {isAuthenticated && (
            <div className="header-right">
              <div className="user-badge">
                <div className="user-avatar">{getInitials(userFullnames)}</div>
                <span className="user-name">{userFullnames}</span>
              </div>
              <button onClick={handleLogout} className="logout-btn" title="Logout">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M17 16l4-4m0 0l-4-4m4 4H7m6 4v1a3 3 0 01-3 3H6a3 3 0 01-3-3V7a3 3 0 013-3h4a3 3 0 013 3v1" />
                </svg>
              </button>
            </div>
          )}
        </div>
      </header>

      {/* Main */}
      <main className="app-main">
        {!isAuthenticated ? (
          <div className="auth-page">
            <Suspense fallback={<LoadingSpinner />}>
              <AuthSection 
                authMode={authMode}
                onSwitchMode={setAuthMode}
                onLogin={handleLogin}
                onError={(m) => addNotification(m, 'error')}
                onSuccess={(m) => addNotification(m, 'success')}
              />
          </Suspense>
          </div>
        ) : (
          <div className="main-grid">
            <aside className="sidebar">
              <Suspense fallback={<LoadingSpinner />}>
                <ObjectsEditor
                  objects={objects}
                  objectsJson={objectsJson}
                  token={token}
                  onUpdate={(o, j) => {
                    setObjects(o);
                    setObjectsJson(j);
                  }}
                  onError={(m) => addNotification(m, 'error')}
                  onSuccess={(m) => addNotification(m, 'success')}
                />
              </Suspense>

              <Suspense fallback={<LoadingSpinner />}>
                <ChatHistory
                  chatHistory={chatHistory}
                  token={token}
                  onError={(m) => addNotification(m, 'error')}
                  onSuccess={(m) => addNotification(m, 'success')}
                />
              </Suspense>
            </aside>

            <section className="main-content">
              <Suspense fallback={<LoadingSpinner />}>
                <QuerySection
                  objects={objects}
                  objectsJson={objectsJson}
                  token={token}
                  onQueryComplete={loadSession}
                  onError={(m) => addNotification(m, 'error')}
                  onSuccess={(m) => addNotification(m, 'success')}
                  chatHistory={chatHistory}
                />
              </Suspense>
            </section>
          </div>
        )}
      </main>

      {/* Footer */}
      <footer className="app-footer">
        Hybrid RAG System • Combining persistent knowledge with session context
      </footer>
    </div>
  );
}

export default React.memo(App);