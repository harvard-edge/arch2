"""Per-invocation output for human readers and automated repair clients."""

from __future__ import annotations

import json
import re
from contextvars import ContextVar
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, NoReturn

import typer
from rich.console import Console
from rich.table import Table
from rich.text import Text
from typer.core import TyperGroup


class FindingFormat(str, Enum):
    """How findings are rendered.

    ``table`` is for a human at a terminal. ``json`` and ``ndjson`` are for a
    program or an agent applying the repairs; both keep every path intact,
    which the Rich table cannot promise once a column has to wrap.
    """

    table = "table"
    json = "json"
    ndjson = "ndjson"


@dataclass(frozen=True)
class Finding:
    """One rule violation.

    The first four attributes describe the violation. For a source edit, ``span`` is
    the exact source substring at fault, ``replacement`` is what it should
    become, and ``context`` is the unwrapped source line the span sits in.
    Operational failures can include a recovery action, transcript path and
    child process exit code.

    A rule that can fill ``span`` and ``replacement`` describes a deterministic
    edit, which is the same property that makes it safe to gate on. A rule that
    can offer neither is asking for a judgment call and generally belongs at
    warning severity.
    """

    severity: str
    code: str
    location: str
    message: str
    span: str | None = None
    replacement: str | None = None
    context: str | None = None
    action: str | None = None
    log: str | None = None
    exit_code: int | None = None

    @property
    def fixable(self) -> bool:
        """True when the finding carries a deterministic edit."""
        return self.span is not None and self.replacement is not None

    def as_record(self) -> dict[str, Any]:
        """Render as a flat record with the file path and line split out.

        ``location`` is a display string and not always a file position; a
        citation-reuse finding locates a BibTeX key, not a line. Splitting is
        therefore best-effort, and ``path``/``line`` stay absent when the
        location is not ``file:line``.
        """
        record: dict[str, Any] = {
            "severity": self.severity,
            "code": self.code,
            "location": self.location,
            "message": self.message,
            "fixable": self.fixable,
        }
        match = re.match(r"^(?P<path>.+?):(?P<line>\d+)$", self.location)
        if match:
            record["path"] = match.group("path")
            record["line"] = int(match.group("line"))
        for key in ("span", "replacement", "context", "action", "log", "exit_code"):
            value = getattr(self, key)
            if value is not None:
                record[key] = value
        return record


@dataclass
class Report:
    format: FindingFormat
    gates: list[dict] = field(default_factory=list)
    console: Console = field(init=False)

    def __post_init__(self) -> None:
        self.console = Console(stderr=self.format != FindingFormat.table)

    def finish(self) -> None:
        if self.format == FindingFormat.json:
            # Preserve the original single-gate schema. A composed check may
            # stop at any gate, so keep the completed gates in execution order.
            result = self.gates[0] if len(self.gates) == 1 else {"gates": self.gates}
            print(json.dumps(result, indent=2))


_current: ContextVar[Report | None] = ContextVar("arch2_report", default=None)
_default_console = Console()


def start_report(ctx: typer.Context, output_format: FindingFormat) -> None:
    report = Report(output_format)
    token = _current.set(report)
    ctx.call_on_close(lambda: _current.reset(token))
    ctx.call_on_close(report.finish)


def machine_mode() -> bool:
    report = _current.get()
    return report is not None and report.format != FindingFormat.table


def _console() -> Console:
    report = _current.get()
    return report.console if report else _default_console


def progress(*args: Any, **kwargs: Any) -> None:
    _console().print(*args, **kwargs)


def console_width() -> int:
    return _console().width


def emit(rows: list[Finding], title: str) -> None:
    report = _current.get()
    if report and report.format == FindingFormat.ndjson:
        for finding in rows:
            print(json.dumps({"gate": title, **finding.as_record()}))
        return
    if report and report.format == FindingFormat.json:
        report.gates.append(
            {
                "gate": title,
                "summary": {
                    "total": len(rows),
                    "errors": sum(row.severity == "error" for row in rows),
                    "warnings": sum(row.severity == "warning" for row in rows),
                    "fixable": sum(row.fixable for row in rows),
                    "codes": sorted({row.code for row in rows}),
                },
                "findings": [row.as_record() for row in rows],
            }
        )
        return
    if not rows:
        progress(f"[green]passed[/green] {title}")
        return

    table = Table(title=title, show_lines=False)
    table.add_column("Severity", style="bold")
    table.add_column("Code")
    table.add_column("Location", overflow="fold")
    table.add_column("Message", overflow="fold")
    for finding in rows:
        style = "red" if finding.severity == "error" else "yellow"
        table.add_row(
            f"[{style}]{finding.severity}[/{style}]",
            finding.code,
            Text(finding.location),
            Text(" ".join(filter(None, (finding.message, finding.action)))),
        )
    progress(table)


def fail(
    gate: str, code: str, location: str, message: str, *, exit_code: int = 1
) -> NoReturn:
    emit([Finding("error", code, location, message)], gate)
    raise typer.Exit(exit_code)


class Arch2Group(TyperGroup):
    """Translate expected runtime failures at the CLI boundary only."""

    def invoke(self, ctx: typer.Context) -> Any:
        try:
            return super().invoke(ctx)
        except FileNotFoundError as exc:
            fail(
                "execution",
                "missing-path",
                str(exc.filename),
                "Check the path and working directory. For a missing executable, run arch2 doctor and check PATH.",
            )
        except PermissionError as exc:
            fail(
                "execution",
                "permission-denied",
                str(exc.filename),
                f"{exc.strerror}. Check read, write or execute permissions for this path.",
            )
        except UnicodeDecodeError as exc:
            fail(
                "execution",
                "invalid-encoding",
                ctx.invoked_subcommand or "arch2",
                f"{exc}. Save the input as UTF-8 and retry.",
            )
        except OSError as exc:
            fail(
                "execution",
                "io-error",
                str(exc.filename or ctx.invoked_subcommand),
                f"{exc}. Check the file path, permissions and available disk space.",
            )
