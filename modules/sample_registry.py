import json
from pathlib import Path


SAMPLE_DIRECTORY = Path(__file__).resolve().parents[1] / "data" / "sample_documents"
SAMPLE_METADATA_FILE = SAMPLE_DIRECTORY / "metadata.json"


def load_sample_metadata() -> dict[str, dict]:
    if not SAMPLE_METADATA_FILE.exists():
        return {}
    with SAMPLE_METADATA_FILE.open("r", encoding="utf-8") as metadata_file:
        registry = json.load(metadata_file)
    return {
        item["filename"]: item
        for item in registry.get("samples", [])
        if item.get("filename")
    }
