import json
import uuid
from fastapi import APIRouter, UploadFile, File, HTTPException, status
from queue_manager import task_queue, PromptTask

router = APIRouter()

@router.post("/upload-prompts", status_code=status.HTTP_202_ACCEPTED)
async def upload_prompts(file: UploadFile = File(...)):
    # 1. Enforce JSON file extension safeguard
    if not file.filename.endswith('.json'):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid file format. Please upload a valid .json file."
        )

    # 2. Read file contents into memory
    contents = await file.read()
    
    # 3. Parse and validate JSON structure
    try:
        data = json.loads(contents.decode("utf-8"))
    except json.JSONDecodeError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Malformed JSON file. Could not parse contents."
        )
        
    # 4. Strict Type Check: Must be a JSON Array (Python List)
    if not isinstance(data, list):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid JSON structure. Root element must be a JSON Array (e.g., ['prompt1', 'prompt2'])."
        )
        
    # 5. Clean and isolate non-empty string prompts
    prompts = [str(p).strip() for p in data if p and str(p).strip()]
    
    if not prompts:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The provided JSON array contains no valid or non-empty prompts."
        )
    
    # 6. Generate Tracker and dispatch to internal Worker Queue
    batch_id = str(uuid.uuid4())[:8]
    
    for index, prompt in enumerate(prompts):
        task = PromptTask(batch_id=batch_id, prompt=prompt, task_index=index)
        await task_queue.put(task)
        
    return {
        "status": "accepted",
        "batch_id": batch_id,
        "total_prompts": len(prompts),
        "message": "JSON array successfully parsed. Processing started internally."
    }
