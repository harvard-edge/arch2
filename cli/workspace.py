"""Locate the manuscript checkout for installed and source entry points."""

import os
from pathlib import Path

import yaml


def is_checkout(path: Path) -> bool:
    return (path / "CITATION.cff").is_file() and (path / "book").is_dir()


def find_root() -> Path:
    override = os.environ.get("ARCH2_ROOT")
    if override:
        return Path(override).expanduser().resolve()
    source = Path(__file__).resolve().parents[1]
    cwd = Path.cwd()
    for candidate in (source, cwd, *cwd.parents):
        if is_checkout(candidate):
            return candidate
    # Keep help available outside a checkout. The callback rejects operations
    # before any files are created when the project marker is absent.
    return cwd


def output_paths(book: Path) -> tuple[Path, str]:
    """Use the Quarto project output directory and book title for publication paths.

    Help and manifest validation must still start when the YAML is broken.
    The manifest loader reports the parse error with its source location.
    """
    fallback = (book / "_build", "Architecture-2.0")
    try:
        config = yaml.safe_load((book / "_quarto.yml").read_text(encoding="utf-8"))
    except (OSError, UnicodeError, yaml.YAMLError):
        return fallback
    if not isinstance(config, dict):
        return fallback
    project = config.get("project")
    metadata = config.get("book")
    if not isinstance(project, dict) or not isinstance(metadata, dict):
        return fallback
    directory = project.get("output-dir")
    title = metadata.get("title")
    if not isinstance(directory, str) or not isinstance(title, str):
        return fallback
    output = book / directory
    if (
        output.parent != book
        or output == book
        or output.name == ".."
        or output.is_symlink()
    ):
        return fallback
    stem = "-".join(title.split())
    if not stem or Path(stem).name != stem:
        return fallback
    return output, stem
