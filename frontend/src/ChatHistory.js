import React, { useState, useCallback } from 'react';
import axios from 'axios';

const API_URL = process.env.REACT_APP_API_URL || 'http://backend-api:8000';

const ChatHistory = ({ chatHistory, token, onError, onSuccess }) => {
  const [expandedIndex, setExpandedIndex] = useState(null);
  const [isExpanded, setIsExpanded] = useState(true);

  const handleClearHistory = useCallback(async () => {
    if (!window.confirm('Clear all chat history?')) return;

    try {
      await axios.delete(`${API_URL}/session/chat-history`, {
        headers: { Authorization: `Bearer ${token}` }
      });
      setExpandedIndex(null);
      onSuccess(`Cleared ${chatHistory.length} conversations`);
      window.location.reload();
    } catch (err) {
      onError(err.response?.data?.detail || 'Failed to clear history');
    }
  }, [chatHistory.length, token, onError, onSuccess]);

  const getTimeAgo = (timestamp) => {
    const seconds = Math.floor((new Date() - new Date(timestamp)) / 1000);
    if (seconds < 60) return 'Just now';
    if (seconds < 3600) return `${Math.floor(seconds / 60)}m ago`;
    if (seconds < 86400) return `${Math.floor(seconds / 3600)}h ago`;
    return new Date(timestamp).toLocaleDateString();
  };

  return (
    <div className="card">
      <div className="card-header">
        <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'center'}}>
          <div style={{display: 'flex', alignItems: 'center', gap: '0.5rem'}}>
            <svg style={{width: '16px', height: '16px', color: '#64748b'}} fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8 12h.01M12 12h.01M16 12h.01M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 01-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z" />
            </svg>
            <h3 style={{fontSize: '0.875rem', fontWeight: '600', color: '#0f172a'}}>History</h3>
            <span style={{fontSize: '0.75rem', color: '#64748b'}}>({chatHistory.length})</span>
          </div>
          <div style={{display: 'flex', gap: '0.25rem'}}>
            {chatHistory.length > 0 && (
              <button onClick={handleClearHistory} style={{padding: '0.375rem', background: 'none', border: 'none', cursor: 'pointer', borderRadius: '6px'}} title="Clear all">
                <svg style={{width: '16px', height: '16px', color: '#64748b'}} fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                </svg>
              </button>
            )}
            <button onClick={() => setIsExpanded(!isExpanded)} style={{padding: '0.375rem', background: 'none', border: 'none', cursor: 'pointer'}}>
              <svg style={{width: '16px', height: '16px', color: '#64748b', transform: isExpanded ? 'rotate(180deg)' : 'none', transition: 'transform 0.2s'}} fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
              </svg>
            </button>
          </div>
        </div>
      </div>

      {isExpanded && (
        <div style={{padding: '0.75rem', maxHeight: '500px', overflowY: 'auto', minHeight: 0}}>
          {chatHistory.length === 0 ? (
            <div style={{textAlign: 'center', padding: '2rem 0', color: '#94a3b8'}}>
              <svg style={{width: '48px', height: '48px', margin: '0 auto 0.75rem', opacity: 0.5}} fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8 12h.01M12 12h.01M16 12h.01M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 01-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z" />
              </svg>
              <p style={{fontSize: '0.875rem', fontWeight: '500', color: '#64748b'}}>No conversations yet</p>
              <p style={{fontSize: '0.75rem', color: '#94a3b8', marginTop: '0.25rem'}}>Your history will appear here</p>
            </div>
          ) : (
            <div style={{display: 'flex', flexDirection: 'column', gap: '0.5rem'}}>
              {chatHistory.map((msg, i) => (
                <div
                  key={msg.id || i}
                  onClick={() => setExpandedIndex(expandedIndex === i ? null : i)}
                  style={{
                    padding: '0.75rem',
                    border: '1px solid',
                    borderColor: expandedIndex === i ? '#93c5fd' : '#e2e8f0',
                    background: expandedIndex === i ? '#eff6ff' : 'white',
                    borderRadius: '8px',
                    cursor: 'pointer',
                    transition: 'all 0.2s'
                  }}
                >
                  <p style={{fontSize: '0.75rem', fontWeight: '500', color: '#334155', marginBottom: '0.25rem', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: expandedIndex === i ? 'normal' : 'nowrap'}}>
                    {msg.question}
                  </p>
                  <p style={{fontSize: '0.75rem', color: '#64748b', marginBottom: '0.5rem', overflow: 'hidden', textOverflow: 'ellipsis', display: '-webkit-box', WebkitLineClamp: expandedIndex === i ? 'unset' : 2, WebkitBoxOrient: 'vertical'}}>
                    {msg.answer}
                  </p>
                  <div style={{display: 'flex', justifyContent: 'space-between', fontSize: '0.75rem', color: '#94a3b8', paddingTop: '0.5rem', borderTop: '1px solid #e2e8f0'}}>
                    <span>{getTimeAgo(msg.timestamp)}</span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
};

export default React.memo(ChatHistory);