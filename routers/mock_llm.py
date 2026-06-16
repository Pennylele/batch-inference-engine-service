import asyncio
import time
from fastapi import APIRouter, Response, HTTPException, status
from pydantic import BaseModel

router = APIRouter()

# Simple Token Bucket state
class RateLimiterState:
    def __init__(self, max_tokens: int, refill_rate_per_sec: float):
        self.max_tokens = max_tokens
        self.refill_rate = refill_rate_per_sec
        self.tokens = float(max_tokens)
        self.last_check = time.time()

    def allow_request(self) -> bool:
        now = time.time()
        elapsed = now - self.last_check
        self.last_check = now
        
        # Refill tokens based on time passed
        self.tokens = min(self.max_tokens, self.tokens + (elapsed * self.refill_rate))
        
        if self.tokens >= 1.0:
            self.tokens -= 1.0
            return True
        return False

# Enforce: Max 3 bursts, refills at 1 token per second
limiter = RateLimiterState(max_tokens=3, refill_rate_per_sec=1.0)

class PromptPayload(BaseModel):
    prompt: str

@router.post("/mock-llm")
async def mock_llm_inference(payload: PromptPayload, response: Response):
    # Check rate limit status
    if not limiter.allow_request():
        response.headers["Retry-After"] = "2"  # Tell worker to wait 2 seconds
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded. Try again later."
        )
        
    # Simulate LLM generation latency (e.g., 200ms)
    await asyncio.sleep(0.2)
    
    return {
        "text": f"Mock response to: '{payload.prompt}'",
        "usage": {"prompt_tokens": len(payload.prompt), "completion_tokens": 10}
    }
