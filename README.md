# Token Factory Workshop

## 🔗 `bit.ly/4cCCNzV`

<kbd>
<img src="qrcode-workshop.png" width="300px">
</kbd>

---

## 📚 BioSpec Pipeline — Fine-Tuning & Agent Orchestration

This workshop demonstrates a **production-grade AI application** using Nebius Token Factory:

- **Fine-tune** a language model on biomedical specimen triage
- Build an **agentic pipeline** with structured JSON extraction and tool calling
- Orchestrate **robot delivery** of specimens to lab destinations

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    BioSpec Pipeline                          │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  Step 1: Data Generation                                    │
│  ┌──────────────────────────────────────────────────┐      │
│  │  step1_gen_data.py                               │      │
│  │  • Combine 13 hand-crafted examples              │      │
│  │  • Generate 80 synthetic examples                │      │
│  │  • Output: train.jsonl, val.jsonl (90/10 split) │      │
│  └──────────────────────────────────────────────────┘      │
│                           ↓                                  │
│  Step 2: Fine-Tune Launch                                  │
│  ┌──────────────────────────────────────────────────┐      │
│  │  step2_finetune.py                               │      │
│  │  • Upload train.jsonl & val.jsonl                │      │
│  │  • Launch LoRA fine-tune (Llama-3.1-8B)         │      │
│  │  • Save job ID: ft_job_id.txt                    │      │
│  │  ⏳ Training in background (~10-15 min)          │      │
│  └──────────────────────────────────────────────────┘      │
│       ↙                                    ↘                 │
│  Monitor                              Continue to Step 3     │
│  step2b_check_status.py               (don't wait)          │
│                                                              │
│  Step 3: Agent Orchestration (Parallel)                    │
│  ┌──────────────────────────────────────────────────┐      │
│  │  step3_agent.py — Two-Model Pipeline             │      │
│  │                                                   │      │
│  │  [A] Triage Model (70B → 8B when ready)          │      │
│  │      Free-text specimen → Structured JSON        │      │
│  │      • specimen_id, type, organ, urgency        │      │
│  │      • temperature, destination, handling       │      │
│  │                                                   │      │
│  │  [B] Reasoning Model (70B)                      │      │
│  │      Structured data → Tool-calling agent        │      │
│  │      • check_robot_status()                     │      │
│  │      • plan_route()                             │      │
│  │      • dispatch_robot()                         │      │
│  │      • notify_lab()                             │      │
│  │                                                   │      │
│  │  🤖 Agent loop orchestrates delivery             │      │
│  └──────────────────────────────────────────────────┘      │
│                           ↓                                  │
│  Output: Specimen delivered, lab notified                   │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

---

## 📋 Project Structure

```
.
├── step1_gen_data.py           # Data generation & JSONL creation
├── step2_finetune.py           # Upload files & launch fine-tune
├── step2b_check_status.py      # Monitor fine-tune progress
├── step3_agent.py              # Triage + agent orchestration
│
├── train.jsonl                 # Training examples (generated)
├── val.jsonl                   # Validation examples (generated)
├── ft_job_id.txt               # Fine-tune job ID (generated)
│
├── getting-started.md          # Setup & authentication
├── fine-tuning.md              # Fine-tuning documentation
├── structured-output.md        # JSON output patterns
├── tool-calling.md             # Function calling guide
└── README.md                   # This file
```

---

## 🚀 Quick Start

### Prerequisites

- **Python 3.12+** (recommended: use `uv` for project management)
- **Nebius Token Factory** account with API key
- **OpenAI Python library** (`openai>=1.0`)

### 1️⃣ Setup Environment

```bash
# Clone/navigate to project
cd token-factory-workshop

# Create virtual environment (optional but recommended)
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install openai python-dotenv pydantic

# Or with uv:
uv sync
```

### 2️⃣ Set API Key

```bash
# Set your Nebius Token Factory API key
export NEBIUS_API_KEY='your-api-key-here'

# Verify it's set
echo $NEBIUS_API_KEY
```

### 3️⃣ Run the Pipeline

```bash
# Step 1: Generate training data (~5 seconds)
python step1_gen_data.py

# Step 2: Upload & launch fine-tune (~30 seconds, trains in background)
python step2_finetune.py

# Step 2b (Optional): Monitor fine-tune progress
python step2b_check_status.py

# Step 3: Run agent pipeline (can start immediately, works with base model)
python step3_agent.py
```

---

## 📖 Detailed Usage

### Step 1: Generate Training Data

```bash
python step1_gen_data.py
```

**Output:**
```
Building dataset with 13 hand-crafted + 80 synthetic examples
✅ Wrote 83 training examples to train.jsonl
✅ Wrote 10 validation examples to val.jsonl

✅ Dataset complete: 83 train + 10 val
   Train/val ratio: 90.0%/10.0%
```

**What it does:**
- Combines 13 real biomedical specimen examples
- Generates 80 synthetic examples with random parameters (organs, urgencies, labs)
- Splits 90/10 into train/val sets
- Outputs JSONL files in OpenAI fine-tune format

**Customization:**
```python
# Generate more synthetic examples
build_dataset(n_synthetic=200)

# Use custom split ratio
build_dataset(n_synthetic=80, train_ratio=0.85)
```

---

### Step 2: Upload & Launch Fine-Tune

```bash
python step2_finetune.py
```

**Output:**
```
📤 Uploading training data...
   ✅ Train file ID: file-abc123
📤 Uploading validation data...
   ✅ Val file ID: file-def456

🚀 Starting LoRA fine-tune on Llama-3.1-8B-Instruct...
   ✅ Job ID: ftjob-xyz789
   Status: running

⏳ Fine-tuning running in background. Move to step3 NOW.
   Check status: python step2b_check_status.py ftjob-xyz789
```

**What it does:**
- Validates API key and input files
- Uploads train.jsonl and val.jsonl to Nebius
- Launches LoRA fine-tune job with hyperparameters:
  - Model: Llama-3.1-8B-Instruct
  - LoRA rank: 16
  - Alpha: 16
  - Epochs: 3
  - Batch size: 32
- Saves job ID to `ft_job_id.txt`

**Time estimate:** Training takes ~10-15 minutes

---

### Step 2b: Check Fine-Tune Status

```bash
# Check using saved job ID
python step2b_check_status.py

# Or pass job ID directly
python step2b_check_status.py ftjob-xyz789
```

**Output when training:**
```
Job ID: ftjob-xyz789
Status: running
Model: meta-llama/Llama-3.1-8B-Instruct
   Still training... check again in a minute.
   Estimated finish: 2026-03-15T14:30:00Z

Recent events:
  [2026-03-15T14:10:00Z] Job started
  [2026-03-15T14:12:00Z] Epoch 1/3 started
```

**Output when complete:**
```
Job ID: ftjob-xyz789
Status: succeeded
Model: meta-llama/Llama-3.1-8B-Instruct
✅ Fine-tuned model: meta-llama/Llama-3.1-8B-Instruct-LoRA:biospec-triage-xmsK

   Now deploy it! Use this model name in step3_agent.py:
   TRIAGE_MODEL = 'meta-llama/Llama-3.1-8B-Instruct-LoRA:biospec-triage-xmsK'
```

---

### Step 3: Run Agent Pipeline

```bash
python step3_agent.py
```

**Interactive prompt:**
```
Which scenario?
  [1] Fresh liver biopsy from IR suite 2, patient PT-8837...
  [2] FFPE tumor block from pathology, accession SP-2026-00144...
  [3] Routine blood draw, EDTA tube, oncology clinic 5F...
  [0] Custom input

> 1
```

**Pipeline execution:**
```
🧬🧬🧬...🧬🧬🧬
  BioSpec Agent — Specimen Delivery Pipeline
  Powered by Nebius Token Factory
🧬🧬🧬...🧬🧬🧬

============================================================
🧬 TRIAGE MODEL: meta-llama/Llama-3.3-70B-Instruct
============================================================
Input: Fresh liver biopsy from IR suite 2, patient PT-8837...

✅ Triage result (0.82s):
{
  "specimen_id": "SP-2026-00142",
  "type": "fresh_frozen",
  "organ": "liver",
  "urgency": "STAT",
  "time_sensitivity_min": 30,
  "required_temp_c": 4,
  "destination": "Gordan_Lab_4F_Rm412",
  "tests": ["RNA-seq", "PDX_engraftment"],
  "handling": "Keep on ice. Process within 30 min for RNA integrity."
}

============================================================
🤖 AGENT MODEL: meta-llama/Llama-3.3-70B-Instruct
============================================================

🧠 Agent reasoning (iter 1, 0.45s): Checking robot availability first...

🔧 Tool: check_robot_status({})
📋 Result: {"id": "UNITREE-G1-001", "location": "Pathology_3F", ...}

🧠 Agent reasoning (iter 2, 0.52s): Planning route to destination...

🔧 Tool: plan_route({"origin": "Pathology_3F", "destination": "Gordan_Lab_4F_Rm412", "urgency": "STAT"})
📋 Result: {"route": [...], "eta_min": 6, "priority_clearance": true}

🔧 Tool: dispatch_robot({...})
📋 Result: {"status": "dispatched", ...}

🔧 Tool: notify_lab({...})
📋 Result: {"status": "notified", ...}

============================================================
✅ PIPELINE COMPLETE
============================================================
   Triage model: meta-llama/Llama-3.3-70B-Instruct
   Triage latency: 0.82s
   Agent model: meta-llama/Llama-3.3-70B-Instruct
   Agent steps: 7
   Specimen: SP-2026-00142 → Gordan_Lab_4F_Rm412
   Urgency: STAT
```

---

## 🔧 Advanced Usage

### Custom Specimen Input

When running `step3_agent.py`, select option `[0]` for custom input:

```
> 0
Enter specimen description: Pleural fluid from thoracentesis, patient with lung cancer. Needs cytology and PDL1 IHC.
```

### Swap to Fine-Tuned Model

Once fine-tuning completes, update `step3_agent.py`:

```python
# Before (uses base 70B model for triage)
TRIAGE_MODEL = "meta-llama/Llama-3.3-70B-Instruct"

# After (uses your fine-tuned 8B model)
TRIAGE_MODEL = "meta-llama/Llama-3.1-8B-Instruct-LoRA:biospec-triage-xmsK"
```

**Benefits:**
- ✅ **Faster** - 8B model is 9x smaller than 70B
- ✅ **Cheaper** - Lower inference cost
- ✅ **Better** - Fine-tuned on your domain-specific data
- ✅ **Consistent** - Always produces valid JSON

### Generate More Data

```python
# In a new Python script or interactive session:
from step1_gen_data import build_dataset

# Generate 200 examples instead of default 80
build_dataset(n_synthetic=200)
```

### Monitoring & Debugging

All scripts now use Python's `logging` module. Control verbosity:

```bash
# Default: INFO level
python step3_agent.py

# Debug mode: capture detailed logs
python -c "
import logging
logging.basicConfig(level=logging.DEBUG)
exec(open('step3_agent.py').read())
"
```

---

## 🐛 Troubleshooting

### "NEBIUS_API_KEY not set"

```bash
# Set the environment variable
export NEBIUS_API_KEY='your-actual-key'

# Verify it's set
echo $NEBIUS_API_KEY  # Should output your key, not empty
```

### "train.jsonl not found"

Make sure you ran **step1** first:
```bash
python step1_gen_data.py
# Then proceed to step2
python step2_finetune.py
```

### "ft_job_id.txt not found"

Make sure you ran **step2** first:
```bash
python step2_finetune.py
# Then you can check status
python step2b_check_status.py
```

### API timeout or connection errors

- Check your internet connection
- Verify API key has correct permissions
- Try again in a moment (temporary service issue)

```bash
# Try with explicit timeout adjustment
python step3_agent.py
```

### Fine-tune job still running

This is normal! Fine-tuning takes ~10-15 minutes. You can:
- Check status: `python step2b_check_status.py`
- Continue to step3 with base model (70B for both)
- Swap to fine-tuned model later when ready

---

## 📊 Performance Expectations

| Step | Time | Notes |
|------|------|-------|
| step1_gen_data.py | ~5s | Data generation (local) |
| step2_finetune.py | ~30s | Upload + launch (10-15 min training) |
| step2b_check_status.py | ~2s | Status check |
| step3_agent.py (Triage) | ~0.8s | Single model inference |
| step3_agent.py (Agent) | ~2-3s | Agent loop with tool calls |
| **Total pipeline** | ~4-5s | End-to-end (when fine-tune ready) |

---

## 📚 Key Features

✅ **Production-Ready Code**
- Comprehensive error handling
- Type hints throughout
- Logging for debugging
- Input validation
- Graceful fallbacks

✅ **Modular Architecture**
- Separate functions for each concern
- Easy to test and extend
- Clear interfaces

✅ **Excellent Documentation**
- Full docstrings with Args/Returns/Raises
- Inline comments for complex logic
- Usage examples throughout

✅ **Real-World Use Case**
- Biomedical specimen triage
- Agentic task orchestration
- Tool calling & function composition

---

## 🔗 Additional Resources

- [Token Factory cookbook](https://github.com/nebius/token-factory-cookbook/)
- [Nebius Developer Hub](https://dev.nebius.com/)
- [OpenAI Python SDK](https://github.com/openai/openai-python)
- [Fine-tuning documentation](fine-tuning.md)
- [Tool calling guide](tool-calling.md)

---

## 💬 Community & Support

- **Nebius Discord:** [join link](https://discord.gg/sJvzdEDr)
- **Token Factory support:** [Discord channel](https://discord.com/channels/1222156136380235877/1387298727835861113)
- **Issues/feedback:** This repository

---

## 📝 Pointers

- Workshop run file (this one): `bit.ly/4cCCNzV`
- Slides: (coming)
- Community support @ Nebius Discord

---

## 🎓 Workshop Sections

### 0 — Getting Started
➡️ **[Getting Started Guide](getting-started.md)** - Setup & authentication

### 1 — Using Models
- [Explore Token Factory UI](explore-token-factory.md)
- [Structured Output](structured-output.md) - JSON from LLMs
- [Tool Calling](tool-calling.md) - Extend LLM capabilities
- [Search Agent with Tavily](tavily-search.md)

### 2 — Collecting Production Logs
➡️ **[Collecting Production Logs](collecting-production-logs.md)**

### 3 — Customizing Models
- [Fine-Tuning Models](fine-tuning.md)
- [Model Distillation](distillation.md)

### 4 — Deploy & Monitor
➡️ **[Dedicated Endpoints](dedicated-endpoints.md)**

### 5 — Coding Integrations
➡️ **[Coding Agents Integration](../../coding/README.md)**

### 6 — Fun & Experimental
- 🐍 **[Snake Game](../../fun/snake-game/README.md)** - LLM-controlled snakes
- 🪿 **[Pelican Bicycle](../../fun/pelican-riding-bicycle/README.md)** - Vibe benchmark

---

## 📄 License

Part of the [Token Factory cookbook](https://github.com/nebius/token-factory-cookbook/)

---

**Happy building! 🚀**
