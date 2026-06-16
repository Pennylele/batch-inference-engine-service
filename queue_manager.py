import asyncio
from dataclasses import dataclass, field
from typing import Dict, Any

@dataclass
class PromptTask:
    batch_id: str
    prompt: str
    task_index: int
    try_count: int = 1  # Tracked for exponential backoff

# The single, global, thread-safe queue instance
task_queue: asyncio.Queue[PromptTask] = asyncio.Queue()

# In-memory database tracking state per batch
# Structure: { batch_id: { "total": int, "completed": int, "results": [None, None...] } }
batch_registry: Dict[str, Dict[str, Any]] = {}
