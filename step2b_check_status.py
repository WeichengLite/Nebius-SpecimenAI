"""Quick status check for your fine-tuning job.

Usage:
    python step2b_check_status.py [JOB_ID]

If JOB_ID is not provided, reads from ft_job_id.txt.
"""

import os
import sys
import logging
from pathlib import Path

try:
    from openai import OpenAI, APIError, APIConnectionError
except ImportError:
    print("❌ Error: openai library not installed. Run: pip install openai")
    sys.exit(1)

logging.basicConfig(level=logging.INFO, format='%(message)s')
logger = logging.getLogger(__name__)

# Validate environment
api_key = os.environ.get("NEBIUS_API_KEY")
if not api_key:
    logger.error("❌ Error: NEBIUS_API_KEY environment variable not set")
    sys.exit(1)

client = OpenAI(
    base_url="https://api.tokenfactory.nebius.com/v1/",
    api_key=api_key,
    timeout=30.0,
)


def get_job_id() -> str:
    """Get job ID from command line argument or file.

    Returns:
        The fine-tune job ID.

    Raises:
        FileNotFoundError: If ft_job_id.txt doesn't exist and no arg provided.
        ValueError: If job ID is empty or invalid format.
    """
    if len(sys.argv) > 1:
        job_id = sys.argv[1].strip()
    else:
        job_file = Path("ft_job_id.txt")
        if not job_file.exists():
            logger.error("❌ Error: ft_job_id.txt not found")
            logger.error("   Either provide job ID as argument:")
            logger.error("   python step2b_check_status.py <JOB_ID>")
            logger.error("   Or run step2_finetune.py first to create ft_job_id.txt")
            raise FileNotFoundError("ft_job_id.txt not found")

        try:
            job_id = job_file.read_text().strip()
        except IOError as e:
            logger.error(f"❌ Failed to read {job_file}: {e}")
            raise

    if not job_id:
        raise ValueError("Job ID is empty")

    return job_id


def check_job_status(job_id: str) -> None:
    """Check and display the status of a fine-tuning job.

    Args:
        job_id: The fine-tune job ID.

    Raises:
        APIError: If API call fails.
    """
    try:
        job = client.fine_tuning.jobs.retrieve(job_id)
    except APIConnectionError as e:
        logger.error(f"❌ Connection error retrieving job: {e}")
        raise
    except APIError as e:
        logger.error(f"❌ API error retrieving job: {e}")
        raise

    logger.info(f"Job ID: {job.id}")
    logger.info(f"Status: {job.status}")
    logger.info(f"Model: {job.model}")

    if job.fine_tuned_model:
        logger.info(f"✅ Fine-tuned model: {job.fine_tuned_model}")
        logger.info(f"\n   Now deploy it! Use this model name in step3_agent.py:")
        logger.info(f"   TRIAGE_MODEL = '{job.fine_tuned_model}'")
        logger.info(f"\n   To host as LoRA adapter, see Nebius Token Factory dashboard")
        logger.info(f"   or use the API to create a hosted LoRA endpoint.")
    else:
        logger.info(f"   Still training... check again in a minute.")
        if hasattr(job, 'estimated_finish') and job.estimated_finish:
            logger.info(f"   Estimated finish: {job.estimated_finish}")

    # List recent events
    try:
        events = client.fine_tuning.jobs.list_events(
            fine_tuning_job_id=job_id,
            limit=5
        )
        if events.data:
            logger.info(f"\nRecent events:")
            for e in events.data:
                timestamp = e.created_at if hasattr(e, 'created_at') else 'N/A'
                message = e.message if hasattr(e, 'message') else str(e)
                logger.info(f"  [{timestamp}] {message}")
    except APIError as e:
        logger.warning(f"⚠️  Could not fetch events: {e}")


if __name__ == "__main__":
    try:
        job_id = get_job_id()
        check_job_status(job_id)
    except FileNotFoundError as e:
        logger.error(f"File error: {e}")
        sys.exit(1)
    except ValueError as e:
        logger.error(f"Invalid input: {e}")
        sys.exit(1)
    except APIError as e:
        logger.error(f"API error: {e}")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        sys.exit(1)
