import redis
import json
import hashlib
import logging
from typing import Optional, Dict, Any

logger = logging.getLogger(__name__)

class QueryCache:
    def __init__(self, redis_url: str = "redis://localhost:6379/0", ttl_hours: int = 24):
        try:
            self.redis_client = redis.from_url(redis_url, decode_responses=True)
            self.redis_client.ping()
            self.ttl = int(ttl_hours * 3600)
            self.enabled = True
            logger.info("Redis cache initialized successfully")
        except Exception as e:
            logger.warning(f"Redis connection failed: {e}. Cache disabled.")
            self.redis_client = None
            self.enabled = False

    def _generate_key(self, question: str, objects: list) -> str:
        query_str = json.dumps(
            {"question": question, "objects": objects},
            sort_keys=True
        )
        hash_digest = hashlib.md5(query_str.encode()).hexdigest()
        return f"rag:query:{hash_digest}"

    def get(self, question: str, objects: list) -> Optional[Dict[str, Any]]:
        if not self.enabled:
            return None
        try:
            key = self._generate_key(question, objects)
            cached = self.redis_client.get(key)
            if cached:
                logger.debug(f"Cache hit for key: {key}")
                return json.loads(cached)
            logger.debug(f"Cache miss for key: {key}")
            return None
        except Exception as e:
            logger.warning(f"Cache get failed: {e}")
            return None

    def set(self, question: str, objects: list, response: Dict[str, Any]) -> bool:
        if not self.enabled:
            return False
        try:
            key = self._generate_key(question, objects)
            self.redis_client.setex(
                key,
                self.ttl,
                json.dumps(response)
            )
            logger.debug(f"Cached response for key: {key}")
            return True
        except Exception as e:
            logger.warning(f"Cache set failed: {e}")
            return False

    def invalidate_user_cache(self, user_id: str) -> bool:
        if not self.enabled:
            return False
        try:
            pattern = f"rag:query:*"
            keys = self.redis_client.keys(pattern)
            if keys:
                self.redis_client.delete(*keys)
                logger.info(f"Invalidated {len(keys)} cache entries")
            return True
        except Exception as e:
            logger.warning(f"Cache invalidation failed: {e}")
            return False

    def health(self) -> Dict[str, Any]:
        if not self.enabled:
            return {"status": "unavailable", "reason": "Redis not connected"}
        try:
            info = self.redis_client.info()
            return {
                "status": "healthy",
                "connected_clients": info.get("connected_clients", 0),
                "used_memory": info.get("used_memory_human", "unknown")
            }
        except Exception as e:
            return {"status": "unhealthy", "reason": str(e)}
