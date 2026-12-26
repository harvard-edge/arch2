# Arch2 CLI

Run from an Arch2 checkout with the [contributor environment](../.github/CONTRIBUTING.md#building-the-site-locally) active. The installed `arch2`, the checkout launcher `./arch2`, and `python3 -m cli` use the same application. The CLI looks for `CITATION.cff` and `book/` beside the source package, then in the current directory and its parents. Set `ARCH2_ROOT` to an absolute checkout path to select a different worktree explicitly.

## Everyday commands

```sh
arch2 doctor
arch2 book check precommit
arch2 book preview 01-moonshot
arch2 book build --pdf --keep-tex
arch2 book verify pdf
arch2 book check standard
arch2 book check strict
```

Use `arch2 book --help` to find command groups. Existing shortcuts such as `arch2 check precommit` still work. Precommit checks sources without building. Standard checks require rendered artifacts. Strict adds SVG text-fit checks. A build without format flags requests HTML, PDF, and EPUB.

Preview accepts a chapter slug or a QMD path in `book/_quarto.yml`. It renders a temporary copy of the project and saves the result under `.arch2/preview/`. It uses the checkout's study data. The publication build uses the output directory and title in the Quarto manifest. Keep the output directory dedicated to generated files.

## Diagnostics for scripts and agents

Put the format option before the command. Parse stdout and keep stderr for progress. Check the exit code even when stdout is empty.

```sh
arch2 --format json book check precommit > checks.json
arch2 --format ndjson book verify pdf --pdf draft.pdf > findings.ndjson
arch2 --format json book fix
```

JSON returns one object per invocation. A single gate has `gate`, `summary`, and `findings`. Multiple gates appear in execution order in `gates`. A command with no findings report can return an empty `gates` list. Checks stop at the first blocking gate, so later checks may be absent. NDJSON emits one record for each finding, including its gate. A clean run can produce zero lines. Help and argument parsing use Typer's normal terminal output.

Read the finding's `code`, `location`, and `message`. When available, `action` gives a recovery step. A failing subprocess can include its `exit_code` and a `log` path relative to the checkout. Use that file for the complete transcript. Diagnostics carry a bounded excerpt. For `file:line` locations, `path` and `line` identify the source. Other locations can identify a tool or citation key.

A `fixable` finding supplies an exact `span` and `replacement`. Verify the source still matches before editing. Run `arch2 book fix` for a dry run. Use `--apply` only when you intend to write the edits. Rerun the original gate after making a change.

| Exit | Meaning |
| --- | --- |
| 0 | Command completed. Advisory findings may be present. |
| 1 | A blocking finding or operational error stopped the command. |
| 2 | Invalid command arguments or options. |
| Other nonzero | A subprocess failed. Check the reported status and log. |

`doctor` checks tool availability and enforces the EPUBCheck version used by the publication gate. A missing PDF is informational. For a version mismatch, follow the pinned installer instructions in the contributor guide.

## Maintenance

`book.py` registers commands and owns manuscript checks. `diagnostics.py` owns finding records and output. `workspace.py` discovers the checkout and output paths. `preview.py` resolves chapters and stages preview inputs. Keep the compatibility imports in `arch2.py` working.

For a new validation, return findings with a stable code and an actionable message. Use the shared gate emitter for results and the subprocess failure handler for failed tools. Keep progress off machine stdout. Test both the exit status and parsed output through the public command.

Run `python -m pytest` for the repository tests. The optional full simulator replay requires the separate [study dependencies](../data/studies/ai_systolic_array_study/requirements.txt) in a Python 3.11 environment.
