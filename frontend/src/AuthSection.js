import React, { useState } from 'react';
import axios from 'axios';
import './index.css';

const API_URL = process.env.REACT_APP_API_URL || 'http://backend-api:8000';

const AuthSection = ({ 
  authMode, 
  onSwitchMode, 
  onSuccess, 
  onError,
  onLogin 
}) => {
  const [fullnames, setFullnames] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);

  const handleRegister = async (e) => {
    e.preventDefault();
    if (!fullnames || !email || !password) {
      onError('All fields are required');
      return;
    }
    
    setLoading(true);
    try {
      const response = await axios.post(`${API_URL}/register`, {
        fullnames,
        email,
        password
      });
      const { access_token } = response.data;
      onLogin(access_token, fullnames);
      onSuccess(`Welcome ${fullnames}!`);
    } catch (err) {
      onError(err.response?.data?.detail || 'Registration failed');
    } finally {
      setLoading(false);
    }
  };

  const handleLogin = async (e) => {
    e.preventDefault();
    if (!email || !password) {
      onError('Email and password are required');
      return;
    }

    setLoading(true);
    try {
      const response = await axios.post(`${API_URL}/login`, {
        email,
        password
      });
      const { access_token } = response.data;
      onLogin(access_token, email);
      onSuccess('Logged in successfully');
    } catch (err) {
      onError(err.response?.data?.detail || 'Login failed');
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = authMode === 'register' ? handleRegister : handleLogin;

  return (
    <div className="flex items-center justify-center" style={{ minHeight: '60vh' }}>
      <div style={{ width: '100%', maxWidth: '600px' }}>
        
        {/* Tab Buttons */}
        <div style={{ 
          display: 'flex', 
          gap: '8px', 
          marginBottom: '32px',
          borderBottom: '2px solid #e5e7eb'
        }}>
          
          <button
            onClick={() => onSwitchMode('login')}
            style={{
              flex: 1,
              padding: '12px',
              background: 'none',
              border: 'none',
              borderBottom: authMode === 'login' ? '3px solid #3b82f6' : '3px solid transparent',
              color: authMode === 'login' ? '#1e293b' : '#64748b',
              fontWeight: authMode === 'login' ? '600' : '400',
              fontSize: '16px',
              cursor: 'pointer',
              marginBottom: '-2px'
            }}
          >
            Sign In
          </button>
          <button
            onClick={() => onSwitchMode('register')}
            style={{
              flex: 1,
              padding: '12px',
              background: 'none',
              border: 'none',
              borderBottom: authMode === 'register' ? '3px solid #3b82f6' : '3px solid transparent',
              color: authMode === 'register' ? '#1e293b' : '#64748b',
              fontWeight: authMode === 'register' ? '600' : '400',
              fontSize: '16px',
              cursor: 'pointer',
              marginBottom: '-2px'
            }}
          >
            Sign Up
          </button>
        </div>

        {/* Form */}
        <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
          
          {authMode === 'register' && (
            <div>
              <label style={{ 
                display: 'block', 
                marginBottom: '6px', 
                fontSize: '14px',
                fontWeight: '500',
                color: '#334155'
              }}>
                Full Name
              </label>
              <input
                type="text"
                placeholder="John Doe"
                value={fullnames}
                onChange={(e) => setFullnames(e.target.value)}
                disabled={loading}
                style={{
                  width: '100%',
                  padding: '12px 16px',
                  border: '1px solid #cbd5e1',
                  borderRadius: '8px',
                  fontSize: '14px',
                  outline: 'none'
                }}
                onFocus={(e) => e.target.style.borderColor = '#3b82f6'}
                onBlur={(e) => e.target.style.borderColor = '#cbd5e1'}
              />
            </div>
          )}

          <div>
            <label style={{ 
              display: 'block', 
              marginBottom: '6px', 
              fontSize: '14px',
              fontWeight: '500',
              color: '#334155'
            }}>
              Email
            </label>
            <input
              type="email"
              placeholder="you@example.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              disabled={loading}
              style={{
                width: '100%',
                padding: '12px 16px',
                border: '1px solid #cbd5e1',
                borderRadius: '6px',
                fontSize: '14px',
                outline: 'none'
              }}
              onFocus={(e) => e.target.style.borderColor = '#3b82f6'}
              onBlur={(e) => e.target.style.borderColor = '#cbd5e1'}
            />
          </div>

          <div>
            <label style={{ 
              display: 'block', 
              marginBottom: '6px', 
              fontSize: '14px',
              fontWeight: '500',
              color: '#334155'
            }}>
              Password
            </label>
            <input
              type="password"
              placeholder="••••••••"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              disabled={loading}
              minLength={8}
              maxLength={12}
              style={{
                width: '100%',
                padding: '12px 16px',
                border: '1px solid #cbd5e1',
                borderRadius: '8px',
                fontSize: '14px',
                outline: 'none'
              }}
              onFocus={(e) => e.target.style.borderColor = '#3b82f6'}
              onBlur={(e) => e.target.style.borderColor = '#cbd5e1'}
            />
            <small
              style={{
                display: 'block',
                marginTop: '6px',
                fontSize: '12px',
                color: '#64748b'
              }}
            >
              Password must be 8–12 characters long
            </small>
          </div>

          <button
            type="submit"
            disabled={loading}
            style={{
              width: '100%',
              padding: '12px',
              background: loading ? '#94a3b8' : '#3b82f6',
              color: 'white',
              border: 'none',
              borderRadius: '6px',
              fontSize: '15px',
              fontWeight: '500',
              cursor: loading ? 'not-allowed' : 'pointer',
              marginTop: '8px'
            }}
            onMouseEnter={(e) => {
              if (!loading) e.target.style.background = '#2563eb';
            }}
            onMouseLeave={(e) => {
              if (!loading) e.target.style.background = '#3b82f6';
            }}
          >
            {loading ? 'Please wait...' : (authMode === 'register' ? 'Create Account' : 'Sign In')}
          </button>
        </form>

        {/* Switch Text */}
        <p style={{ 
          textAlign: 'center', 
          marginTop: '24px', 
          fontSize: '14px',
          color: '#64748b'
        }}>
          {authMode === 'register' ? 'Already have an account?' : "Don't have an account?"}{' '}
          <button
            onClick={() => onSwitchMode(authMode === 'register' ? 'login' : 'register')}
            style={{
              background: 'none',
              border: 'none',
              color: '#3b82f6',
              fontWeight: '500',
              cursor: 'pointer',
              textDecoration: 'underline'
            }}
          >
            {authMode === 'register' ? 'Sign in' : 'Sign up'}
          </button>
        </p>
      </div>
    </div>
  );
};

export default AuthSection;