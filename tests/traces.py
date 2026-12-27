import json
from pathlib import Path


def read_traces():
    lines = Path("traces.jsonl").read_text().splitlines()
    return [json.loads(line) for line in lines]
