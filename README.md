# Batch Inference Engine

A high-throughput, optimized batch inference engine designed for running large-scale model predictions efficiently. This engine maximizes hardware utilization (GPU/CPU) through dynamic batching, asynchronous I/O, and parallel processing.

## 🚀 Features

* **Dynamic Batching:** Automatically groups individual inference requests into optimal batch sizes.
* **Asynchronous I/O:** Non-blocking data loading and result saving for maximum throughput.
* **Configurable Pipelines:** Fine-tune batch sizes, timeouts, and worker threads via YAML or environment variables.

## 🛠️ Architecture

```text
[ Data Input ] ──> [ Async Queue ] ──> [ Dynamic Batcher ] ──> [ Inference Engine ] ──> [ Results Writer ]
```

## 📦 Installation

Clone the repository and install the required dependencies:

```bash
git clone https://github.com
cd batch-inference-engine
pip install -r requirements.txt
```

## ⚙️ Configuration

Modify `.env` to adjust the engine parameters for your hardware:


```
workers=4                           # Number of data loading workers
mock_llm_url="http://127.0.0"       # mock_llm endpoint to test rate limiting logic
MAX_RETRIES=3                       # max retries for the requests
```

## 💻 Usage

### 1. Start the Inference Engine/backend service

Run the main execution script by pointing it to your data directory and model path:

```bash
fastapi run dev main.py
```

### 2. Test APIs on /docs
Once the FastAPI server starts, one can go to http://127.0.0.1:8000/docs to test below 2 API endpoints:
- /upload-prompts # asynchronous prompt processing
- /mock-llm # rate-limiting mock llm

To run unit tests, go to the root dir, and run `python -m pytest`

### 3. ## 🔀 Concurrency Design

The engine uses an asynchronous, producer-consumer architecture to decouple data ingestion from model execution. This prevents the GPU from idling while waiting for slow network or disk I/O.

```text
[ Producers ] ──( File Upload )──>  [ Async asyncio.Queue ]
                                                      │
                                                      ▼
[ Batcher Thread ] <──( Checks Queue Size / Timeout )─┘
        │
        ▼ (Accumulates optimal batch)
[ Inference Worker ] ──( Synchronous GPU execution )──> [ Async Result Writers ]
```

### ⚙️ How It Works

* **Non-Blocking Ingestion (Producers):** Incoming inference requests are handled asynchronously by an event loop (`asyncio`) and instantly pushed into a thread-safe `asyncio.Queue`.
* **Dynamic Batcher (Coordinator):** A dedicated background worker continuously monitors the queue. It triggers a batch inference when **either** condition is met:
  1. The queue depth reaches `BATCH_SIZE`.
  2. The elapsed time since the first item arrived hits `MAX_WAIT_MS` (prevents indefinite stalling).
* **Model Execution (Consumer):** Once a batch is formed, the batcher hands it off to the model runner. To maximize processing speed and prevent GIL (Global Interpreter Lock) bottlenecks, inference is offloaded to a background execution thread.
* **Asynchronous Response Delivery:** Results are yielded back asynchronously, allowing the client to receive answers without blocking new incoming requests.


