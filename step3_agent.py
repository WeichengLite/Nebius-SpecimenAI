"""
Step 3: BioSpec Agent — Two-Model Agentic Pipeline

Architecture:
  - TRIAGE MODEL (fine-tuned Llama-8B): fast structured JSON extraction
  - REASONING MODEL (Llama-70B): agentic planning with function calling

Build this WHILE step2 fine-tunes in background.
Start with the 70B for both. When fine-tune completes, swap in your 8B for triage.

Pipeline Flow:
  1. Load & validate environment (API key)
  2. Parse specimen text → extract structured triage data
  3. Use agent loop to orchestrate delivery:
     - Check robot status
     - Plan route to destination
     - Dispatch robot with specimen
     - Notify receiving lab
  4. Summarize execution trace
"""

# ═══════════════════════════════════════════════════════════════════════════
# IMPORTS & ENVIRONMENT SETUP
# ═══════════════════════════════════════════════════════════════════════════

import os
import sys
import json
import time
import logging
from typing import Dict, List, Tuple, Any

# Import OpenAI client with error handling
try:
    from openai import OpenAI, APIError, APIConnectionError, RateLimitError, Timeout
except ImportError:
    print("❌ Error: openai library not installed. Run: pip install openai")
    sys.exit(1)

# Configure logging: use structured format for production readiness
logging.basicConfig(
    level=logging.INFO,
    format='%(message)s'
)
logger = logging.getLogger(__name__)

# ═══════════════════════════════════════════════════════════════════════════
# ENVIRONMENT VALIDATION & CLIENT INITIALIZATION
# ═══════════════════════════════════════════════════════════════════════════

# Validate that required API key is set before proceeding
# This prevents deep-in-execution failures with cryptic API error messages
api_key = os.environ.get("NEBIUS_API_KEY")
if not api_key:
    logger.error(
        "❌ Error: NEBIUS_API_KEY environment variable not set\n"
        "   Set it with: export NEBIUS_API_KEY='your-api-key'"
    )
    sys.exit(1)

# Initialize OpenAI client with Nebius Token Factory as backend
client = OpenAI(
    base_url="https://api.tokenfactory.nebius.com/v1/",
    api_key=api_key,
    timeout=60.0,  # 60 second timeout for API calls
)

# ═══════════════════════════════════════════════════════════════════════════
# CONFIGURATION & PROMPTS
# ═══════════════════════════════════════════════════════════════════════════

# Model selection: Start with 70B for both, swap triage to fine-tuned 8B when ready
# The 8B model will be 9x faster and more cost-effective after fine-tuning
TRIAGE_MODEL = "meta-llama/Llama-3.3-70B-Instruct"
# TRIAGE_MODEL = "meta-llama/Llama-3.1-8B-Instruct-LoRA:biospec-triage-YOUR-SUFFIX"
AGENT_MODEL = "meta-llama/Llama-3.3-70B-Instruct"

# Agent loop parameters - tuned for biomedical specimen delivery
MAX_AGENT_ITERATIONS = 8         # Maximum steps to prevent infinite loops
AGENT_TEMPERATURE = 0.7          # Balanced creativity/determinism for planning
TRIAGE_TEMPERATURE = 0.1         # Very deterministic for JSON output consistency

# System prompts define the model's role and behavior
# Keep these concise to reduce token usage while maintaining clarity
TRIAGE_SYSTEM = """You are BioSpec Triage, a biomedical specimen triage AI. Given a free-text description of a lab specimen, output ONLY valid JSON:
{"specimen_id": str, "type": str, "organ": str, "urgency": "STAT"|"URGENT"|"ROUTINE", "time_sensitivity_min": int, "required_temp_c": int, "destination": str, "tests": [str], "handling": str}
No explanation. JSON only."""

AGENT_SYSTEM = """You are BioSpec Agent, controlling specimen delivery at a cancer research hospital. You receive structured triage data and must use tools to complete delivery. Be concise. Use tools in logical order: check status → plan route → dispatch → notify."""

# ═══════════════════════════════════════════════════════════════════════════
# TOOL DEFINITIONS FOR FUNCTION CALLING
# ═══════════════════════════════════════════════════════════════════════════

# These tool definitions tell the LLM what functions it can call
# Each tool has a name, description, and parameter schema for validation
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "check_robot_status",
            "description": "Check Unitree robot location, battery, and availability.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "plan_route",
            "description": "Plan route from origin to destination. Returns path, ETA, and any alerts.",
            "parameters": {
                "type": "object",
                "properties": {
                    "origin": {"type": "string"},
                    "destination": {"type": "string"},
                    "urgency": {"type": "string", "enum": ["STAT", "URGENT", "ROUTINE"]},
                },
                "required": ["origin", "destination"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "dispatch_robot",
            "description": "Send robot with specimen along planned route.",
            "parameters": {
                "type": "object",
                "properties": {
                    "route": {"type": "array", "items": {"type": "string"}},
                    "specimen_id": {"type": "string"},
                    "temp_requirement_c": {"type": "integer"},
                },
                "required": ["route", "specimen_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "notify_lab",
            "description": "Alert receiving lab about incoming specimen.",
            "parameters": {
                "type": "object",
                "properties": {
                    "lab": {"type": "string"},
                    "specimen_id": {"type": "string"},
                    "eta_min": {"type": "integer"},
                    "handling": {"type": "string"},
                },
                "required": ["lab", "specimen_id", "eta_min"],
            },
        },
    },
]

# ═══════════════════════════════════════════════════════════════════════════
# HELPER FUNCTIONS: VALIDATION & LOGGING
# ═══════════════════════════════════════════════════════════════════════════

def validate_text_input(text: str, field_name: str = "text") -> None:
    """Validate that text input is non-empty and meaningful.

    Helps catch issues early with clear error messages.

    Args:
        text: Text to validate
        field_name: Name of field for error message

    Raises:
        ValueError: If text is empty or only whitespace
    """
    if not text or not text.strip():
        raise ValueError(f"{field_name} cannot be empty or whitespace")


def validate_required_fields(data: Dict[str, Any], required: List[str]) -> None:
    """Validate that required fields exist in a dictionary.

    Args:
        data: Dictionary to check
        required: List of required field names

    Raises:
        ValueError: If any required fields are missing with details
    """
    missing = [f for f in required if f not in data or data[f] is None]
    if missing:
        raise ValueError(f"Missing required fields: {', '.join(missing)}")


def log_section(title: str, model: str = "") -> None:
    """Log a formatted section header for readability.

    Args:
        title: Section title
        model: Optional model name to display
    """
    logger.info(f"\n{'='*60}")
    if model:
        logger.info(f"{'='*60} {title}: {model}")
    else:
        logger.info(f"{title}")
    logger.info(f"{'='*60}")


# ═══════════════════════════════════════════════════════════════════════════
# TOOL EXECUTION: MOCK IMPLEMENTATIONS
# ═══════════════════════════════════════════════════════════════════════════

def run_tool(name: str, args: Dict[str, Any]) -> Dict[str, Any]:
    """Execute a tool backend (mock implementation).

    Simulates robot logistics operations: status checks, route planning,
    dispatch, and lab notification.

    This is a mock implementation for demonstration. In production, these would
    call actual robot APIs, delivery systems, and notification services.

    Args:
        name: Name of the tool function to execute.
        args: Arguments dict for the tool.

    Returns:
        Dict with tool execution result or error info.
        - On success: {"status": "...", other fields...}
        - On error: {"error": "error message"}

    Raises:
        ValueError: If required arguments are missing (caught internally)
    """
    try:
        # Tool 1: Check robot status (no args required)
        if name == "check_robot_status":
            # Simulated robot status - in production, queries actual robot
            return {
                "id": "UNITREE-G1-001",
                "location": "Pathology_3F",
                "battery_pct": 78,
                "status": "idle",
                "compartment_temp_c": 4
            }

        # Tool 2: Plan route from origin to destination
        elif name == "plan_route":
            dest = args.get("destination")
            urgency = args.get("urgency", "ROUTINE")
            # Note: origin defaults to Pathology_3F in real implementation

            # Validate required args
            if not dest:
                raise ValueError("Missing required argument: 'destination'")

            # Mock route database - maps destination lab to path and ETA
            routes = {
                "Gordan_Lab_4F_Rm412": (
                    ["Pathology_3F", "Hallway_3F", "Elevator_A", "Hallway_4F", "Gordan_Lab_4F_Rm412"],
                    6  # ETA in minutes
                ),
                "Clinical_Lab_2F": (
                    ["Pathology_3F", "Hallway_3F", "Elevator_A", "Hallway_2F", "Clinical_Lab_2F"],
                    8
                ),
                "Genomics_Core_4F_Rm408": (
                    ["Pathology_3F", "Hallway_3F", "Elevator_A", "Hallway_4F", "Genomics_Core_4F_Rm408"],
                    5
                ),
            }

            # Get route, or fallback to generic path
            path, eta = routes.get(dest, (["Pathology_3F", "Main_Corridor", dest], 10))
            result = {"route": path, "eta_min": eta, "distance_m": eta * 30}

            # STAT specimens get priority clearance (elevator hold, hallway priority)
            if urgency == "STAT":
                result["priority_clearance"] = True
                result["note"] = "STAT: elevator hold requested, hallway priority active"

            return result

        # Tool 3: Dispatch robot to destination
        elif name == "dispatch_robot":
            specimen_id = args.get("specimen_id")
            if not specimen_id:
                raise ValueError("Missing required argument: 'specimen_id'")

            # In production, this would actually start the robot and return tracking info
            return {
                "status": "dispatched",
                "specimen_id": specimen_id,
                "message": "Unitree G1 en route. Compartment sealed and cooled."
            }

        # Tool 4: Notify receiving lab about incoming specimen
        elif name == "notify_lab":
            lab = args.get("lab")
            specimen_id = args.get("specimen_id")
            eta_min = args.get("eta_min")

            # Validate all required args are present
            if not all([lab, specimen_id, eta_min]):
                raise ValueError(
                    "Missing required arguments: 'lab', 'specimen_id', 'eta_min'"
                )

            # In production, this would send email/SMS/API notification to lab
            return {
                "status": "notified",
                "lab": lab,
                "message": f"Lab alerted. Specimen {specimen_id} arriving in ~{eta_min} min."
            }

        # Unknown tool name - should not happen if tool definitions are correct
        else:
            return {"error": f"Unknown tool: {name}"}

    except ValueError as e:
        # Validation errors (missing args, invalid input)
        logger.error(f"❌ Tool argument error: {e}")
        return {"error": str(e)}
    except Exception as e:
        # Unexpected errors during tool execution
        logger.error(f"❌ Tool execution error: {e}")
        return {"error": f"Tool execution failed: {e}"}


# ═══════════════════════════════════════════════════════════════════════════
# STEP 1: SPECIMEN TRIAGE
# ═══════════════════════════════════════════════════════════════════════════

def triage_specimen(text: str) -> Tuple[Dict[str, Any], float]:
    """Extract structured triage data from specimen description.

    Calls the triage model to parse free-text specimen descriptions into
    structured JSON with specimen metadata, urgency, handling requirements.

    The triage model should output ONLY JSON with no explanation, making
    parsing reliable and token-efficient.

    Args:
        text: Free-text specimen description.

    Returns:
        Tuple of (triage_dict, latency_seconds) where:
        - triage_dict: Contains specimen_id, type, organ, urgency,
          time_sensitivity_min, required_temp_c, destination, tests, handling
        - latency_seconds: Model inference time

    Raises:
        APIError: If API call fails (connection, timeout, rate limit)
        ValueError: If response is empty or unrecoverable
    """
    # Validate input early
    validate_text_input(text, "Specimen text")

    # Log start of triage step
    log_section("🧬 TRIAGE MODEL", TRIAGE_MODEL)
    logger.info(f"Input: {text[:100]}...")

    # Time the API call to measure performance
    t0 = time.time()

    try:
        # Call the triage model with the specimen description
        # max_tokens=500 is sufficient for JSON output
        # temperature=0.1 ensures consistent, deterministic output
        response = client.chat.completions.create(
            model=TRIAGE_MODEL,
            messages=[
                {"role": "system", "content": TRIAGE_SYSTEM},
                {"role": "user", "content": text},
            ],
            max_tokens=500,
            temperature=TRIAGE_TEMPERATURE,
        )

    except APIConnectionError as e:
        # Network/connection issues - likely temporary
        logger.error(f"❌ Connection error during triage: {e}")
        logger.error("   Check internet connection and API endpoint")
        raise

    except Timeout as e:
        # API call exceeded timeout - model might be overloaded
        logger.error(f"❌ Timeout during triage (model may be overloaded): {e}")
        raise

    except RateLimitError as e:
        # Rate limited - hit API quota
        logger.error(f"❌ Rate limited by API: {e}")
        logger.error("   Wait a moment and retry, or check your quota")
        raise

    except APIError as e:
        # Other API errors (auth, server errors, etc)
        logger.error(f"❌ API error during triage: {e}")
        raise

    # Calculate how long the API call took
    latency = time.time() - t0

    # Extract response content with validation
    if not response.choices or len(response.choices) == 0:
        raise ValueError("Empty response from triage model (no choices returned)")

    # Get the model's response text
    raw = response.choices[0].message.content.strip()

    # Clean potential markdown code block wrapping
    # Some models wrap JSON in ```json ... ``` even when told not to
    if raw.startswith("```"):
        try:
            # Extract content between backticks
            raw = raw.split("\n", 1)[1].rsplit("```", 1)[0].strip()
        except (IndexError, ValueError):
            logger.warning("⚠️  Failed to unwrap markdown, attempting raw parse")

    # Parse JSON response
    try:
        triage = json.loads(raw)
    except json.JSONDecodeError as e:
        # JSON parsing failed - model output invalid JSON
        logger.warning(
            f"⚠️  Failed to parse JSON from triage model: {e}"
        )
        logger.warning(f"   Raw output: {raw[:200]}")

        # Fallback: return minimal valid triage object
        # This allows pipeline to continue with manual review later
        triage = {
            "raw_output": raw,
            "specimen_id": "UNKNOWN",
            "urgency": "URGENT",
            "destination": "Clinical_Lab_2F",
            "type": "unknown",
            "organ": "unknown",
            "tests": [],
            "handling": "Manual review required"
        }

    # Validate that essential fields are present
    # These fields are needed for agent delivery orchestration
    required = ["specimen_id", "urgency", "destination"]
    missing = [f for f in required if f not in triage or triage[f] is None]
    if missing:
        logger.warning(f"⚠️  Triage missing fields: {missing}")

    # Log results
    logger.info(f"\n✅ Triage result ({latency:.2f}s):")
    logger.info(json.dumps(triage, indent=2))

    return triage, latency


# ═══════════════════════════════════════════════════════════════════════════
# STEP 2: AGENTIC DELIVERY ORCHESTRATION
# ═══════════════════════════════════════════════════════════════════════════

def agent_deliver(triage: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Execute specimen delivery using agentic planning and tool calling.

    Uses the reasoning model with function calling to orchestrate delivery:
    1. Check robot status (is it ready?)
    2. Plan route (where does it go, how long?)
    3. Dispatch robot (send it!)
    4. Notify lab (alert receiving lab)

    The agent loop continues until the model says it's done or max iterations
    are reached. Each iteration gives the model the previous tool results
    to make better decisions.

    Args:
        triage: Structured triage data dict with specimen metadata.
            Required fields: specimen_id, destination, urgency

    Returns:
        List of trace events (reasoning steps and tool calls) in execution order.
        Each event is a dict with:
        - type: "reasoning" or "tool"
        - content/name/args/result: Event details
        - latency: Time for that step
        - iteration: Which loop iteration

    Raises:
        APIError: If API call fails
        ValueError: If triage data is invalid
    """
    # Validate triage data before proceeding
    required_fields = ["specimen_id", "destination", "urgency"]
    try:
        validate_required_fields(triage, required_fields)
    except ValueError as e:
        logger.error(f"❌ Invalid triage data: {e}")
        raise

    # Log start of agent step
    log_section("🤖 AGENT MODEL", AGENT_MODEL)

    # Construct the user message with triage data
    # This gives the agent all the information it needs to make decisions
    user_msg = f"""Specimen triage data:
{json.dumps(triage, indent=2)}

Execute the delivery: check robot, plan route, dispatch, and notify the receiving lab."""

    # Initialize message history with system prompt and initial user message
    # The agent will add its responses to this list for context
    messages = [
        {"role": "system", "content": AGENT_SYSTEM},
        {"role": "user", "content": user_msg},
    ]

    # Track execution steps for analysis and debugging
    trace = []

    try:
        # Agent loop: iterate until model completes task or max iterations reached
        for iteration in range(MAX_AGENT_ITERATIONS):
            t0 = time.time()

            try:
                # Call the reasoning model with function calling enabled
                # The model will decide which tools to call based on the triage data
                response = client.chat.completions.create(
                    model=AGENT_MODEL,
                    messages=messages,
                    tools=TOOLS,
                    tool_choice="auto",  # Let model decide when to call tools
                    temperature=AGENT_TEMPERATURE,
                )

            except APIConnectionError as e:
                logger.error(f"❌ Connection error in agent loop (iter {iteration+1}): {e}")
                raise

            except Timeout as e:
                logger.error(f"❌ Timeout in agent loop (iter {iteration+1}): {e}")
                raise

            except RateLimitError as e:
                logger.error(f"❌ Rate limited in agent loop (iter {iteration+1}): {e}")
                raise

            except APIError as e:
                logger.error(f"❌ API error in agent loop (iter {iteration+1}): {e}")
                raise

            # Calculate latency for this iteration
            latency = time.time() - t0

            # Process response with validation
            if not response.choices or len(response.choices) == 0:
                logger.warning("⚠️  Empty response from agent model")
                break

            # Extract the message from response
            msg = response.choices[0].message

            # Add the assistant's message to history for context in next iteration
            # This is crucial for the agent to "remember" what it has done
            try:
                messages.append(msg.model_dump())
            except Exception as e:
                logger.warning(f"⚠️  Failed to serialize message: {e}")
                # Continue anyway - can still process tool calls

            # Log any reasoning text the model provided
            if msg.content:
                logger.info(
                    f"\n🧠 Agent reasoning (iter {iteration+1}, {latency:.2f}s): "
                    f"{msg.content[:200]}"
                )
                trace.append({
                    "type": "reasoning",
                    "content": msg.content,
                    "latency": latency,
                    "iteration": iteration
                })

            # Check if model wants to call tools
            if not msg.tool_calls:
                # No tool calls = agent is done
                logger.info("✅ Agent completed, no more tool calls")
                break

            # Execute each tool call the model requested
            for tc in msg.tool_calls:
                try:
                    # Extract tool name and arguments from tool call
                    fn = tc.function.name
                    args = json.loads(tc.function.arguments)

                except (AttributeError, json.JSONDecodeError) as e:
                    # Tool call was malformed
                    logger.error(f"❌ Failed to parse tool call: {e}")
                    continue

                # Log the tool call for debugging
                logger.info(f"\n🔧 Tool: {fn}({json.dumps(args)})")

                # Execute the tool and get result
                result = run_tool(fn, args)
                logger.info(f"📋 Result: {json.dumps(result)}")

                # Record tool call in trace
                trace.append({
                    "type": "tool",
                    "name": fn,
                    "args": args,
                    "result": result,
                    "latency": latency,
                    "iteration": iteration
                })

                # Add tool result to message history
                # This allows agent to see the result and decide next action
                messages.append({
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": json.dumps(result),
                })

        # Check if we hit the iteration limit
        if iteration == MAX_AGENT_ITERATIONS - 1:
            logger.warning(
                f"⚠️  Agent reached max iterations ({MAX_AGENT_ITERATIONS}). "
                f"Task may not be complete."
            )

    except (APIError, ValueError) as e:
        # Log and re-raise API or validation errors
        logger.error(f"❌ Agent execution failed: {e}")
        raise

    except Exception as e:
        # Unexpected errors - log and re-raise
        logger.error(f"❌ Unexpected error in agent loop: {e}")
        raise

    return trace


# ═══════════════════════════════════════════════════════════════════════════
# FULL PIPELINE: ORCHESTRATION
# ═══════════════════════════════════════════════════════════════════════════

def run_biospec(specimen_text: str) -> Dict[str, Any]:
    """End-to-end specimen delivery pipeline: text → triage → agent → delivery.

    Orchestrates the complete workflow:
    1. Triage: Parse specimen description into structured data
    2. Agent: Use reasoning model to plan and execute delivery

    This is the main entry point for the pipeline. It handles all error
    management and orchestration between the two main steps.

    Args:
        specimen_text: Free-text description of the specimen.
            Example: "Fresh liver biopsy from IR suite 2, patient PT-8837..."

    Returns:
        Dict with:
        - triage: Structured triage data (specimen details)
        - trace: List of execution steps (reasoning + tool calls)
        - triage_latency: Time taken for triage step (seconds)

    Raises:
        ValueError: If specimen_text is empty or invalid
        APIError: If API calls fail
    """
    # Validate input
    validate_text_input(specimen_text, "Specimen text")

    # Log pipeline start
    logger.info("\n" + "🧬" * 30)
    logger.info("  BioSpec Agent — Specimen Delivery Pipeline")
    logger.info("  Powered by Nebius Token Factory")
    logger.info("🧬" * 30)

    # ─────────────────────────────────────────────────────────────
    # Step 1: Triage - Parse specimen description to structured data
    # ─────────────────────────────────────────────────────────────
    try:
        triage, triage_latency = triage_specimen(specimen_text)
    except ValueError as e:
        logger.error(f"❌ Triage failed (validation): {e}")
        raise
    except (APIError, APIConnectionError, Timeout, RateLimitError) as e:
        logger.error(f"❌ Triage failed (API): {e}")
        raise
    except Exception as e:
        logger.error(f"❌ Triage failed (unexpected): {e}")
        raise

    # ─────────────────────────────────────────────────────────────
    # Step 2: Agent - Orchestrate delivery using reasoning model
    # ─────────────────────────────────────────────────────────────
    try:
        trace = agent_deliver(triage)
    except ValueError as e:
        logger.error(f"❌ Agent execution failed (validation): {e}")
        raise
    except (APIError, APIConnectionError, Timeout, RateLimitError) as e:
        logger.error(f"❌ Agent execution failed (API): {e}")
        raise
    except Exception as e:
        logger.error(f"❌ Agent execution failed (unexpected): {e}")
        raise

    # ─────────────────────────────────────────────────────────────
    # Summary - Log pipeline results
    # ─────────────────────────────────────────────────────────────
    logger.info(f"\n{'='*60}")
    logger.info(f"✅ PIPELINE COMPLETE")
    logger.info(f"{'='*60}")
    logger.info(f"   Triage model: {TRIAGE_MODEL}")
    logger.info(f"   Triage latency: {triage_latency:.2f}s")
    logger.info(f"   Agent model: {AGENT_MODEL}")
    logger.info(f"   Agent steps: {len(trace)}")
    logger.info(f"   Specimen: {triage.get('specimen_id', 'unknown')} → "
                f"{triage.get('destination', 'unknown')}")
    logger.info(f"   Urgency: {triage.get('urgency', 'unknown')}")

    return {"triage": triage, "trace": trace, "triage_latency": triage_latency}


# ═══════════════════════════════════════════════════════════════════════════
# DEMO & INTERACTIVE SCENARIOS
# ═══════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    # Pre-defined scenarios for easy testing and demonstration
    scenarios = [
        "Fresh liver biopsy from IR suite 2, patient PT-8837, collected 3 min ago. "
        "For Dr. Gordan's HCC PDX study. Needs RNA extraction ASAP.",
        "FFPE tumor block from pathology, accession SP-2026-00144. Targeted panel "
        "sequencing and CXCL8 IHC for Dr. Gordan. Urgent.",
        "Routine blood draw, EDTA tube, oncology clinic 5F. Patient PT-9102. "
        "Dr. Ostrem wants CBC, CMP, and IL-8 ELISA.",
    ]

    try:
        # Display scenario menu
        logger.info("\nWhich scenario?")
        for i, s in enumerate(scenarios):
            logger.info(f"  [{i+1}] {s[:80]}...")
        logger.info(f"  [0] Custom input")

        # Get user selection
        choice = input("\n> ").strip()

        # Process choice
        if choice == "0":
            # Custom input option
            text = input("Enter specimen description: ")
            validate_text_input(text, "Specimen description")

        else:
            # Scenario selection
            try:
                idx = int(choice) - 1
                if idx < 0 or idx >= len(scenarios):
                    logger.error(f"❌ Error: Invalid choice. Select 0-{len(scenarios)}")
                    sys.exit(1)
                text = scenarios[idx]
            except ValueError:
                logger.error("❌ Error: Please enter a valid number")
                sys.exit(1)

        # Run the pipeline
        run_biospec(text)

    except KeyboardInterrupt:
        # User interrupted with Ctrl+C
        logger.info("\n⏸️  Pipeline interrupted by user")
        sys.exit(0)

    except ValueError as e:
        # Validation errors
        logger.error(f"Validation error: {e}")
        sys.exit(1)

    except (APIError, APIConnectionError, Timeout, RateLimitError) as e:
        # API errors
        logger.error(f"API error: {e}")
        sys.exit(1)

    except Exception as e:
        # Unexpected errors
        logger.error(f"Unexpected error: {e}")
        import traceback
        logger.error(traceback.format_exc())
        sys.exit(1)
