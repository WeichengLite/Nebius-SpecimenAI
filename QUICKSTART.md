# Quick Start (5 minutes)

Get up and running with the BioSpec pipeline in 5 minutes.

---

## ⚡ TL;DR

```bash
# 1. Set API key
export NEBIUS_API_KEY='your-key'

# 2. Generate data
python step1_gen_data.py

# 3. Launch fine-tune
python step2_finetune.py

# 4. Run agent (works with base model immediately)
python step3_agent.py
```

---

## 📋 Step-by-Step

### 1️⃣ Prerequisites (1 min)

- Python 3.12+ installed
- Nebius Token Factory account
- API key ready

### 2️⃣ Environment Setup (1 min)

```bash
# Install dependencies
pip install openai python-dotenv

# Set API key
export NEBIUS_API_KEY='sk_...'

# Verify
echo $NEBIUS_API_KEY  # Should show your key
```

### 3️⃣ Generate Data (1 min)

```bash
python step1_gen_data.py
```

Output files:
- `train.jsonl` - 83 training examples
- `val.jsonl` - 10 validation examples

### 4️⃣ Launch Fine-Tune (1 min)

```bash
python step2_finetune.py
```

Saves job ID to `ft_job_id.txt`. Training runs in background (~10-15 min).

### 5️⃣ Run Agent (1 min)

```bash
python step3_agent.py
```

Select a scenario, watch the agent execute!

---

## 🎯 What Just Happened?

1. **Generated** biomedical specimen examples (synthetic data)
2. **Uploaded** training data to Nebius
3. **Launched** fine-tune job (Llama-3.1-8B, LoRA)
4. **Executed** agentic pipeline:
   - Parsed specimen description
   - Planned robot delivery route
   - Executed delivery steps
   - Notified receiving lab

---

## 📊 Expected Output

```
✅ Triage result (0.82s):
{
  "specimen_id": "SP-2026-00142",
  "type": "fresh_frozen",
  "organ": "liver",
  "urgency": "STAT",
  "destination": "Gordan_Lab_4F_Rm412",
  ...
}

🧠 Agent reasoning: Checking robot availability...
🔧 Tool: check_robot_status()
📋 Result: {"id": "UNITREE-G1-001", ...}

... (more tool calls) ...

✅ PIPELINE COMPLETE
```

---

## 🚀 What's Next?

After you've run the basic pipeline:

1. **Understand the code** → Read [README.md](README.md)
2. **Deep dive** → Check [DEVELOPMENT.md](DEVELOPMENT.md)
3. **Customize** → Modify specimen types, lab names, etc.
4. **Deploy** → Use fine-tuned model in production

---

## ❓ Troubleshooting

| Issue | Solution |
|-------|----------|
| "API key not set" | `export NEBIUS_API_KEY='your-key'` |
| "train.jsonl not found" | Run `python step1_gen_data.py` first |
| "Connection error" | Check internet, verify API key |
| "Still training?" | Normal, takes 10-15 min. Check: `python step2b_check_status.py` |

---

## 📚 Full Documentation

- [README.md](README.md) - Complete guide
- [DEVELOPMENT.md](DEVELOPMENT.md) - Code standards & architecture
- [fine-tuning.md](fine-tuning.md) - Fine-tuning details
- [tool-calling.md](tool-calling.md) - Function calling guide

---

**That's it! You now have a working AI agent pipeline. 🎉**
