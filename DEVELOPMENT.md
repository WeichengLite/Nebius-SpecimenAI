# Development Guide

This document outlines the code quality standards, architecture, and best practices for the BioSpec pipeline project.

---

## 🏆 Code Quality Standards

All code in this project follows production-grade standards:

### Type Hints
All functions must have complete type hints:

```python
from typing import Dict, List, Tuple, Any, Optional

def triage_specimen(text: str) -> Tuple[Dict[str, Any], float]:
    """Extract triage data from specimen description."""
    pass
```

### Docstrings
Use Google-style docstrings with Args, Returns, and Raises sections:

```python
def upload_training_files(
    train_path: str = "train.jsonl",
    val_path: str = "val.jsonl"
) -> Tuple[str, str]:
    """Upload training and validation files to Nebius Token Factory.

    Args:
        train_path: Path to training JSONL file.
        val_path: Path to validation JSONL file.

    Returns:
        Tuple of (train_file_id, val_file_id).

    Raises:
        FileNotFoundError: If input files don't exist.
        APIError: If file upload fails.
    """
```

### Error Handling

**✅ DO:**
- Catch specific exceptions (`APIError`, `FileNotFoundError`, `IOError`)
- Provide meaningful error messages
- Log errors before re-raising
- Use fallback mechanisms for recoverable errors

**❌ DON'T:**
- Use bare `except:` clauses
- Silently fail without logging
- Swallow exceptions that should be propagated
- Ignore connection or timeout errors

```python
# ✅ Good
try:
    response = client.chat.completions.create(...)
except APIConnectionError as e:
    logger.error(f"Connection error: {e}")
    raise
except APIError as e:
    logger.error(f"API error: {e}")
    raise
```

### Logging

Use Python's `logging` module instead of `print()`:

```python
import logging

logger = logging.getLogger(__name__)

logger.info("📤 Uploading files...")
logger.error("❌ Connection failed")
logger.warning("⚠️ Retrying...")
```

**Why:**
- Structured logging for production monitoring
- Easy to control verbosity
- Integrates with logging aggregation systems
- Supports different output formats

### File Handling

Always use context managers:

```python
# ✅ Good - file is guaranteed to close
with open("train.jsonl", "rb") as f:
    train_file = client.files.create(file=f, purpose="fine-tune")

# ❌ Bad - file may not close if exception occurs
f = open("train.jsonl", "rb")
train_file = client.files.create(file=f, purpose="fine-tune")
```

### Input Validation

Validate all external inputs:

```python
def build_dataset(n_synthetic: int = 80, train_ratio: float = 0.9) -> Tuple[int, int]:
    """Build training + validation JSONL files.

    Raises:
        ValueError: If n_synthetic < 0 or train_ratio not in (0, 1).
    """
    if n_synthetic < 0:
        raise ValueError(f"n_synthetic must be >= 0, got {n_synthetic}")
    if not 0 < train_ratio < 1:
        raise ValueError(f"train_ratio must be in (0, 1), got {train_ratio}")
```

---

## 🏗️ Architecture Decisions

### Two-Model Agentic Pipeline

**Triage Model** (Fast structured extraction)
- Purpose: Parse free-text into JSON
- Default: Llama-3.1-8B or Llama-3.3-70B
- When fine-tuned: Use custom 8B model (9x faster, cheaper)
- Temperature: 0.1 (deterministic, reproducible)

**Reasoning Model** (Tool-calling orchestration)
- Purpose: Plan and execute multi-step operations
- Always: Llama-3.3-70B-Instruct (reasoning capability)
- Temperature: 0.7 (balanced creative/deterministic)
- Max iterations: 8 (prevent infinite loops)

**Why separate models:**
- Triage: fast, deterministic, domain-specific
- Reasoning: flexible, planning, tool orchestration
- Cost-optimized: small 8B for routine tasks, 70B for complex planning

### Modular Function Design

Each file has clear responsibilities:

| File | Responsibility | Functions |
|------|-----------------|-----------|
| `step1_gen_data.py` | Data generation | `generate_synthetic_example()`, `build_dataset()` |
| `step2_finetune.py` | Upload & launch | `upload_training_files()`, `launch_fine_tune()`, `save_job_id()` |
| `step2b_check_status.py` | Status monitoring | `get_job_id()`, `check_job_status()` |
| `step3_agent.py` | Orchestration | `triage_specimen()`, `agent_deliver()`, `run_tool()`, `run_biospec()` |

**Benefits:**
- Easy to test each function in isolation
- Clear interfaces between components
- Reusable functions across scripts

---

## 🧪 Testing Strategy

### Unit Tests (Future)

Test individual functions with mocked dependencies:

```python
# Example: test triage_specimen
def test_triage_specimen_valid_input(monkeypatch):
    """Test triage with valid specimen text."""
    # Mock API response
    mock_response = Mock()
    mock_response.choices[0].message.content = '{"specimen_id": "SP-123", ...}'
    monkeypatch.setattr(client, "chat.completions.create", Mock(return_value=mock_response))

    triage, latency = triage_specimen("Fresh liver biopsy...")
    assert triage["specimen_id"] == "SP-123"
    assert latency > 0
```

### Integration Tests (Manual)

Run the full pipeline end-to-end:

```bash
python step1_gen_data.py
python step2_finetune.py
python step2b_check_status.py  # Wait for fine-tune
python step3_agent.py
```

### Error Scenario Testing

Test with edge cases:
- Empty specimen text
- Malformed JSON response
- Network timeout
- Missing required fields
- Invalid API key

---

## 📈 Monitoring & Observability

### Logging Levels

```python
logger.debug("Detailed diagnostic info")
logger.info("General informational message")  # Default level
logger.warning("⚠️  Warning - recoverable issue")
logger.error("❌ Error - operation failed")
logger.critical("🔴 Critical - system failure")
```

### Key Metrics to Monitor

1. **Triage Performance**
   - Latency (target: <1s)
   - JSON parse success rate (target: 100%)
   - Required field coverage

2. **Agent Loop**
   - Iterations per specimen (target: 4-6)
   - Total execution time (target: <5s)
   - Tool call success rate (target: 100%)

3. **Fine-Tune Progress**
   - Training loss curve
   - Validation accuracy
   - Time to completion

---

## 🔄 Improvement Workflow

### Adding New Features

1. **Plan first** - Discuss architecture
2. **Write tests** - Test-driven development
3. **Implement** - Follow code standards
4. **Document** - Update docstrings & README
5. **Review** - Code review with team

### Making Changes

1. **Validate impact** - Check all dependent code
2. **Add error handling** - Consider failure modes
3. **Test edge cases** - Invalid inputs, timeouts, API errors
4. **Update documentation** - Keep README/docstrings in sync
5. **Commit message** - Clear, descriptive

Example:
```
Add timeout parameter to API calls

- Default timeout: 60 seconds
- Configurable per call
- Logs timeout errors clearly
- Prevents hanging requests

Fixes: #42
```

---

## 🚀 Performance Optimization

### Current Bottlenecks

1. **API latency** (~0.8-1.5s per call)
   - Unavoidable (network)
   - Mitigation: parallel calls where possible

2. **Fine-tuning time** (~10-15 min)
   - Expected (training)
   - Mitigation: larger batch sizes

3. **Agent iterations** (4-6 per specimen)
   - Acceptable (complex reasoning)
   - Mitigation: better prompts, chain-of-thought

### Optimization Ideas

- **Batch processing**: Process multiple specimens together
- **Caching**: Cache common specimen types
- **Model quantization**: Use quantized models for faster inference
- **Parallel tool calls**: Execute independent tools simultaneously
- **Prompt optimization**: Reduce token count while maintaining accuracy

---

## 🔐 Security Best Practices

### API Keys

**✅ DO:**
- Use environment variables (`NEBIUS_API_KEY`)
- Set timeouts to prevent hanging
- Log API errors without exposing keys
- Validate all API responses

**❌ DON'T:**
- Hard-code API keys in source code
- Log raw API requests/responses
- Trust untrusted JSON without validation
- Skip rate limiting

```python
# ✅ Secure
api_key = os.environ.get("NEBIUS_API_KEY")
if not api_key:
    logger.error("API key not set")
    sys.exit(1)

# ❌ Insecure
api_key = "sk_live_..."  # Hard-coded!
```

### Input Validation

Always validate user input:

```python
# Validate specimen text
if not text or not text.strip():
    raise ValueError("Specimen text cannot be empty")

# Validate numeric ranges
if n_synthetic < 0:
    raise ValueError(f"Invalid count: {n_synthetic}")

# Validate choices
if choice not in ["0", "1", "2", "3"]:
    logger.error("Invalid selection")
    sys.exit(1)
```

---

## 📚 Code Structure Reference

### Typical Function Layout

```python
def my_function(arg1: str, arg2: int = 10) -> Dict[str, Any]:
    """Brief one-line description.

    Longer explanation of what this function does,
    including relevant context and use cases.

    Args:
        arg1: Description of arg1.
        arg2: Description of arg2 (default: 10).

    Returns:
        Description of return value structure.

    Raises:
        ValueError: When inputs are invalid.
        APIError: When API calls fail.
    """
    # Input validation
    if not arg1:
        raise ValueError("arg1 cannot be empty")

    # Implementation
    logger.info(f"Processing {arg1}...")
    try:
        result = expensive_operation(arg1, arg2)
    except SpecificError as e:
        logger.error(f"Operation failed: {e}")
        raise

    # Return
    logger.info("Operation completed")
    return result
```

---

## 🛠️ Common Tasks

### Running with Debug Output

```bash
python -c "
import logging
logging.basicConfig(level=logging.DEBUG)
exec(open('step3_agent.py').read())
"
```

### Testing with Custom Parameters

```python
# Test fine-tuning with smaller dataset
python -c "
from step1_gen_data import build_dataset
build_dataset(n_synthetic=10)  # Small test set
"

# Then: python step2_finetune.py
```

### Inspecting JSONL Format

```bash
# Show first training example
head -1 train.jsonl | python -m json.tool

# Count total examples
wc -l train.jsonl
```

### Checking API Quota/Usage

Monitor via [Token Factory dashboard](https://tokenfactory.nebius.com/)

---

## 📋 Pre-Commit Checklist

Before committing changes:

- [ ] All type hints present
- [ ] All docstrings complete
- [ ] Error handling added
- [ ] Logging used instead of print
- [ ] No hard-coded secrets
- [ ] File operations use context managers
- [ ] Input validation present
- [ ] README updated if needed
- [ ] No bare `except:` clauses
- [ ] Code follows Google style guide

---

## 🔗 Related Documentation

- [README.md](README.md) - User guide & setup
- [fine-tuning.md](fine-tuning.md) - Fine-tuning details
- [tool-calling.md](tool-calling.md) - Function calling guide
- [structured-output.md](structured-output.md) - JSON extraction patterns

---

## 💡 Design Principles

1. **Clarity over cleverness** - Code should be easy to understand
2. **Fail loudly** - Don't silently ignore errors
3. **Validate early** - Check inputs at system boundaries
4. **Log comprehensively** - Provide clear traces for debugging
5. **Type everything** - Type hints catch bugs and improve IDE support
6. **Document thoroughly** - Future maintainers will thank you
7. **Test edge cases** - Consider what could go wrong
8. **Optimize last** - Only optimize after measuring bottlenecks

---

**For questions or improvements, please open an issue or PR!**
