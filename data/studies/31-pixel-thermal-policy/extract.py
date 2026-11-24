"""Reproduce the Cheetah default skin-policy rows from SHA-pinned AOSP release artifacts."""
import argparse
import base64
import csv
import hashlib
import io
import json
import re
import struct
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent


def fetch(record):
    encoded = subprocess.check_output(
        ["curl", "--fail", "--silent", "--show-error", "--location", "--retry", "2",
         record["url"] + "?format=TEXT"]
    )
    data = base64.b64decode(encoded, validate=True)
    if hashlib.sha256(data).hexdigest() != record["sha256"]:
        raise ValueError(f"Source checksum mismatch for {record['url']}")
    return data


def properties(tree):
    """Walk properties in one Flattened Device Tree using its structure and strings blocks."""
    magic, size, start, strings, _, _, _, _, _, length = struct.unpack_from(">10I", tree)
    if magic != 0xD00DFEED or size != len(tree):
        raise ValueError("Invalid flattened device tree")
    path = []
    pos = start
    while pos < start + length:
        token, = struct.unpack_from(">I", tree, pos)
        pos += 4
        if token == 1:  # FDT_BEGIN_NODE; names are NUL-terminated and padded to 4 bytes.
            end = tree.index(b"\0", pos)
            path.append(tree[pos:end].decode())
            pos = (end + 4) & ~3
        elif token == 2:
            path.pop()
        elif token == 3:  # FDT_PROP
            length_bytes, name_offset = struct.unpack_from(">II", tree, pos)
            pos += 8
            name_start = strings + name_offset
            name = tree[name_start:tree.index(b"\0", name_start)].decode()
            yield "/".join(path), name, tree[pos:pos + length_bytes]
            pos = (pos + length_bytes + 3) & ~3
        elif token == 4:  # FDT_NOP
            continue
        elif token == 9 and not path:  # FDT_END
            return
        else:
            raise ValueError(f"Unexpected structure token {token}")
    raise ValueError("Missing FDT_END")


def base_table(image, source):
    match = re.search(rb"tpu_dvfs_table\s*=\s*<([^>]*?)>;", re.sub(rb"/\*.*?\*/", b"", source, flags=re.S))
    cells = [int(cell) for cell in match.group(1).split()]
    tables = []
    while image:
        size, = struct.unpack_from(">I", image, 4)
        tree = {(node, name): value for node, name, value in properties(image[:size])}
        node, = [name for name, prop in tree if prop == "tpu_dvfs_table"]
        if not node.lower().startswith("/janeiro@"):
            raise ValueError(f"Unexpected TPU node {node}")
        rows, columns = struct.unpack(">II", tree[node, "tpu_dvfs_table_size"])
        packed = struct.unpack(f">{rows * columns}I", tree[node, "tpu_dvfs_table"])
        if columns != 2 or list(packed) != cells:
            raise ValueError("The compiled TPU policy table differs from the source")
        tables.append(packed[::columns])
        image = image[size:]
    if not tables or len(set(tables)) != 1:
        raise ValueError("The base trees have different TPU policy tables")
    return tables[0]


def check_board_overlay(image):
    magic, size, _, stride, count, start, _, version = struct.unpack_from(">8I", image)
    if magic != 0xD7B7AB1E or size != len(image) or version != 0:
        raise ValueError("Unknown Android device-tree overlay image")
    models = []
    for index in range(count):
        length, offset = struct.unpack_from(">II", image, start + index * stride)
        for node, name, value in properties(image[offset:offset + length]):
            if name == "model":
                models.append(value.rstrip(b"\0").decode())
            if name in {"tpu_dvfs_table", "tpu_dvfs_table_size"}:
                raise ValueError(f"Overlay {index} supplies its own TPU policy table")
            if ((node == "/__fixups__" and name in {"edgetpu", "tpu_cooling"})
                or "janeiro" in node.lower()
                or (name == "target-path" and b"janeiro" in value.lower())):
                raise ValueError(f"Inspect overlay {index} for changes to its TPU target")
    if not any("CHEETAH MP" in model for model in models):
        raise ValueError("Cheetah production-board overlay missing")


def extract(inputs):
    table = base_table(inputs["bases"], inputs["table_source"])
    check_board_overlay(inputs["overlays"])
    # The module's build metadata identifies the kernel and the Janeiro source revisions.
    for key, prefix in [("driver", b"scmversion=g"), ("table_source", b"-g")]:
        revision = re.search(r"/\+/([a-f0-9]{40})/", INPUTS[key]["url"]).group(1)
        if prefix + revision[:12].encode() not in inputs["module"]:
            raise ValueError(f"Prebuilt module does not identify {key} revision")
    registration = re.search(rb'cfgs\.push_back\(\{"TPU",\s*\{(.*?)\}\}\);', inputs["residency"], re.S)
    states = {int(code): label.decode() for label, code in
              re.findall(rb'std::make_pair\("(\d+MHz)", "(\d+)"\)', registration.group(1))}
    if not states or any(int(name.removesuffix("MHz")) * 1000 != value for value, name in states.items()):
        raise ValueError("Unrecognized frequency unit in the TPU residency labels")
    config = json.loads(inputs["skin"])
    skin, = [sensor for sensor in config["Sensors"] if sensor["Name"] == "VIRTUAL-SKIN"]
    cooling, = [item for item in skin["BindedCdevInfo"] if item["CdevRequest"] == "tpu_cooling"]
    cdev, = [item for item in config["CoolingDevices"] if item["Name"] == "tpu_cooling"]
    if cdev["WritePath"] != "/dev/thermal/cdev-by-name/tpu_cooling/user_vote":
        raise ValueError("Unexpected cooling vote destination")
    rows = io.StringIO()
    writer = csv.writer(rows, lineterminator="\n")
    writer.writerow(["rising_skin_deg_c", "tpu_cooling_vote", "policy_argument",
                     "policy_mhz_equivalent", "named_residency_bin"])
    for threshold, vote in zip(skin["HotThreshold"], cooling["LimitInfo"], strict=True):
        value = table[vote]
        writer.writerow(["" if threshold == "NAN" else f"{threshold:g}", vote, value,
                         f"{value / 1000:g}", states.get(value, "")])
    return rows.getvalue()


INPUTS = json.loads((HERE / "sources.json").read_text())["inputs"]
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="replace the retained CSV")
    args = parser.parse_args()
    result = extract({key: fetch(record) for key, record in INPUTS.items()})
    output = HERE / "policy.csv"
    if args.write:
        output.write_text(result, encoding="utf-8")
    elif output.read_bytes() != result.encode():
        raise SystemExit("The retained policy.csv differs from the release extraction")
    print(f"{hashlib.sha256(result.encode()).hexdigest()}  policy.csv")
