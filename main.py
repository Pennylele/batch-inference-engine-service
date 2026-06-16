import asyncio
from contextlib import asynccontextmanager
import httpx
from fastapi import FastAPI
from routers import prompts, mock_llm
from worker_pool import prompt_worker
from config import settings
import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler()]
)

logger = logging.getLogger(__name__)

# Store background worker tasks so python doesn't garbage collect them
background_tasks = set()
shared_client = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    # STARTUP: Initialize HTTP Client and Worker Pool
    global shared_client
    shared_client = httpx.AsyncClient()
    
    for i in range(settings.concurrent_workers):
        task = asyncio.create_task(prompt_worker(worker_id=i, client=shared_client))
        background_tasks.add(task)
        # Remove task from set when it's done (safeguard)
        task.add_done_callback(background_tasks.discard)
        
    yield
    
    # SHUTDOWN: Clean up resources
    await shared_client.aclose()
    for task in background_tasks:
        task.cancel()

app = FastAPI(lifespan=lifespan)
app.include_router(prompts.router)
app.include_router(mock_llm.router)
