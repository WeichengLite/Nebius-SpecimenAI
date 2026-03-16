"""
Step 2: Upload training data + launch LoRA fine-tune on Nebius Token Factory.
Run this AFTER step1_gen_data.py creates train.jsonl and val.jsonl.
Then IMMEDIATELY move to step3 while this trains in background (~10-15 min).
"""

import os
import sys
import logging
from pathlib import Path
from typing import Tuple

try:
    from openai import OpenAI
    from openai import APIError, APIConnectionError
except ImportError:
    print("❌ Error: openai library not installed. Run: pip install openai")
    sys.exit(1)

logging.basicConfig(level=logging.INFO, format='%(message)s')
logger = logging.getLogger(__name__)

# Validate environment
api_key = os.environ.get("NEBIUS_API_KEY")
if not api_key:
    logger.error("❌ Error: NEBIUS_API_KEY environment variable not set")
    logger.error("   Set it with: export NEBIUS_API_KEY='your-api-key'")
    sys.exit(1)

client = OpenAI(
    base_url="https://api.tokenfactory.nebius.com/v1/",
    api_key=api_key,
    timeout=60.0,
)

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
    # Validate files exist
    for fpath in [train_path, val_path]:
        if not Path(fpath).exists():
            logger.error(f"❌ Error: {fpath} not found")
            logger.error(f"   Run step1_gen_data.py first to generate data")
            raise FileNotFoundError(f"{fpath} not found")

    # Upload training file
    logger.info("📤 Uploading training data...")
    try:
        with open(train_path, "rb") as f:
            train_file = client.files.create(
                file=f,
                purpose="fine-tune"
            )
        logger.info(f"   ✅ Train file ID: {train_file.id}")
    except APIConnectionError as e:
        logger.error(f"❌ Connection error uploading training file: {e}")
        raise
    except APIError as e:
        logger.error(f"❌ API error uploading training file: {e}")
        raise

    # Upload validation file
    logger.info("📤 Uploading validation data...")
    try:
        with open(val_path, "rb") as f:
            val_file = client.files.create(
                file=f,
                purpose="fine-tune"
            )
        logger.info(f"   ✅ Val file ID: {val_file.id}")
    except APIConnectionError as e:
        logger.error(f"❌ Connection error uploading validation file: {e}")
        raise
    except APIError as e:
        logger.error(f"❌ API error uploading validation file: {e}")
        raise

    return train_file.id, val_file.id


def launch_fine_tune(train_file_id: str, val_file_id: str) -> str:
    """Launch LoRA fine-tune job on Nebius Token Factory.

    Args:
        train_file_id: File ID of uploaded training data.
        val_file_id: File ID of uploaded validation data.

    Returns:
        Fine-tune job ID.

    Raises:
        APIError: If job launch fails.
    """
    logger.info("\n🚀 Starting LoRA fine-tune on Llama-3.1-8B-Instruct...")

    try:
        ft_job = client.fine_tuning.jobs.create(
            training_file=train_file_id,
            validation_file=val_file_id,
            suffix="biospec-triage",
            model="meta-llama/Llama-3.1-8B-Instruct",
            hyperparameters={
                "n_epochs": 3,
                "batch_size": 32,
                "lora": True,
                "lora_r": 16,
                "lora_alpha": 16,
            },
            seed=42,
        )
    except APIConnectionError as e:
        logger.error(f"❌ Connection error launching fine-tune: {e}")
        raise
    except APIError as e:
        logger.error(f"❌ API error launching fine-tune: {e}")
        raise

    logger.info(f"   ✅ Job ID: {ft_job.id}")
    logger.info(f"   Status: {ft_job.status}")
    logger.info(f"\n⏳ Fine-tuning running in background. Move to step3 NOW.")
    logger.info(f"   Check status: python step2b_check_status.py {ft_job.id}")
    logger.info(f"\n   When done, your model will be at:")
    logger.info(f"   meta-llama/Llama-3.1-8B-Instruct-LoRA:<your-suffix>")

    return ft_job.id


def save_job_id(job_id: str, output_file: str = "ft_job_id.txt") -> None:
    """Save fine-tune job ID to file for later reference.

    Args:
        job_id: The fine-tune job ID.
        output_file: Path to output file.

    Raises:
        IOError: If file cannot be written.
    """
    try:
        with open(output_file, "w") as f:
            f.write(job_id)
        logger.info(f"   Saved job ID to {output_file}")
    except IOError as e:
        logger.error(f"❌ Failed to write {output_file}: {e}")
        raise


if __name__ == "__main__":
    try:
        # Upload files
        train_id, val_id = upload_training_files()

        # Launch fine-tune
        job_id = launch_fine_tune(train_id, val_id)

        # Save job ID
        save_job_id(job_id)

    except FileNotFoundError as e:
        logger.error(f"File error: {e}")
        sys.exit(1)
    except APIError as e:
        logger.error(f"API error: {e}")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        sys.exit(1)
