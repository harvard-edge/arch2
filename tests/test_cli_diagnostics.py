"""Exercise the public CLI contract, including failed and composed runs."""

import json
import subprocess

import pytest
from typer.testing import CliRunner

from cli import book
from cli.workspace import output_paths


def invoke(*args):
    return CliRunner().invoke(book.app, list(args))


def test_machine_output_is_scoped_to_one_invocation(monkeypatch):
    def run(cmd, **kwargs):
        return subprocess.CompletedProcess(cmd, 0, "tool output", "")

    monkeypatch.setattr(book, "_run", run)
    result = invoke("--format", "json", "book", "validate", "registries")
    assert result.exit_code == 0
    gates = json.loads(result.stdout)["gates"]
    assert [gate["gate"] for gate in gates] == [
        "registry contracts",
        "AWESOME registry mirror",
    ]
    assert "passed" in invoke("validate", "registries").stdout


def test_failed_composite_keeps_previous_gates_and_exit_code(monkeypatch):
    def run(cmd, **kwargs):
        if "--check" in cmd:
            return subprocess.CompletedProcess(
                cmd, 7, "", "registry.yml:42 invalid entry"
            )
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr(book, "_run", run)
    result = invoke("--format", "json", "validate", "registries")
    assert result.exit_code == 7
    passed, failed = json.loads(result.stdout)["gates"]
    assert passed["findings"] == []
    error = failed["findings"][0]
    assert error["exit_code"] == 7
    assert "registry.yml:42" in error["message"]
    assert error["action"]


@pytest.mark.parametrize("fmt", ["json", "ndjson"])
@pytest.mark.parametrize(
    "command",
    [["verify", "pdf", "--pdf"], ["verify", "figures", "--pdf"], ["layout", "scan"]],
)
def test_invalid_pdf_is_actionable(tmp_path, fmt, command):
    path = tmp_path / "bad [draft].pdf"
    path.write_text("truncated")
    result = invoke("--format", fmt, "book", *command, str(path))
    assert result.exit_code == 1
    report = json.loads(result.stdout)
    finding = report["findings"][0] if fmt == "json" else report
    assert finding["code"] == "invalid-pdf"
    assert finding["location"] == str(path)
    assert "build --pdf" in finding["action"]
    assert not finding["fixable"]


def test_doctor_reports_missing_tools_and_fails(monkeypatch):
    monkeypatch.setattr(book.shutil, "which", lambda name: None)
    result = invoke("--format", "json", "doctor")
    assert result.exit_code == 1
    findings = json.loads(result.stdout)["findings"]
    assert any(f["location"] == "quarto" and "PATH" in f["action"] for f in findings)
    assert all(f["code"] == "missing-tool" for f in findings)


def test_preview_failure_preserves_original_config_and_build(tmp_path, monkeypatch):
    root = tmp_path
    source = root / "book"
    source.mkdir()
    (root / "CITATION.cff").touch()
    config = source / "_quarto.yml"
    original = "project: {type: book, output-dir: _build}\nbook: {chapters: [index.qmd, demo.qmd]}\n"
    config.write_text(original)
    (source / "index.qmd").touch()
    (source / "demo.qmd").touch()
    build = source / "_build"
    build.mkdir()
    (build / "index.html").write_text("previous build")
    monkeypatch.setattr(book, "ROOT", root)
    monkeypatch.setattr(book, "BOOK_DIR", source)
    monkeypatch.setattr(book, "BUILD_DIR", build)
    monkeypatch.setattr(book, "LOG_DIR", build / "logs")
    monkeypatch.setattr(book.shutil, "which", lambda name: name)

    def run(cmd, **kwargs):
        assert cmd[2] != str(source)
        return subprocess.CompletedProcess(cmd, 9, "", "demo.qmd:3 invalid syntax")

    monkeypatch.setattr(book, "_run", run)
    result = invoke("--format", "json", "book", "preview", "demo")
    assert result.exit_code == 9
    finding = json.loads(result.stdout)["findings"][0]
    assert "demo.qmd:3" in (root / finding["log"]).read_text()
    assert config.read_text() == original
    assert (build / "index.html").read_text() == "previous build"
    assert "Done" not in result.output


def test_output_paths_come_from_quarto(tmp_path):
    (tmp_path / "_quarto.yml").write_text(
        "project: {output-dir: local}\nbook: {title: My Book}\n"
    )
    assert output_paths(tmp_path) == (tmp_path / "local", "My-Book")


def test_invalid_workspace_fails_before_writing(tmp_path, monkeypatch):
    monkeypatch.setattr(book, "ROOT", tmp_path)
    result = invoke("--format", "json", "book", "build")
    assert result.exit_code == 1
    assert json.loads(result.stdout)["findings"][0]["code"] == "missing-workspace"
    assert not list(tmp_path.iterdir())


def test_invalid_project_mapping_stops_preview(tmp_path, monkeypatch):
    monkeypatch.setattr(book, "BOOK_DIR", tmp_path)
    (tmp_path / "_quarto.yml").write_text("project: false\nbook: {chapters: []}\n")
    result = invoke("--format", "json", "book", "preview", "demo")
    assert result.exit_code == 1
    finding = json.loads(result.stdout)["findings"][0]
    assert finding["code"] == "invalid-quarto-config"
    assert "project" in finding["message"]


def test_stale_edit_does_not_partially_rewrite_sources(tmp_path, monkeypatch):
    monkeypatch.setattr(book, "ROOT", tmp_path)
    source = tmp_path / "book"
    source.mkdir()
    (tmp_path / "CITATION.cff").touch()
    monkeypatch.setattr(book, "BOOK_DIR", source)
    first = source / "first.qmd"
    first.write_bytes(b"old\r\n")
    (source / "second.qmd").write_text("changed")
    findings = [
        book.Finding("error", "test", f"book/{name}.qmd:1", "edit", "old", "new")
        for name in ("first", "second")
    ]
    monkeypatch.setattr(book, "source_repairable_findings", lambda: findings)
    result = invoke("--format", "json", "book", "fix", "--apply")
    assert result.exit_code == 1
    error = json.loads(result.stdout)["findings"][0]
    assert error["code"] == "stale-repair"
    assert error["location"] == "book/second.qmd:1"
    assert first.read_bytes() == b"old\r\n"


def test_fix_interleaved_units_on_one_line(tmp_path, monkeypatch):
    monkeypatch.setattr(book, "ROOT", tmp_path)
    source = tmp_path / "book"
    source.mkdir()
    monkeypatch.setattr(book, "BOOK_DIR", source)
    path = source / "power.qmd"
    path.write_bytes(b"From 5 W to 12 W and back to 5 W.\r\n")
    findings = book.prose_style_findings([path])
    edits = [finding for finding in findings if finding.code == "si-unit-spacing"]
    assert len(edits) == 3
    applied, _ = book.apply_fixable_findings(edits)
    assert applied == 3
    assert path.read_bytes() == b"From 5\\ W to 12\\ W and back to 5\\ W.\r\n"


def test_line_edits_use_source_order_without_matching_replacements():
    edits = [("B", "C"), ("A", "B"), ("A", "B")]
    assert book.apply_line_edits("ABA", edits) == "BCB"
    assert edits == [("B", "C"), ("A", "B"), ("A", "B")]
    with pytest.raises(ValueError):
        book.apply_line_edits("AB", [("AB", "C"), ("B", "D")])
