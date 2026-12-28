#!/usr/bin/env python3
"""Count explicitly prompted erratum configuration options in pinned Kconfig files.

    python3 reproduce.py                 count, recompute every output, and draw the figure
    python3 reproduce.py --draw OUT_DIR  draw the figure from the retained release_counts.csv only
"""
import csv
import datetime
import json
from pathlib import Path
import re
import sys
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE.parent))
from book._python.plots import COLORS, apply_style, save_figure_bundle
from evidence_bundle import verify_sources, record_build


def write_csv(name, rows):
    with (HERE / name).open("w") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def extract(text):
    blocks = list(
        re.finditer(
            r"^config (\w+)\n(.*?)(?=^(?:config |menuconfig |endmenu|menu |choice|endchoice)|\Z)",
            text,
            re.M | re.S,
        )
    )
    assert len(blocks) == len(re.findall(r"^config ", text, re.M))
    result = []
    for b in blocks:
        name, body = b.groups()
        if not re.search(r"(?:^|_)ERRAT(?:UM|A)(?:_|$)", name):
            continue
        prompt = re.search(r'^\s*bool\s+"([^"]+)"', body, re.M)
        result.append(
            {
                "symbol": name,
                "source_line": text.count("\n", 0, b.start()) + 1,
                "included": bool(prompt),
                "prompt": prompt.group(1) if prompt else "",
                "reason": "Named erratum option with a bool prompt"
                if prompt
                else "No bool prompt; tool capability helper",
            }
        )
    assert len({r["symbol"] for r in result}) == len(result)
    return result


DESTINATION = "book/contents/chapters/09-transfer/images/fig-ch09-linux-arm64-errata-workarounds"
TEXT_WIDTH_IN = 126 / 25.4  # the canvas is the printed width, so font sizes are printed sizes
LABEL, TICK = 7.3, 7.1


def draw(*stems):
    """Draw the figure from release_counts.csv: one stacked bar per sampled release."""
    with (HERE / "release_counts.csv").open(encoding="utf-8") as handle:
        saved = list(csv.DictReader(handle))
    first = [int(s["present_in_v4_4"]) for s in saved]
    later = [int(s["other_options"]) for s in saved]
    totals = [int(s["options"]) for s in saved]
    assert totals == [a + b for a, b in zip(first, later)]
    x = range(len(saved))
    apply_style()
    fig, ax = plt.subplots(figsize=(TEXT_WIDTH_IN, 2.75))
    fig.subplots_adjust(left=0.085, right=0.99, top=0.975, bottom=0.2)
    ax.bar(
        x, first, color=COLORS["evidence"], width=0.66, zorder=3,
        label="Options already present in v4.4",
    )
    ax.bar(
        x, later, bottom=first, color=COLORS["designspace"], width=0.66, zorder=3,
        label="Other options present in that release",
    )
    for i, total in enumerate(totals):
        ax.text(i, total + 1.2, str(total), ha="center", fontsize=TICK, color=COLORS["ink"])
    ax.set_xticks(list(x), [s["tag"] + "\n" + s["date"][:4] for s in saved])
    ax.set_ylim(0, 60)
    ax.set_yticks(range(0, 61, 10))
    ax.set_ylabel("Selectable workaround options", fontsize=LABEL)
    ax.set_xlabel("Selected Linux releases (equally spaced snapshots)", fontsize=LABEL)
    ax.tick_params(labelsize=TICK, pad=2)
    ax.grid(axis="y", color=COLORS["grid"], lw=0.5, zorder=0)
    ax.grid(axis="x", visible=False)
    ax.legend(
        loc="upper left", fontsize=TICK, frameon=True, facecolor="white", edgecolor="none",
        framealpha=1.0, borderpad=0.2,
    )
    for stem in stems:
        save_figure_bundle(fig, stem, bbox_inches=None)
    plt.close(fig)
    print("bars", len(totals), "of", len(saved), "releases", totals)


def main():
    manifest = verify_sources(HERE)
    pins = json.loads((HERE / "pins.json").read_text())
    entries, series, original, previous = [], [], None, set()
    for pin in pins:
        path = f"raw/{pin['tag']}/arch/arm64/Kconfig"
        found = extract((HERE / path).read_text())
        names = {r["symbol"] for r in found if r["included"]}
        if original is None:
            original = names
        series.append(
            {
                "tag": pin["tag"],
                "date": pin["date"][:10],
                "commit": pin["commit"],
                "options": len(names),
                "present_in_v4_4": len(names & original),
                "other_options": len(names - original),
                "added_since_previous_snapshot": ";".join(sorted(names - previous))
                if previous
                else "",
                "absent_since_previous_snapshot": ";".join(sorted(previous - names)),
            }
        )
        entries.extend(
            {**pin, **r, "path": path, "present_in_v4_4": r["symbol"] in original}
            for r in found
        )
        previous = names
    assert (
        len(series) == 10 and series[0]["options"] == 10 and series[-1]["options"] == 52
    )
    write_csv("options.csv", entries)
    write_csv("release_counts.csv", series)
    # Keep the documentation as a separate source, including discrepancies.
    registry = []
    docpath = "raw/v6.12/Documentation/arch/arm64/silicon-errata.rst"
    for lineno, line in enumerate((HERE / docpath).read_text().splitlines(), 1):
        if not line.startswith("|"):
            continue
        cols = [c.strip() for c in line.strip("|").split("|")]
        if len(cols) != 4 or cols[0] == "Implementor":
            continue
        if not cols[0]:
            assert registry
            for key, value in zip(
                ("implementor", "component", "erratum_ids", "config"), cols
            ):
                registry[-1][key] += value
        else:
            registry.append(
                dict(
                    zip(("implementor", "component", "erratum_ids", "config"), cols),
                    source_line=lineno,
                )
            )
    assert len(registry) == 115 and all(r["config"] for r in registry)
    write_csv("registry.csv", registry)
    registry_names = {r["config"] for r in registry if r["config"] != "N/A"}
    summary = {
        "release_snapshots": len(series),
        "first": series[0],
        "last": series[-1],
        "original_options_present_in_every_sampled_release": all(
            s["present_in_v4_4"] == len(original) for s in series
        ),
        "years_between_endpoints": (
            datetime.date.fromisoformat(series[-1]["date"])
            - datetime.date.fromisoformat(series[0]["date"])
        ).days
        / 365.2425,
        "registry_only_names": sorted(registry_names - previous),
        "counted_Kconfig_names_absent_from_registry": sorted(previous - registry_names),
    }
    (HERE / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    draw(HERE / "figure", ROOT / DESTINATION)
    record_build(
        HERE,
        {
            "source_files_hash_verified": len(manifest["files"]),
            "release_snapshots": len(series),
            "all_config_blocks_parsed": True,
            "excluded_helpers_retained": True,
            "registry_disagreements_retained_separately": True,
        },
        "Static extraction from pinned Linux source and arithmetic; no kernel build, hardware execution, performance measurement, or independent semantic audit.",
    )
    print({k: v for k, v in summary.items() if k not in ("first", "last")})


if __name__ == "__main__":
    if sys.argv[1:2] == ["--draw"]:
        draw(Path(sys.argv[2]) / Path(DESTINATION).name)
    else:
        main()
