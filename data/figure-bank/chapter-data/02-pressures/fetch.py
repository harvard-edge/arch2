"""Restore missing source files from their publisher's immutable URLs."""
from pathlib import Path
import hashlib
import json
from urllib.request import urlopen

here = Path(__file__).resolve().parent
for entry in json.loads((here / "sources.json").read_text())["inputs"]:
    path = here / entry["path"]
    if path.exists():
        if hashlib.sha256(path.read_bytes()).hexdigest() != entry["sha256"]:
            raise ValueError(f"Local receipt differs from the pinned source: {path}")
        continue
    with urlopen(entry["url"], timeout=45) as response:
        data = response.read()
    if hashlib.sha256(data).hexdigest() != entry["sha256"]:
        raise ValueError(f"Upstream checksum mismatch for {path}")
    path.parent.mkdir(exist_ok=True)
    path.write_bytes(data)
