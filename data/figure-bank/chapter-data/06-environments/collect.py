"""Collect pinned original library records. Use build.py for offline reproduction."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from time import sleep
import json
import requests

ROOT = Path(__file__).resolve().parent
REV = "ac7fb61f06e6470b94e8afdf7c25268f62fbd7b1"
REPO = "google/skywater-pdk-libs-sky130_fd_sc_hd"
BASE = f"https://raw.githubusercontent.com/{REPO}/{REV}/"
CELL = "sky130_fd_sc_hd__buf_1__"
LIB = "sky130_fd_sc_hd__"
attempts = []

def fetch(path, url):
    for attempt in range(4):
        try:
            r = requests.get(url, timeout=(7, 20))
            r.raise_for_status()
            break
        except requests.RequestException as exc:
            attempts.append(dict(path=path, attempt=attempt+1, error=str(exc)))
            if attempt == 3:
                raise
            sleep(1)
    dest = ROOT / "raw" / path
    dest.parent.mkdir(exist_ok=True, parents=True)
    dest.write_bytes(r.content)
    return dict(path=path, url=url, sha256=sha256(r.content).hexdigest(),
                accessed_utc=datetime.now(timezone.utc).isoformat())

def main():
    api = f"https://api.github.com/repos/{REPO}/git/trees/{REV}:cells/buf"
    inventory = fetch("buf-tree.json", api)
    tree = json.loads((ROOT/"raw"/inventory["path"]).read_bytes())
    assert tree["truncated"] is False
    files = sorted(obj["path"] for obj in tree["tree"]
                   if obj["path"].startswith(CELL) and obj["path"].endswith(".lib.json"))
    selected = [name for name in files if "_ccsnoise" not in name]
    paths = ["LICENSE", "README.rst", "timing/"+LIB+"common.lib.json"]
    for name in selected:
        paths += ["cells/buf/"+name, "timing/"+LIB+name.removeprefix(CELL)]
    with ThreadPoolExecutor(max_workers=6) as pool:
        records = list(pool.map(lambda path: fetch(path, BASE+path), paths))
    source = dict(repository=REPO, revision=REV, inventory=inventory, inputs=records,
                  excluded_noise=[name for name in files if name not in selected],
                  transfer_failures=attempts)
    (ROOT/"source.json").write_text(json.dumps(source, indent=2)+"\n")

if __name__ == "__main__":
    main()
