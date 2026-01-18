const CACHE_PREFIX = 'rag_app_';
const CACHE_TTL_HOURS = 24;

export const cacheUtils = {
  set: (key, value, ttlHours = CACHE_TTL_HOURS) => {
    try {
      const cache = {
        data: value,
        timestamp: Date.now(),
        ttl: ttlHours * 3600000
      };
      localStorage.setItem(`${CACHE_PREFIX}${key}`, JSON.stringify(cache));
    } catch (e) {
      console.warn(`Failed to cache ${key}:`, e);
    }
  },

  get: (key) => {
    try {
      const item = localStorage.getItem(`${CACHE_PREFIX}${key}`);
      if (!item) return null;
      
      const { data, timestamp, ttl } = JSON.parse(item);
      if (Date.now() - timestamp > ttl) {
        localStorage.removeItem(`${CACHE_PREFIX}${key}`);
        return null;
      }
      return data;
    } catch (e) {
      console.warn(`Failed to retrieve cache ${key}:`, e);
      return null;
    }
  },

  remove: (key) => {
    try {
      localStorage.removeItem(`${CACHE_PREFIX}${key}`);
    } catch (e) {
      console.warn(`Failed to remove cache ${key}:`, e);
    }
  },

  clear: () => {
    try {
      Object.keys(localStorage).forEach(key => {
        if (key.startsWith(CACHE_PREFIX)) {
          localStorage.removeItem(key);
        }
      });
    } catch (e) {
      console.warn('Failed to clear cache:', e);
    }
  },

  getChatHistory: () => {
    return cacheUtils.get('chat_history') || [];
  },

  setChatHistory: (history) => {
    cacheUtils.set('chat_history', history);
  },

  addChatMessage: (message) => {
    const history = cacheUtils.getChatHistory();
    history.push({
      ...message,
      id: Date.now().toString()
    });
    cacheUtils.setChatHistory(history);
    return history;
  },

  getSessionObjects: () => {
    return cacheUtils.get('session_objects') || [];
  },

  setSessionObjects: (objects) => {
    cacheUtils.set('session_objects', objects);
  }
};
