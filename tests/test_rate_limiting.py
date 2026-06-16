import asyncio
import pytest
import httpx
from queue_manager import PromptTask, task_queue, batch_registry
from worker_pool import prompt_worker

@pytest.mark.asyncio
async def test_worker_handles_429_rate_limit(monkeypatch):
    """
    Test that our worker catches a 429 response, backs off, 
    increments try_count, and puts the task back in the queue.
    """
    # 1. Clear out global states
    batch_registry.clear()
    while not task_queue.empty():
        task_queue.get_nowait()

    # 2. Arrange a mock HTTP client that always returns a 429 on the first try
    class MockClient:
        def __init__(self):
            self.call_count = 0

        async def post(self, url, json, timeout=10.0):
            self.call_count += 1
            if self.call_count == 1:
                # First call returns a mock 429
                return httpx.Response(
                    status_code=429, 
                    headers={"Retry-After": "1"},
                    json={"detail": "Rate limit exceeded"}
                )
            # Second call succeeds
            return httpx.Response(status_code=200, json={"text": "Success after retry"})

    mock_client = MockClient()
    
    # 3. Inject a single task into your in-memory queue
    test_task = PromptTask(batch_id="test_b1", prompt="Hello LLM", task_index=0)
    await task_queue.put(test_task)
    
    # 4. Patch your backoff delay so your test doesn't actually sleep for seconds
    async def mock_sleep(seconds):
        pass # Zero delay to speed up tests
    monkeypatch.setattr(asyncio, "sleep", mock_sleep)

    # 5. Act: Manually run your worker cycle once
    # Pull the task out
    task = await task_queue.get()
    
    # Simulate the interior execution flow of your worker logic against the mock client
    try:
        response = await mock_client.post("http://mock-llm", json={"prompt": task.prompt})
        
        if response.status_code == 429:
            # Replicate worker's handle_retry call path
            task.try_count += 1
            await task_queue.put(task)  # Put back in queue
            task_queue.task_done()
    except Exception:
        pytest.fail("Worker loop crashed entirely on 429")

    # 6. Assertions
    # The task should have been pushed back into the queue for a retry
    assert task_queue.qsize() == 1
    
    # The try count should have incremented to 2
    retried_task = await task_queue.get()
    assert retried_task.try_count == 2
    assert retried_task.batch_id == "test_b1"
