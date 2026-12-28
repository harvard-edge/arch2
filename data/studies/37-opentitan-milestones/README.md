# OpenTitan block labels over time

OpenTitan records a design label (D0 to D3) and a verification label (V0 to V3) for each hardware block. This study
follows every change of those labels in the project's public history, up to commit
`92acf52cc985417cec106a9d654bfb3d0deaffd2` of December 28, 2026, and counts edits to handwritten RTL under each label.
It supports Figure `fig-ch03-opentitan-milestones` in Chapter 3.

- `collect.py CLONE_DIR` fetches the history and writes `label_changes.csv`, `rtl_edits.csv`, and the check files.
- `analyze.py` writes `timeline.csv`, `waits.csv`, `returns.csv`, `edit_rates.csv`, and `summary.json`.
- `plot.py` draws the figure from those files. `plot.py OUT_DIR` writes it elsewhere.
- `sh reproduce.sh NEW_DIR` does all three in a new folder and compares every file with this copy.

**Which blocks.** A block is eligible if a status file for it ever stood under `hw/ip`: 49 blocks. For those we read the
files there and under `hw/top_earlgrey/ip` and `hw/top_earlgrey/ip_autogen`, and used the highest version number on record
at each commit. 34 carried D2 and V2 (or later labels) together at some point. The rule leaves out `ast`, which carried
both but never had a status file under `hw/ip`. Records of `pwm` and `flash_ctrl` end in the paths we read while template
records remain in `hw/ip_templates`; `keymgr` was removed except for its README.

**What the labels mean.** D2: the specified features are implemented and frozen. D2S: the security countermeasures are in
as well. D3: known bugs fixed, lint and clock-domain checks clean, waivers reviewed, optimization done. V2, for simulation:
every planned test passes with at least one random seed, a nightly regression over many seeds is about 90% passing, and code
and functional coverage reach 90%. V2, for formal verification: 90% of the assertions are proven, with code coverage of 90%
and cone-of-influence coverage of 75%. Bug fixes are allowed after D2 and D3, and countermeasures after D2. A label is the
project's declaration; we did not check the work behind it.
[Stages](https://github.com/lowRISC/opentitan/blob/92acf52cc985417cec106a9d654bfb3d0deaffd2/doc/project_governance/development_stages.md),
[checklist](https://github.com/lowRISC/opentitan/blob/92acf52cc985417cec106a9d654bfb3d0deaffd2/doc/project_governance/checklist/README.md)

Limits, corrections, and the selection rule are in `provenance.yml`. A control in `summary.json` compares edits in the 180
days before and after each block's own D2 date with the same comparison at another block's D2 date.

The derived tables were extracted from OpenTitan's status files and commit records: label values, version numbers, commit
titles, and counts of changed lines. OpenTitan is copyright lowRISC contributors and distributed under the Apache License
2.0. Its license and notice are copied unchanged as `LICENSE-opentitan` and `NOTICE-opentitan`.
