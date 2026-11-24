"""Verify AMD source versions and extract matched full/quarter-range accumulator facts."""
import argparse
import csv
import hashlib
import json
import re
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

STUDY = Path(__file__).resolve().parent
SOURCE = "amd-floating-point.html"
IDENTITY = {"Device": "device", "Package": "package", "Speed Grade": "speed_grade",
            "A_Precision_Type": "precision", "Speedfile Status": "speedfile"}
PARAMETERS = {"C_Accum_Input_Msb": "input_msb", "C_Accum_Msb": "sum_msb", "C_Accum_Lsb": "lsb"}
RESOURCES = {"LUTs": "luts", "DSPs": "dsps"}
OUTPUT_FIELDS = {*RESOURCES, "FFs", "36k BRAMs", "18k BRAMs", "Fmax (MHz)"}


def verified_source(directory, name, source, fetch):
    path = directory / name
    if path.exists():
        content = path.read_bytes()
    elif fetch:
        with urllib.request.urlopen(source["url"], timeout=60) as response:
            content = response.read()
    else:
        raise FileNotFoundError(f"{path} is missing. Supply both snapshots or use --fetch.")
    if hashlib.sha256(content).hexdigest() != source["sha256"]:
        raise ValueError(f"{name} differs from the pinned release in source_manifest.json")
    if not path.exists():
        directory.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    return content


def read_configurations(html):
    pairs = {}
    for table in re.findall(r"<table\b.*?</table>", html, re.DOTALL):
        rows = ET.fromstring(table.replace("&nbsp;", " ")).findall(".//tr")
        headers = ["".join(cell.itertext()).strip() for cell in rows[1].findall("th")]
        for row in rows[2:]:
            values = ["".join(cell.itertext()).strip() for cell in row.findall("td")]
            record = dict(zip(headers, values, strict=True))
            if record["Operation_Type"] != "Accumulator":
                continue
            if record["A_Precision_Type"] != record["Result_Precision_Type"]:
                raise ValueError("Different input and output formats")
            key = tuple(record[field] for field in IDENTITY)
            pair = pairs.setdefault(key, {})
            variant = re.search(r"_(full|quarter)_range$", record["Configuration Name"])
            if not variant or variant[1] in pair:
                raise ValueError(f"Unexpected configuration for {key}")
            pair[variant[1]] = record
    if not pairs:
        raise ValueError("No accumulator pairs found")
    return pairs


def extract(pairs):
    for key, pair in sorted(pairs.items()):
        full, quarter = pair["full"], pair["quarter"]
        changed = {field for field in full if full[field] != quarter[field]}
        unmatched = changed - {"Configuration Name", *PARAMETERS, *OUTPUT_FIELDS}
        if unmatched:
            raise ValueError(f"Unmatched fields in {key}: {sorted(unmatched)}")
        observation = dict(zip(IDENTITY.values(), key, strict=True))
        for side, source in (("full", full), ("quarter", quarter)):
            observation[f"{side}_configuration"] = source["Configuration Name"]
            for original, field in (PARAMETERS | RESOURCES).items():
                observation[f"{side}_{field}"] = int(source[original])
        yield observation


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_cache", type=Path, help="Directory for local copies of the two AMD sources")
    parser.add_argument("--fetch", action="store_true", help="Download missing sources and verify their digests")
    parser.add_argument("--output", type=Path, default=STUDY / "observations.csv")
    args = parser.parse_args()
    manifest = json.loads((STUDY / "source_manifest.json").read_text())
    sources = {name: verified_source(args.source_cache, name, info, args.fetch)
               for name, info in manifest["sources"].items()}
    observations = list(extract(read_configurations(sources[SOURCE].decode("utf-8"))))
    with args.output.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=observations[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(observations)


if __name__ == "__main__":
    main()
