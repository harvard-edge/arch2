# Chapter 4 Figure Inventory

Image-backed figures currently used by the chapter:

- `ch04-cover-map.svg`: chapter overview mapping source data to representations, execution traces, world models, and handoff contracts.
- `fig-architecture-data-progression`: the chapter's progression from
  heterogeneous source artifacts through checked data, durable knowledge and
  current state, linked representations, and method handoff.
- `fig-split-brain-causality`: stale reference state diverging from current
  project state.
- `fig-execution-history`: accepted and rejected work linked to the state and
  conditions that produced it.
- `fig-tree-path-comparison` (label `fig-ch04-spatial-semantic-dilation`):
  declaration-to-use distance in token order and in the syntax tree, and the
  path to uses of other signals, drawn by
  `data/studies/32-tree-path-new-files/plot.py` from that study's committed data.

Moved to `08-evaluation` on 2026-12-24 with the benchmark comparison:

- `../../08-evaluation/images/fig-ch04-ast-complexity-cliff`

Moved to Chapter 5 with their owning method material:

- `../../05-methods/images/F5-architecture-world-model`: separate paths for
  prediction and tool observation.
- `../../05-methods/images/F5c-macro-placement`: policy and reward loop for macro
  placement.

No longer referenced by the chapter (the observation-source table replaced it):

- `fig-observation-source-choice`: property-specific observation paths that preserve source,
  coverage, cost, conditions, and blind spots without imposing a universal
  fidelity order.

Executable figure:

- `fig-public-code-to-rtl`: the OpenRTLSet C/C++ collection path from
  permissively licensed repositories through the authors' synthesizability
  screen and successful Vitis HLS conversion.

Removed 2026-09-29: the orphaned `fig-architecture-data-scarcity` figure, its dataset,
and its generators, and `fig-ch01-money-plot-data-gap-funnel.png`. None was referenced
by the chapter and none was verified.

Removed 2026-09-29: the first `fig-hardware-representation-dilation` (definition-use
token distance). Its token counts and syntax-node counts could not be re-derived from
the pinned source files with a real parser, so the figure was not verifiable. Rebuilt
the same day from a new, reproducible pyslang measurement of the same 344 files
(`data/studies/09-representation-dilation/`); no value from the deleted dataset was
reused.

Removed 2026-12-24: the second `fig-hardware-representation-dilation`, drawn from
`data/studies/09-representation-dilation/`. Its cutoffs were set after an estimate was
known and its early runs were not logged. Study 32 repeats the comparison on other files
with a plan committed first.
