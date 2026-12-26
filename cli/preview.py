"""Chapter selection and isolated Quarto input for book previews."""

from contextlib import contextmanager
from pathlib import Path
import shutil
import tempfile
from typing import Iterator

import yaml

from cli.diagnostics import fail


def resolve_chapter(name: str, book: Path, entries: list[Path]) -> Path:
    """Resolve declared sources only, rejecting ambiguous partial names."""
    requested = Path(name)
    candidates = {requested.resolve(), (book / requested).resolve()}
    sources = [
        entry
        for entry in entries
        if entry.is_relative_to(book.resolve()) and entry.is_file()
    ]
    exact = [
        entry
        for entry in sources
        if entry in candidates or entry.stem == name or entry.parent.name == name
    ]
    matches = exact or [entry for entry in sources if name in entry.stem]
    if len(matches) == 1:
        return matches[0]
    if matches:
        paths = ", ".join(str(entry.relative_to(book)) for entry in matches)
        fail(
            "preview",
            "ambiguous-chapter",
            name,
            f"Choose an exact path from {paths}.",
            exit_code=2,
        )
    fail(
        "preview",
        "unknown-chapter",
        name,
        "Use a chapter slug or a QMD path listed in book/_quarto.yml.",
    )


@contextmanager
def preview_project(
    book: Path, config: dict, target: Path, build_dir: Path
) -> Iterator[Path]:
    """Quarto merges chapter lists in profiles. Edit a disposable project instead."""
    with tempfile.TemporaryDirectory(prefix="arch2-preview-") as directory:
        root = Path(directory)
        project = root / book.name
        shutil.copytree(
            book,
            project,
            ignore=shutil.ignore_patterns(build_dir.name, ".quarto", "_freeze"),
        )
        # Executable cells resolve study inputs relative to book/scripts.
        data = book.parent / "data"
        if data.is_dir():
            (root / data.name).symlink_to(data, target_is_directory=True)
        shared = book.parent / "_global"
        if shared.is_dir():
            shutil.copytree(shared, root / shared.name)
        chapter = target.relative_to(book).as_posix()
        config["book"]["chapters"] = list(dict.fromkeys(["index.qmd", chapter]))
        config["book"]["appendices"] = []
        config.setdefault("project", {"type": "book"})["output-dir"] = build_dir.name
        (project / "_quarto.yml").write_text(
            yaml.safe_dump(config, sort_keys=False), encoding="utf-8"
        )
        yield project
