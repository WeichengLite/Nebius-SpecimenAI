"""
Step 1: Generate fine-tuning data for biomedical specimen triage.
Run this FIRST, then upload the output .jsonl to Nebius Token Factory.

Output: structured JSON triage from free-text specimen descriptions.
Target: Llama-3.1-8B-Instruct LoRA fine-tune.
"""

import json
import random
import logging
from pathlib import Path
from typing import Tuple, Dict, Any

logging.basicConfig(level=logging.INFO, format='%(message)s')
logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are BioSpec Triage, a biomedical specimen triage AI. Given a free-text description of a lab specimen, output ONLY a JSON object with these fields:
- specimen_id: string (accession number if mentioned, else generate one)
- type: string (fresh_frozen, ffpe, blood, serum, plasma, urine, csf, swab, bone_marrow)
- organ: string (liver, lung, colon, breast, brain, blood, kidney, pancreas, etc.)
- urgency: string (STAT, URGENT, ROUTINE)
- time_sensitivity_min: integer (max minutes before degradation)
- required_temp_c: integer (storage/transport temperature)
- destination: string (lab name)
- tests: array of strings
- handling: string (key instructions)
Output valid JSON only. No explanation."""

# Template specimens — realistic cancer center scenarios
EXAMPLES = [
    {
        "input": "Fresh liver biopsy from IR suite 2, patient PT-8837, collected 2 min ago. For Dr. Gordan's HCC PDX study. Needs RNA extraction ASAP.",
        "output": {
            "specimen_id": "SP-2026-00142",
            "type": "fresh_frozen",
            "organ": "liver",
            "urgency": "STAT",
            "time_sensitivity_min": 30,
            "required_temp_c": 4,
            "destination": "Gordan_Lab_4F_Rm412",
            "tests": ["RNA-seq", "PDX_engraftment", "H&E"],
            "handling": "Keep on ice. Process within 30 min for RNA integrity. Do not fix in formalin."
        }
    },
    {
        "input": "Peripheral blood draw, EDTA tube, from oncology clinic. Patient PT-9102. Dr. Ostrem ordered standard labs plus IL-8 ELISA.",
        "output": {
            "specimen_id": "SP-2026-00143",
            "type": "blood",
            "organ": "blood",
            "urgency": "ROUTINE",
            "time_sensitivity_min": 240,
            "required_temp_c": 22,
            "destination": "Clinical_Lab_2F",
            "tests": ["CBC", "CMP", "IL8_ELISA"],
            "handling": "Room temperature. EDTA tube. Invert gently 8-10 times. Do not centrifuge."
        }
    },
    {
        "input": "FFPE block from pathology, tumor biopsy. Accession 2026-00144. Needs targeted sequencing and CXCL8 IHC. Dr. Gordan, marked urgent.",
        "output": {
            "specimen_id": "SP-2026-00144",
            "type": "ffpe",
            "organ": "liver",
            "urgency": "URGENT",
            "time_sensitivity_min": 1440,
            "required_temp_c": 22,
            "destination": "Genomics_Core_4F_Rm408",
            "tests": ["targeted_panel_sequencing", "IHC_CXCL8"],
            "handling": "FFPE block. Room temperature. Handle with care, do not drop."
        }
    },
    {
        "input": "Bone marrow aspirate from hematology clinic, patient with suspected AML. Needs flow cytometry and cytogenetics. Rush.",
        "output": {
            "specimen_id": "SP-2026-00145",
            "type": "bone_marrow",
            "organ": "bone_marrow",
            "urgency": "STAT",
            "time_sensitivity_min": 60,
            "required_temp_c": 22,
            "destination": "Flow_Cytometry_Lab_3F",
            "tests": ["flow_cytometry", "cytogenetics", "FISH"],
            "handling": "Room temperature. Heparin tube. Process within 1 hour. Do not refrigerate."
        }
    },
    {
        "input": "Serum sample for biomarker panel. Collected after centrifugation. Patient on cabozantinib trial. Need AFP and cytokine levels.",
        "output": {
            "specimen_id": "SP-2026-00146",
            "type": "serum",
            "organ": "blood",
            "urgency": "ROUTINE",
            "time_sensitivity_min": 120,
            "required_temp_c": -20,
            "destination": "Biomarker_Core_Lab_2F",
            "tests": ["AFP", "cytokine_panel", "IL8_serum"],
            "handling": "Freeze at -20C within 2 hours. Aliquot before freezing. Avoid repeated freeze-thaw."
        }
    },
    {
        "input": "CSF sample from lumbar puncture, neurology floor. Suspect CNS lymphoma. Cell count, cytology, and flow needed stat.",
        "output": {
            "specimen_id": "SP-2026-00147",
            "type": "csf",
            "organ": "brain",
            "urgency": "STAT",
            "time_sensitivity_min": 30,
            "required_temp_c": 4,
            "destination": "Neuropathology_Lab_5F",
            "tests": ["cell_count", "cytology", "flow_cytometry"],
            "handling": "Keep on ice. Process within 30 min. Do not centrifuge tube 1 (cell count)."
        }
    },
    {
        "input": "Fresh colon resection from OR 3. Large tumor, need snap freeze for WES and fresh tissue for organoid culture. Surgeon says margins look clear.",
        "output": {
            "specimen_id": "SP-2026-00148",
            "type": "fresh_frozen",
            "organ": "colon",
            "urgency": "STAT",
            "time_sensitivity_min": 15,
            "required_temp_c": 4,
            "destination": "Tissue_Bank_4F",
            "tests": ["WES", "organoid_culture", "H&E_margins"],
            "handling": "Snap freeze portion in LN2 within 15 min. Separate piece in media for organoids. Keep cold."
        }
    },
    {
        "input": "Urine sample, 24-hour collection. Patient with RCC on immunotherapy combo. Need protein, creatinine, and nephrotoxicity panel.",
        "output": {
            "specimen_id": "SP-2026-00149",
            "type": "urine",
            "organ": "kidney",
            "urgency": "ROUTINE",
            "time_sensitivity_min": 480,
            "required_temp_c": 4,
            "destination": "Clinical_Lab_2F",
            "tests": ["total_protein", "creatinine", "nephrotoxicity_panel"],
            "handling": "Refrigerate. Record total volume. Mix well before aliquoting."
        }
    },
    {
        "input": "Pleural fluid from thoracentesis, patient with lung adenocarcinoma. Cytology and cell block for PDL1 and molecular testing.",
        "output": {
            "specimen_id": "SP-2026-00150",
            "type": "fresh_frozen",
            "organ": "lung",
            "urgency": "URGENT",
            "time_sensitivity_min": 60,
            "required_temp_c": 4,
            "destination": "Cytopathology_Lab_3F",
            "tests": ["cytology", "cell_block", "PDL1_IHC", "molecular_panel"],
            "handling": "Keep cold. Process within 1 hour. Heparin tube. Save extra fluid for molecular."
        }
    },
    {
        "input": "Punch biopsy from breast lesion, clinic room 4. Patient PT-5521. Need H&E, ER/PR/HER2, and possible Oncotype DX if invasive.",
        "output": {
            "specimen_id": "SP-2026-00151",
            "type": "fresh_frozen",
            "organ": "breast",
            "urgency": "URGENT",
            "time_sensitivity_min": 60,
            "required_temp_c": 22,
            "destination": "Surgical_Pathology_3F",
            "tests": ["H&E", "ER_IHC", "PR_IHC", "HER2_IHC", "Oncotype_DX"],
            "handling": "Place in formalin immediately. Fix for 6-72 hours. Label orientation."
        }
    },
    {
        "input": "PDX tumor from mouse model VA10, cabozantinib-treated arm. Harvested 5 min ago. Need snap freeze for bulk RNA-seq and protein lysate.",
        "output": {
            "specimen_id": "SP-2026-PDX-VA10-T",
            "type": "fresh_frozen",
            "organ": "liver",
            "urgency": "STAT",
            "time_sensitivity_min": 10,
            "required_temp_c": -80,
            "destination": "Gordan_Lab_4F_Rm412",
            "tests": ["bulk_RNA-seq", "western_blot_lysate", "snap_freeze_archive"],
            "handling": "Snap freeze in LN2 immediately. Split: 1 piece for RNA, 1 for protein, 1 for archive. Label mouse ID and treatment arm."
        }
    },
    {
        "input": "Blood sample from clinical trial patient, HCC cohort. Pre-treatment baseline. Need PBMC isolation, plasma for ctDNA, and serum for cytokines.",
        "output": {
            "specimen_id": "SP-2026-CT-0088-BL",
            "type": "blood",
            "organ": "blood",
            "urgency": "URGENT",
            "time_sensitivity_min": 60,
            "required_temp_c": 22,
            "destination": "Translational_Core_4F",
            "tests": ["PBMC_isolation", "ctDNA_extraction", "cytokine_panel"],
            "handling": "Room temp for PBMC tube (CPT). Process within 1 hr. Separate serum tube after clot (30 min). Spin plasma tube immediately."
        }
    },
]

# Generate augmented versions by mixing parameters
ORGANS = ["liver", "lung", "colon", "breast", "brain", "kidney", "pancreas", "prostate", "ovary", "stomach", "esophagus", "bladder"]
TYPES = ["fresh_frozen", "ffpe", "blood", "serum", "plasma", "bone_marrow", "csf"]
URGENCIES = ["STAT", "URGENT", "ROUTINE"]
LABS = ["Gordan_Lab_4F_Rm412", "Clinical_Lab_2F", "Genomics_Core_4F_Rm408", "Flow_Cytometry_Lab_3F", "Surgical_Pathology_3F", "Tissue_Bank_4F", "Translational_Core_4F", "Biomarker_Core_Lab_2F"]
TESTS_POOL = ["RNA-seq", "WES", "targeted_panel", "H&E", "IHC_CXCL8", "IHC_PDL1", "flow_cytometry", "cytogenetics", "FISH", "CBC", "CMP", "AFP", "ctDNA", "PBMC_isolation", "organoid_culture", "western_blot", "cytokine_panel"]
DOCTORS = ["Dr. Gordan", "Dr. Ostrem", "Dr. Kelley", "Dr. Chen", "Dr. Patel"]
LOCATIONS = ["IR suite", "OR 3", "oncology clinic", "hematology clinic", "surgery floor", "radiology", "endoscopy suite", "outpatient clinic"]

def generate_synthetic_example() -> Tuple[str, Dict[str, Any]]:
    """Generate a synthetic specimen triage example.

    Creates a realistic specimen description and corresponding structured output
    by randomly selecting from biomedical specimen parameters.

    Returns:
        Tuple of (input_text, output_dict) where:
        - input_text: Free-text specimen description
        - output_dict: Structured JSON triage data
    """
    organ = random.choice(ORGANS)
    stype = random.choice(TYPES)
    urgency = random.choice(URGENCIES)
    lab = random.choice(LABS)
    tests = random.sample(TESTS_POOL, k=random.randint(2, 4))
    doc = random.choice(DOCTORS)
    loc = random.choice(LOCATIONS)
    pid = f"PT-{random.randint(1000, 9999)}"
    sid = f"SP-2026-{random.randint(10000, 99999)}"

    time_map = {
        "STAT": random.choice([10, 15, 30]),
        "URGENT": random.choice([60, 120]),
        "ROUTINE": random.choice([240, 480, 1440])
    }
    temp_map = {
        "fresh_frozen": random.choice([4, -80]),
        "ffpe": 22,
        "blood": 22,
        "serum": -20,
        "plasma": -20,
        "bone_marrow": 22,
        "csf": 4
    }

    specimen_type_str = stype.replace('_', ' ').title()
    specimen_subtype = 'biopsy' if stype in ['fresh_frozen', 'ffpe'] else 'sample'
    urgency_str = {
        'STAT': 'STAT - process immediately.',
        'URGENT': 'Urgent.',
        'ROUTINE': 'Routine collection.'
    }[urgency]

    input_text = (
        f"{specimen_type_str} specimen from {loc}. {organ.title()} {specimen_subtype}. "
        f"Patient {pid}. {doc} ordered {', '.join(tests[:2])}. {urgency_str}"
    )

    time_sensitivity = time_map[urgency]
    required_temp = temp_map.get(stype, 22)

    handling = (
        f"{'Keep on ice. ' if required_temp <= 4 else ''}"
        f"{'Process within ' + str(time_sensitivity) + ' min. ' if urgency == 'STAT' else ''}"
        f"Handle per SOP."
    )

    output = {
        "specimen_id": sid,
        "type": stype,
        "organ": organ,
        "urgency": urgency,
        "time_sensitivity_min": time_sensitivity,
        "required_temp_c": required_temp,
        "destination": lab,
        "tests": tests,
        "handling": handling
    }

    return input_text, output


def build_dataset(
    n_synthetic: int = 80,
    output_dir: Path = Path("."),
    train_filename: str = "train.jsonl",
    val_filename: str = "val.jsonl",
    train_ratio: float = 0.9
) -> Tuple[int, int]:
    """Build training + validation JSONL files for fine-tuning.

    Creates a dataset by combining hand-crafted examples with synthetic ones.
    Outputs JSONL files in the OpenAI fine-tuning format.

    Args:
        n_synthetic: Number of synthetic examples to generate (default 80).
        output_dir: Directory to write output files (default current dir).
        train_filename: Name of training output file (default "train.jsonl").
        val_filename: Name of validation output file (default "val.jsonl").
        train_ratio: Fraction of data to use for training (default 0.9).

    Returns:
        Tuple of (train_count, val_count).

    Raises:
        ValueError: If n_synthetic < 0 or train_ratio not in (0, 1).
        IOError: If files cannot be written.
    """
    if n_synthetic < 0:
        raise ValueError(f"n_synthetic must be >= 0, got {n_synthetic}")
    if not 0 < train_ratio < 1:
        raise ValueError(f"train_ratio must be in (0, 1), got {train_ratio}")

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    logger.info(f"Building dataset with {len(EXAMPLES)} hand-crafted + {n_synthetic} synthetic examples")

    all_examples = []

    # Add hand-crafted examples
    for ex in EXAMPLES:
        all_examples.append({
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": ex["input"]},
                {"role": "assistant", "content": json.dumps(ex["output"])}
            ]
        })

    # Add synthetic examples
    for i in range(n_synthetic):
        try:
            inp, out = generate_synthetic_example()
            all_examples.append({
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": inp},
                    {"role": "assistant", "content": json.dumps(out)}
                ]
            })
        except Exception as e:
            logger.error(f"Failed to generate synthetic example {i}: {e}")
            raise

    random.shuffle(all_examples)

    # Split into train/validation
    split_idx = int(len(all_examples) * train_ratio)
    train = all_examples[:split_idx]
    val = all_examples[split_idx:]

    # Write training file
    train_path = output_dir / train_filename
    try:
        with open(train_path, "w") as f:
            for ex in train:
                f.write(json.dumps(ex) + "\n")
        logger.info(f"✅ Wrote {len(train)} training examples to {train_path}")
    except IOError as e:
        logger.error(f"❌ Failed to write {train_path}: {e}")
        raise

    # Write validation file
    val_path = output_dir / val_filename
    try:
        with open(val_path, "w") as f:
            for ex in val:
                f.write(json.dumps(ex) + "\n")
        logger.info(f"✅ Wrote {len(val)} validation examples to {val_path}")
    except IOError as e:
        logger.error(f"❌ Failed to write {val_path}: {e}")
        raise

    logger.info(f"\n✅ Dataset complete: {len(train)} train + {len(val)} val")
    logger.info(f"   Train/val ratio: {train_ratio:.1%}/{1-train_ratio:.1%}")
    return len(train), len(val)


if __name__ == "__main__":
    try:
        build_dataset()
    except ValueError as e:
        logger.error(f"Invalid argument: {e}")
        exit(1)
    except IOError as e:
        logger.error(f"File I/O error: {e}")
        exit(1)
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        exit(1)
