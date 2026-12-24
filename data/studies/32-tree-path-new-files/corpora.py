"""Repositories, commits, and folders measured by study 32. See PLAN.md."""
from __future__ import annotations

import sys
from pathlib import Path

STUDY = Path(__file__).resolve().parent
sys.path.insert(0, str(STUDY.parent / "09-representation-dilation"))

import measure_representation_dilation as m  # noqa: E402

CACHE = STUDY / ".cache" / "repos"
MANIFEST = STUDY / "manifest.csv"

# The commits are the default-branch heads on 2026-12-24. Every .v or .sv file in
# the listed folders enters the manifest. include_dirs and support_globs are
# relative to the cache, because axi needs headers and modules from common_cells.
NEW = [
    {
        "corpus": m.Corpus(name, "production", f"https://github.com/{repo}", commit, checkout, "", False,
                           include_dirs=includes, support_globs=support),
        "select": select,
    }
    for name, repo, commit, checkout, select, includes, support in (
        ("common_cells", "pulp-platform/common_cells", "1adcbe9310df0486372aece00843cb9bb19e2278", "common_cells",
         ("src/*.sv",), ("common_cells/include",), ("common_cells/src/*.sv",)),
        ("axi", "pulp-platform/axi", "5210dd43453c63c596d5bad32c4e751dec1396e3", "axi",
         ("src/*.sv",), ("axi/include", "common_cells/include"), ("axi/src/*.sv", "common_cells/src/*.sv")),
        ("verilog-axis", "alexforencich/verilog-axis", "48ff7a7e2ef782cf778d47910cf85835c64b1bce", "verilog-axis",
         ("rtl/*.v",), ("verilog-axis/rtl",), ("verilog-axis/rtl/*.v",)),
        ("verilog-axi", "alexforencich/verilog-axi", "516bd5dadc3365b7f9e225d2af8fe0b8d804fe53", "verilog-axi",
         ("rtl/*.v",), ("verilog-axi/rtl",), ("verilog-axi/rtl/*.v",)),
        ("CV32E40P", "openhwgroup/cv32e40p", "b353438ff469c030c89f6804f3b24a2852880e8b", "cv32e40p",
         ("rtl/*.sv",),
         ("cv32e40p/rtl/include", "cv32e40p/rtl/vendor/pulp_platform_common_cells/include"),
         ("cv32e40p/rtl/include/*.sv", "cv32e40p/rtl/*.sv",
          "cv32e40p/rtl/vendor/pulp_platform_fpnew/src/*.sv")),
        ("ultraembedded", "ultraembedded/riscv", "7ae6f803e30f78c6ea3121e73c3adf50ff912730", "ultraembedded-riscv",
         ("core/riscv/*.v",), ("ultraembedded-riscv/core/riscv",), ("ultraembedded-riscv/core/riscv/*.v",)),
        ("ZipCPU", "ZipCPU/zipcpu", "42606d2d6ef55df313772232977621b2d72f0159", "zipcpu",
         ("rtl/**/*.v",), ("zipcpu/rtl", "zipcpu/rtl/core"), ("zipcpu/rtl/**/*.v",)),
    )
]


def old(root: Path) -> list[dict]:
    """Study 09's corpora in the same form, used only to validate the runner."""
    out = []
    for c in m.CORPORA:
        out.append({"corpus": m.Corpus(c.name, c.group, c.url, c.commit, c.checkout, c.legacy_label, c.standalone,
                                       include_dirs=tuple(f"{c.checkout}/{d}" for d in c.include_dirs),
                                       support_globs=tuple(f"{c.checkout}/{g}" for g in c.support_globs),
                                       predefines=c.predefines, macro_required_params=c.macro_required_params)})
    return out
