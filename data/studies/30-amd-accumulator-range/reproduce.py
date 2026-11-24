"""Re-extract the observations and rebuild the figure offline, checking retained bytes."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from plot import CHAPTER_IMAGES, FIGURE, STUDY


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    cache = Path(os.environ["AMD_ACCUMULATOR_SOURCE_CACHE"])
    manifest = json.loads((STUDY / "source_manifest.json").read_text())
    with tempfile.TemporaryDirectory() as scratch:
        temporary = Path(scratch)
        csv = temporary / "observations.csv"
        subprocess.run([sys.executable, str(STUDY / "extract.py"), str(cache), "--output", str(csv)], check=True)
        for name in manifest["sources"]:
            print(f"Verified vendor source: {name}  {digest(cache / name)}")
        subprocess.run([sys.executable, str(STUDY / "plot.py"), "--observations", str(csv),
                        "--output-dir", str(temporary)], check=True)
        outputs = [STUDY / "observations.csv",
                   *(CHAPTER_IMAGES / f"{FIGURE}.{ext}" for ext in ("svg", "pdf", "png"))]
        for retained in outputs:
            rebuilt = temporary / retained.name
            if rebuilt.read_bytes() != retained.read_bytes():
                raise ValueError(f"Rebuild differs: {retained.name}")
            print(f"Byte-identical rebuild: {retained.name}  {digest(rebuilt)}")


if __name__ == "__main__":
    main()
