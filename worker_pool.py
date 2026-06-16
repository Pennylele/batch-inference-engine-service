import asyncio
import httpx
from config import settings
from queue_manager import task_queue, PromptTask, batch_registry
import logging

logger = logging.getLogger(__name__)

async def prompt_worker(worker_id: int, client: httpx.AsyncClient):
    """A persistent background consumer loop."""
    logger.info(f"Worker {worker_id} started.")
    
    while True:
        # 1. Pull a task from the queue. This blocks asynchronously until a task is available.
        task = await task_queue.get()
        
        try:
            logger.info(f"[Worker {worker_id}] Processing {task.batch_id} - Prompt #{task.task_index}")
            
            response = await client.post(settings.mock_llm_url, json={"prompt": task.prompt}, timeout=10.0)
            
            # Handle Rate Limiting (429) or Server Errors (5xx)
            if response.status_code == 429 or response.status_code >= 500:
                await handle_retry(task, f"HTTP Status {response.status_code}")
                continue
                
            response.raise_for_status()
            inference_data = response.json()
            
            # --- AGGREGATION LOGIC ---
            batch = batch_registry.get(task.batch_id)
            if batch:
                # Save the inference result at its original upload position (maintains order)
                batch["results"][task.task_index] = {
                    "prompt": task.prompt,
                    "inference": inference_data["text"],
                    "status": "success"
                }
                batch["completed"] += 1
                
        except Exception as exc:
            # If a task completely fails after all retries, log it in the structure
            batch = batch_registry.get(task.batch_id)
            if batch:
                batch["results"][task.task_index] = {
                    "prompt": task.prompt,
                    "error": str(exc),
                    "status": "failed"
                }
                batch["completed"] += 1
        finally:
            task_queue.task_done()

async def handle_retry(task: PromptTask, error_msg: str):
    """Manages internal exponential backoff and re-queuing."""
    if task.try_count >= settings.max_retries:
        logger.error(f"❌ Task {task.batch_id} [{task.task_index}] failed permanently after {settings.max_retries} attempts.")
        batch_registry[f"{task.batch_id}_{task.task_index}"] = {"status": "failed", "error": error_msg}
        return

    # Calculate backoff: 2, 4, 8 seconds...
    backoff_delay = 2 ** task.try_count
    logger.warning(f"⚠️ Task failed ({error_msg}). Retrying attempt #{task.try_count + 1} in {backoff_delay}s...")
    
    task.try_count += 1
    
    # Wait in the background, then stick it back into the queue
    async def re_enqueue():
        await asyncio.sleep(backoff_delay)
        await task_queue.put(task)
        
    asyncio.create_task(re_enqueue())
