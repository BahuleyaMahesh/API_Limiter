from fastapi import FastAPI, Depends, Request, HTTPException
from pydantic import BaseModel
import asyncio
from app.limiter import AdaptiveRateLimiter, REDIS_URL

app = FastAPI(title="Adaptive Rate Limiter API", description="API showing ML-based dynamic rate limiting")
rate_limiter = AdaptiveRateLimiter(redis_url=REDIS_URL)

async def check_rate_limit(request: Request):
    """Dependency to check rate limit for each request."""
    # Using client host IP as the user identifier for simplicity.
    client_ip = request.client.host if request.client else "unknown"
    stats = await rate_limiter.check_request(client_ip)
    request.state.rate_limit_stats = stats
    return True

@app.get("/")
async def root():
    return {"message": "Adaptive Rate Limiter System is running"}

@app.get("/secure", dependencies=[Depends(check_rate_limit)])
async def secure_endpoint(request: Request):
    """A protected endpoint governed by the adaptive rate limiter."""
    return {
        "message": "Successfully accessed the secure endpoint.",
        "behavior_stats": request.state.rate_limit_stats
    }

@app.get("/stats")
async def get_stats(request: Request, client_id: str = None):
    """Retrieve usage statistics and anomaly score for a specified client or self."""
    ip = client_id or (request.client.host if request.client else "unknown")
    stats = await rate_limiter.get_stats(ip)
    return {"client_id": ip, "stats": stats}

class SimulateRequest(BaseModel):
    client_id: str = "test_user_123"
    count: int = 20
    interval_ms: int = 50

@app.post("/simulate")
async def simulate_traffic(sim_req: SimulateRequest):
    """
    Simulate traffic to observe adaptive behavior changes (Normal -> Throttle -> Block).
    """
    success = 0
    throttled_responses = 0
    blocked_responses = 0
    
    for _ in range(sim_req.count):
        try:
            stats = await rate_limiter.check_request(sim_req.client_id)
            if stats["status"] == "throttle":
                throttled_responses += 1
            else:
                success += 1
        except HTTPException as e:
            blocked_responses += 1
            
        # Simulate delay
        if sim_req.interval_ms > 0:
            await asyncio.sleep(sim_req.interval_ms / 1000.0)
            
    return {
        "simulation_results": {
            "client_id": sim_req.client_id,
            "requests_sent": sim_req.count,
            "success": success,
            "throttled_responses": throttled_responses,
            "blocked_or_429": blocked_responses,
            "final_stats": await rate_limiter.get_stats(sim_req.client_id)
        }
    }
