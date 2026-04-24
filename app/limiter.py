import time
import json
import os
from fastapi import HTTPException
import fakeredis.aioredis
import redis.asyncio as redis
from app.model import detector
from app.utils import get_logger

logger = get_logger("limiter")

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

# Default configurations
DEFAULT_LIMIT = 100
THROTTLE_LIMIT = 50
WINDOW_SIZE_SEC = 60
BLOCK_TTL_SEC = 300  # 5 minutes block

class AdaptiveRateLimiter:
    def __init__(self, redis_url: str = REDIS_URL):
        if "localhost" in redis_url or os.getenv("USE_FAKEREDIS", "1") == "1":
            self.redis = fakeredis.aioredis.FakeRedis(decode_responses=True)
            logger.warning("Using FakeRedis instead of real Redis (Docker not running).")
        else:
            self.redis = redis.from_url(redis_url, decode_responses=True)

    async def check_request(self, client_id: str):
        """
        Check if the request from client_id is allowed.
        Tracks rate limits, calculates intervals, and evaluates anomaly.
        """
        now = time.time()
        
        # 1. Check if user is currently blocked
        block_key = f"block:{client_id}"
        if await self.redis.exists(block_key):
            logger.warning(f"Client {client_id} is currently blocked.")
            raise HTTPException(status_code=403, detail="Forbidden: You have been blocked due to anomalous behavior.")
            
        # Keys for tracking
        window_key = f"rate:{client_id}:{int(now // WINDOW_SIZE_SEC)}"
        history_key = f"history:{client_id}"
        
        # 2. Update request count and timestamp
        pipe = self.redis.pipeline()
        pipe.incr(window_key)
        pipe.expire(window_key, WINDOW_SIZE_SEC * 2)
        
        pipe.lpush(history_key, str(now))
        pipe.ltrim(history_key, 0, 99) # Keep last 100 requests to compute average interval
        pipe.expire(history_key, WINDOW_SIZE_SEC * 2)
        
        results = await pipe.execute()
        request_count = results[0]
        
        # 3. Calculate average interval between requests
        timestamps_str = await self.redis.lrange(history_key, 0, -1)
        timestamps = [float(ts) for ts in timestamps_str]
        
        avg_interval_ms = 60000.0 # Default conservative guess
        if len(timestamps) > 1:
            intervals = [timestamps[i] - timestamps[i+1] for i in range(len(timestamps)-1)]
            avg_interval_ms = (sum(intervals) / len(intervals)) * 1000
            
        # 4. Evaluate behavior using ML model
        eval_result = detector.evaluate(request_count, avg_interval_ms)
        status = eval_result["status"]
        
        # Save latest stats for display/stats endpoint
        stats = {
            "request_count": request_count,
            "avg_interval_ms": round(avg_interval_ms, 2),
            "status": status,
            "score": round(eval_result["score"], 4)
        }
        await self.redis.set(f"stats:{client_id}", json.dumps(stats), ex=WINDOW_SIZE_SEC)
        
        # 5. Enforce decisions
        if status == "block":
            await self.redis.set(block_key, "1", ex=BLOCK_TTL_SEC)
            logger.warning(f"Anomaly detected! Client {client_id} blocked. Score: {eval_result['score']}")
            raise HTTPException(status_code=403, detail="Forbidden: Anomalous behavior detected. Blocked for 5 minutes.")
            
        current_limit = THROTTLE_LIMIT if status == "throttle" else DEFAULT_LIMIT
        
        if request_count > current_limit:
            logger.info(f"Client {client_id} rate limited. Target limit: {current_limit}")
            raise HTTPException(status_code=429, detail=f"Too Many Requests. Current dynamic limit: {current_limit} per minute (Status: {status}).")
            
        return stats
        
    async def get_stats(self, client_id: str):
        """Retrieve recent statistics for a user for monitoring."""
        stats_str = await self.redis.get(f"stats:{client_id}")
        if stats_str:
            return json.loads(stats_str)
        return {"status": "No recent activity", "request_count": 0}
