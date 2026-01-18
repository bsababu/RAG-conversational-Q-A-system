import React, { useState, useCallback, useEffect, useRef } from 'react';
import axios from 'axios';

const API_URL = process.env.REACT_APP_API_URL || 'http://backend-api:8000';

// Clean markdown formatting from text
const cleanText = (text) => {
  if (!text) return '';
  
  return text
    // Remove markdown headers (##, ###)
    .replace(/^#{1,6}\s+/gm, '')
    // Remove markdown bold (**text**)
    .replace(/\*\*(.+?)\*\*/g, '$1')
    // Remove markdown italic (*text*)
    .replace(/\*(.+?)\*/g, '$1')
    // Remove table separators (|---|---|)
    .replace(/^\|[-:\s|]+\|$/gm, '')
    // Clean up table pipes but keep content
    .replace(/^\|\s*/gm, '')
    .replace(/\s*\|$/gm, '')
    .replace(/\s*\|\s*/g, ' • ')
    // Remove extra blank lines (more than 2 newlines)
    .replace(/\n{3,}/g, '\n\n')
    // Remove leading/trailing whitespace
    .trim();
};

const QuerySection = ({ objects, objectsJson, token, onQueryComplete, onError, onSuccess, chatHistory = [] }) => {
  const [question, setQuestion] = useState('');
  const [loading, setLoading] = useState(false);
  const [loadingMessage, setLoadingMessage] = useState('');
  const [conversation, setConversation] = useState([]);
  const [expandedAnswers, setExpandedAnswers] = useState({});
  const conversationEndRef = useRef(null);

  useEffect(() => {
    if (chatHistory && chatHistory.length > 0) {
      const formatted = chatHistory.flatMap((item) => [
        {
          type: 'user',
          text: item.question,
          timestamp: new Date(item.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
        },
        {
          type: 'assistant',
          text: cleanText(item.answer), // Clean the text
          time: item.processing_time_ms,
          timestamp: new Date(item.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
        }
      ]);
      setConversation(formatted);
    }
  }, [chatHistory]);

  useEffect(() => {
    conversationEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [conversation]);

  const handleQuery = useCallback(async (e) => {
    e.preventDefault();
    const currentQuestion = question.trim();
    
    if (!currentQuestion) {
      onError('Please enter a question');
      return;
    }

    const userMessage = {
      type: 'user',
      text: currentQuestion,
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
    };
    setConversation(prev => [...prev, userMessage]);
    setQuestion('');

    setLoading(true);
    setLoadingMessage('Searching...');

    try {
      const objectsToSend = (() => {
        try {
          return JSON.parse(objectsJson);
        } catch {
          return objects;
        }
      })();

      const response = await axios.post(`${API_URL}/query`, {
        question: currentQuestion,
        objects: objectsToSend
      }, { headers: { Authorization: `Bearer ${token}` } });

      const assistantMessage = {
        type: 'assistant',
        text: cleanText(response.data.answer), // Clean the text
        time: response.data.processing_time_ms,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
      };
      setConversation(prev => [...prev, assistantMessage]);
      onQueryComplete();
      onSuccess('Query processed');
    } catch (err) {
      onError(err.response?.data?.detail || 'Query failed');
      setConversation(prev => prev.slice(0, -1));
    } finally {
      setLoading(false);
      setLoadingMessage('');
    }
  }, [question, objects, objectsJson, token, onQueryComplete, onError, onSuccess]);

  const toggleExpanded = (index) => {
    setExpandedAnswers(prev => ({ ...prev, [index]: !prev[index] }));
  };

  const getPreviewText = (text) => {
    const lines = text.split('\n').filter(l => l.trim());
    // Show first 4 lines for preview
    return lines.slice(0, 4).join('\n');
  };

  const shouldShowReadMore = (text) => {
    const lines = text.split('\n').filter(l => l.trim());
    return lines.length > 4;
  };

  return (
    <div className="card" style={{display: 'flex', flexDirection: 'column', height: '100%'}}>
      {/* Scrollable conversation area with FIXED height */}
      <div style={{flex: 1, overflowY: 'auto', padding: '1.5rem', minHeight: 0}}>
        {conversation.length === 0 ? (
          <div style={{display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', height: '100%', textAlign: 'center'}}>
            <div style={{width: '64px', height: '64px', background: 'linear-gradient(135deg, #dbeafe, #bfdbfe)', borderRadius: '16px', display: 'flex', alignItems: 'center', justifyContent: 'center', marginBottom: '1rem'}}>
              <svg style={{width: '32px', height: '32px', color: '#3b82f6'}} fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8 12h.01M12 12h.01M16 12h.01M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 01-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z" />
              </svg>
            </div>
            <h3 style={{fontSize: '1.125rem', fontWeight: '600', color: '#0f172a', marginBottom: '0.5rem'}}>Start a Conversation</h3>
            <p style={{fontSize: '0.875rem', color: '#64748b', marginBottom: '1rem'}}>Ask questions about Permitted Development Rights</p>
            <div style={{display: 'flex', flexWrap: 'wrap', gap: '0.5rem', justifyContent: 'center', maxWidth: '600px'}}>
              <button onClick={() => setQuestion('Can I build a single-storey extension?')} style={{padding: '0.5rem 0.75rem', fontSize: '0.75rem', background: '#f1f5f9', color: '#334155', border: 'none', borderRadius: '6px', cursor: 'pointer'}}>
                Single-storey extensions
              </button>
              <button onClick={() => setQuestion('What are the rules for rear extensions?')} style={{padding: '0.5rem 0.75rem', fontSize: '0.75rem', background: '#f1f5f9', color: '#334155', border: 'none', borderRadius: '6px', cursor: 'pointer'}}>
                Rear extension rules
              </button>
              <button onClick={() => setQuestion('Summary of Permitted Development')} style={{padding: '0.5rem 0.75rem', fontSize: '0.75rem', background: '#f1f5f9', color: '#334155', border: 'none', borderRadius: '6px', cursor: 'pointer'}}>
                PDR summary
              </button>
            </div>
          </div>
        ) : (
          <>
            {conversation.map((msg, index) => (
              <div key={index} style={{display: 'flex', gap: '0.75rem', marginBottom: '1rem', justifyContent: msg.type === 'user' ? 'flex-end' : 'flex-start'}}>
                {msg.type === 'assistant' && (
                  <div style={{width: '32px', height: '32px', background: '#3b82f6', borderRadius: '8px', display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0}}>
                    <svg style={{width: '20px', height: '20px', color: 'white'}} fill="none" viewBox="0 0 24 24" stroke="currentColor">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9.75 17L9 20l-1 1h8l-1-1-.75-3M3 13h18M5 17h14a2 2 0 002-2V5a2 2 0 00-2-2H5a2 2 0 00-2 2v10a2 2 0 002 2z" />
                    </svg>
                  </div>
                )}
                
                <div style={{maxWidth: '75%', order: msg.type === 'user' ? -1 : 0}}>
                  <div style={{padding: '1rem', borderRadius: '16px', background: msg.type === 'user' ? '#3b82f6' : '#f8fafc', color: msg.type === 'user' ? 'white' : '#1e293b', border: msg.type === 'assistant' ? '1px solid #e2e8f0' : 'none'}}>
                    {msg.type === 'assistant' ? (
                      <div>
                        {/* SCROLLABLE content area with max height */}
                        <div style={{
                          fontSize: '0.875rem', 
                          lineHeight: '1.7',
                          whiteSpace: 'pre-wrap',
                          maxHeight: expandedAnswers[index] ? '500px' : '150px',
                          overflowY: expandedAnswers[index] ? 'auto' : 'hidden',
                          position: 'relative',
                          transition: 'max-height 0.3s ease'
                        }}>
                          {expandedAnswers[index] ? msg.text : getPreviewText(msg.text)}
                          {/* Fade gradient only when collapsed and has more content */}
                          {!expandedAnswers[index] && shouldShowReadMore(msg.text) && (
                            <div style={{
                              position: 'absolute', 
                              bottom: 0, 
                              left: 0, 
                              right: 0, 
                              height: '60px', 
                              background: 'linear-gradient(to top, #f8fafc 0%, rgba(248, 250, 252, 0.8) 50%, transparent 100%)', 
                              pointerEvents: 'none'
                            }} />
                          )}
                        </div>
                        
                        {shouldShowReadMore(msg.text) && (
                          <button 
                            onClick={() => toggleExpanded(index)} 
                            style={{
                              marginTop: '0.75rem', 
                              fontSize: '0.75rem', 
                              color: '#3b82f6', 
                              background: 'none', 
                              border: 'none', 
                              cursor: 'pointer', 
                              fontWeight: '500',
                              display: 'flex',
                              alignItems: 'center',
                              gap: '0.25rem'
                            }}
                          >
                            {expandedAnswers[index] ? (
                              <>
                                <svg style={{width: '12px', height: '12px'}} fill="none" viewBox="0 0 24 24" stroke="currentColor">
                                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 15l7-7 7 7" />
                                </svg>
                                Show less
                              </>
                            ) : (
                              <>
                                <svg style={{width: '12px', height: '12px'}} fill="none" viewBox="0 0 24 24" stroke="currentColor">
                                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
                                </svg>
                                Read more
                              </>
                            )}
                          </button>
                        )}
                        
                        <div style={{marginTop: '0.75rem', paddingTop: '0.75rem', borderTop: '1px solid #e2e8f0', display: 'flex', justifyContent: 'flex-end', fontSize: '0.75rem', color: '#94a3b8'}}>
                          {msg.timestamp}
                        </div>
                      </div>
                    ) : (
                      <div>
                        <p style={{fontSize: '0.875rem', lineHeight: '1.6'}}>{msg.text}</p>
                        <div style={{marginTop: '0.5rem', fontSize: '0.75rem', opacity: 0.75}}>{msg.timestamp}</div>
                      </div>
                    )}
                  </div>
                </div>

                {msg.type === 'user' && (
                  <div style={{width: '32px', height: '32px', background: 'linear-gradient(135deg, #3b82f6, #8b5cf6)', borderRadius: '8px', display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0}}>
                    <svg style={{width: '20px', height: '20px', color: 'white'}} fill="none" viewBox="0 0 24 24" stroke="currentColor">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z" />
                    </svg>
                  </div>
                )}
              </div>
            ))}
            
            {loading && (
              <div style={{display: 'flex', gap: '0.75rem', marginBottom: '1rem'}}>
                <div style={{width: '32px', height: '32px', background: '#3b82f6', borderRadius: '8px', display: 'flex', alignItems: 'center', justifyContent: 'center'}}>
                  <svg style={{width: '20px', height: '20px', color: 'white'}} fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9.75 17L9 20l-1 1h8l-1-1-.75-3M3 13h18M5 17h14a2 2 0 002-2V5a2 2 0 00-2-2H5a2 2 0 00-2 2v10a2 2 0 002 2z" />
                  </svg>
                </div>
                <div style={{padding: '1rem', borderRadius: '16px', background: '#f8fafc', border: '1px solid #e2e8f0'}}>
                  <div style={{display: 'flex', alignItems: 'center', gap: '0.75rem'}}>
                    <div className="loading-spinner-small"></div>
                    <span style={{fontSize: '0.875rem', color: '#64748b'}}>{loadingMessage}</span>
                  </div>
                </div>
              </div>
            )}
            <div ref={conversationEndRef} />
          </>
        )}
      </div>

      {/* FIXED input area at bottom - never moves */}
      <div style={{borderTop: '1px solid #e2e8f0', padding: '1rem', background: '#f8fafc', flexShrink: 0}}>
        <form onSubmit={handleQuery} style={{position: 'relative'}}>
          <textarea
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                handleQuery(e);
              }
            }}
            placeholder="Ask a follow-up question..."
            style={{width: '100%', padding: '0.75rem 3rem 0.75rem 0.75rem', background: 'white', border: '1px solid #e2e8f0', borderRadius: '12px', resize: 'none', fontSize: '0.875rem', fontFamily: 'inherit'}}
            rows="2"
            disabled={loading}
          />
          <button 
            type="submit"
            disabled={loading || !question.trim()}
            style={{position: 'absolute', bottom: '0.75rem', right: '0.75rem', padding: '0.5rem', background: '#3b82f6', color: 'white', border: 'none', borderRadius: '8px', cursor: 'pointer', opacity: (loading || !question.trim()) ? 0.5 : 1}}
          >
            <svg style={{width: '16px', height: '16px'}} fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 19l9 2-9-18-9 18 9-2zm0 0v-8" />
            </svg>
          </button>
        </form>
        <div style={{marginTop: '0.5rem', fontSize: '0.75rem', color: '#94a3b8', display: 'flex', alignItems: 'center', gap: '0.5rem'}}>
          <svg style={{width: '14px', height: '14px'}} fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
          </svg>
          <span>Press Enter to send • Shift+Enter for new line</span>
        </div>
      </div>
    </div>
  );
};

export default React.memo(QuerySection);