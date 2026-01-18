import React, { useState, useCallback } from 'react';
import axios from 'axios';

const API_URL = process.env.REACT_APP_API_URL || 'http://backend-api:8000';
const MAX_OBJECTS = parseInt(process.env.REACT_APP_MAX_OBJECTS_PER_SESSION) || 100;

const validateObjects = (objects) => {
  if (!Array.isArray(objects)) {
    return { valid: false, error: 'Objects must be an array' };
  }
  
  if (objects.length > MAX_OBJECTS) {
    return { valid: false, error: `Too many objects: ${objects.length} > ${MAX_OBJECTS}` };
  }
  
  for (let i = 0; i < objects.length; i++) {
    const obj = objects[i];
    if (!obj.type || typeof obj.type !== 'string') {
      return { valid: false, error: `Object ${i}: missing 'type'` };
    }
  }
  
  return { valid: true };
};

const ObjectsEditor = ({ objects, objectsJson, token, onUpdate, onError, onSuccess }) => {
  const [localJson, setLocalJson] = useState(objectsJson);
  const [loading, setLoading] = useState(false);
  const [isExpanded, setIsExpanded] = useState(true);

  const handleUpdate = useCallback(async () => {
    try {
      const parsed = JSON.parse(localJson);
      const validation = validateObjects(parsed);
      
      if (!validation.valid) {
        onError(validation.error);
        return;
      }
      
      setLoading(true);
      await axios.put(`${API_URL}/session`, { objects: parsed }, {
        headers: { Authorization: `Bearer ${token}` }
      });
      
      onUpdate(parsed, localJson);
      onSuccess(`Updated ${parsed.length} object(s)`);
    } catch (err) {
      if (err instanceof SyntaxError) {
        onError('Invalid JSON');
      } else {
        onError(err.response?.data?.detail || 'Update failed');
      }
    } finally {
      setLoading(false);
    }
  }, [localJson, token, onError, onSuccess, onUpdate]);

  const usagePercent = (objects.length / MAX_OBJECTS) * 100;

  return (
    <div className="card">
      <div className="card-header">
        <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem'}}>
          <div style={{display: 'flex', alignItems: 'center', gap: '0.5rem'}}>
            <svg style={{width: '16px', height: '16px', color: '#64748b'}} fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z" />
            </svg>
            <h3 style={{fontSize: '0.875rem', fontWeight: '600', color: '#0f172a'}}>Session Objects</h3>
            {/* <span style={{fontSize: '0.75rem', color: '#64748b', background: 'white', padding: '0.125rem 0.5rem', borderRadius: '4px', border: '1px solid #e2e8f0'}}>
              {objects.length}/{MAX_OBJECTS}
            </span> */}
          </div>
          <button onClick={() => setIsExpanded(!isExpanded)} style={{padding: '0.25rem', background: 'none', border: 'none', cursor: 'pointer'}}>
            <svg style={{width: '16px', height: '16px', color: '#64748b', transform: isExpanded ? 'rotate(180deg)' : 'none', transition: 'transform 0.2s'}} fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
            </svg>
          </button>
        </div>
        <div>
          {/* <div style={{display: 'flex', justifyContent: 'space-between', marginBottom: '0.5rem'}}>
            <span style={{fontSize: '0.75rem', color: '#64748b'}}>Storage used</span>
            <span style={{fontSize: '0.75rem', fontWeight: '500', color: '#334155'}}>{usagePercent.toFixed(0)}%</span>
          </div> */}
          <div style={{height: '6px', background: '#e2e8f0', borderRadius: '3px', overflow: 'hidden'}}>
            <div style={{height: '100%', background: '#3b82f6', width: `${usagePercent}%`, transition: 'width 0.3s'}} />
          </div>
        </div>
      </div>

      {isExpanded && (
        <div className="card-body" style={{display: 'flex', flexDirection: 'column', gap: '0.75rem'}}>
          <div style={{position: 'relative'}}>
            <textarea
              value={localJson}
              onChange={(e) => setLocalJson(e.target.value)}
              placeholder='[{"type": "line", "layer": "walls"}]'
              style={{width: '100%', height: '200px', fontSize: '0.75rem', fontFamily: 'monospace', background: '#f8fafc', border: '1px solid #e2e8f0', borderRadius: '8px', padding: '0.75rem', resize: 'vertical'}}
              disabled={loading}
            />
            {localJson !== objectsJson && (
              <div style={{position: 'absolute', top: '0.5rem', right: '0.5rem'}}>
                <span style={{fontSize: '0.75rem', background: '#fef3c7', color: '#92400e', padding: '0.25rem 0.5rem', borderRadius: '4px', fontWeight: '500'}}>
                  Unsaved
                </span>
              </div>
            )}
          </div>

          <div style={{display: 'flex', gap: '0.5rem'}}>
            <button onClick={handleUpdate} className="btn btn-primary" style={{flex: 1, display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '0.5rem'}} disabled={loading}>
              {loading ? (
                <>
                  <div className="loading-spinner-small"></div>
                  <span>Updating...</span>
                </>
              ) : (
                <>
                  <svg style={{width: '16px', height: '16px'}} fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                  </svg>
                  <span>Update</span>
                </>
              )}
            </button>
            <button onClick={() => setLocalJson(objectsJson)} className="btn btn-secondary" disabled={loading}>
              Reset
            </button>
          </div>

          <div style={{paddingTop: '0.75rem', borderTop: '1px solid #e2e8f0'}}>
            <div style={{display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem', fontSize: '0.75rem'}}>
              <div style={{background: '#f8fafc', borderRadius: '8px', padding: '0.5rem'}}>
                <div style={{color: '#64748b', marginBottom: '0.25rem'}}>Objects</div>
                <div style={{fontWeight: '600', color: '#0f172a'}}>{objects.length}</div>
              </div>
              {/* <div style={{background: '#f8fafc', borderRadius: '8px', padding: '0.5rem'}}>
                <div style={{color: '#64748b', marginBottom: '0.25rem'}}>Size</div>
                <div style={{fontWeight: '600', color: '#0f172a'}}>{(localJson.length / 1024).toFixed(1)} KB</div>
              </div> */}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default React.memo(ObjectsEditor);