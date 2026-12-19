"""Collect the two documented OpenTitan IP status-file formats at a fixed revision."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
import hashlib
import json
import re
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
REV = "ac0f4c9632e57af4ead338e9604e442ef9592a66"
API = f"https://api.github.com/repos/lowRISC/opentitan/git/trees/{REV}?recursive=1"
BASE = f"https://raw.githubusercontent.com/lowRISC/opentitan/{REV}"
IP_PATH = re.compile(r"hw/ip/([^/]+)/data/\1(?:\.prj)?\.hjson")
CONTEXT = {"LICENSE", "doc/project_governance/development_stages.md"}
RAW = HERE / "raw" / "opentitan"
LOG = HERE / "collection.json"


def fetch(url):
    errors = []
    for _ in range(12):
        result = subprocess.run(["curl", "--fail", "--silent", "--show-error",
                                 "--connect-timeout", "5", "--max-time", "30", url],
                                capture_output=True)
        if result.returncode == 0:
            return result.stdout, errors
        errors.append(result.stderr.decode().strip())
        time.sleep(0.4)
    raise RuntimeError(f"{url}: {errors}")


def collect(entry):
    path = entry["path"]
    url = f"{BASE}/{path}"
    content, errors = fetch(url)
    header = f"blob {len(content)}\0".encode()
    assert hashlib.sha1(header + content).hexdigest() == entry["sha"], path
    if path.endswith(".hjson"):
        assert b"SPDX-License-Identifier: Apache-2.0" in content[:500], path
    dest = RAW / path
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(content)
    return {"path": path, "url": url, "git_blob": entry["sha"],
            "sha256": hashlib.sha256(content).hexdigest(),
            "access_utc": datetime.now(timezone.utc).isoformat(),
            "retry_errors": errors}


if __name__ == "__main__":
    payload, errors = (Path(sys.argv[1]).read_bytes(), []) if len(sys.argv) > 1 else fetch(API)
    tree = json.loads(payload)
    assert tree["sha"] == REV and tree["truncated"] is False
    selected = [e for e in tree["tree"] if IP_PATH.fullmatch(e["path"]) or e["path"] in CONTEXT]
    outside = [e["path"] for e in tree["tree"] if e["path"].startswith("hw/ip/")
               and re.fullmatch(r"hw/ip/[^/]+", e["path"])
               and not any(p["path"].startswith(e["path"] + "/") for p in selected)]
    with ThreadPoolExecutor(max_workers=8) as pool:
        records = list(pool.map(collect, selected))
    LOG.write_text(json.dumps({"repository":"https://github.com/lowRISC/opentitan",
                  "revision": REV, "tree_url": API, "tree_retries":errors, "unmatched_ip_dirs":outside,
                  "files": records}, indent=2) + "\n")
