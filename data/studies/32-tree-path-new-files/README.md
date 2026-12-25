# Tree paths to a signal's own uses and to other signals' uses

Reference: *Architecture 2.0*, `fig-ch04-spatial-semantic-dilation`.

`PLAN.md` was committed before any distance was measured on these files. The study repeats
study 09 (`../09-representation-dilation/`), which failed its audit because its cutoffs
were set after an estimate was known and its early runs were not logged. This study uses
other files and no cutoff.

    python3 select_files.py    # clone the seven repositories and write manifest.csv
    python3 measure.py         # by_file.csv, pairs.csv.gz, summary.json; refuses to run twice
    python3 plot.py            # the figure

`measure.py --validate` reruns study 09's files and compares the results with its record.
`requirements.txt` pins the parser. `runs.jsonl` logs every run of these scripts. One extra
check, described next, ran outside it.

## Checked after the plan

One check was not planned. Among the 222 files in which the parser resolved at least 95%
of the names, the median ratio is also 1.000.

## Notes on the plan and the record

- `run_study.py` in the plan is `data/run_study.py`.
- Before the plan was written, the summary code was tried on study 09's files. That trial has no
  record of its own. The author keeps a transcript of the sessions privately.
- Study 09 did not log its first attempts or keep the code that made them. Its first four logged runs
  do not hash their code, and none of its seven logged runs hashes its inputs.
- In this study's log, the file selection, the validation run, and the first plot hash no inputs, and
  the second plot hashes only the plotting helper. The measurement hashes the plan
  and `manifest.csv`, which lists the hash of every source file. The last plot hashes its data.
- The plan calls for a particular sentence "if the result differs from study 09". Study 09's
  ratio was 0.999 and this one is 1.000. The chapter reports the earlier
  0.999. It leaves out the second half of the sentence, which says that the answer is different,
  because both intervals include one.
- The run log does not hash the two study 09 scripts that `measure.py` imports. They were at
  commit ea8308aa and have not changed since. Their SHA-256 hashes are
  `8983bebe35878f0c975d28ad0f82ebeef1f15a470647369f9b8c1f54451b6308` (`measure_tree_baseline.py`)
  and `b3548b053dbe7178f0e81ec22a0d96b481374182fb31caf6210d7722c5412e3b`
  (`measure_representation_dilation.py`).
- The intervals on the two slopes use study 09's bootstrap seed, 20260929, which `summary.json`
  does not record.
- `by_file.csv` gives nine files the status "no use of a different signal in the same module". That
  is right for two of them. Five have no tree path, and two are packages whose pairs lie outside any
  module. None of the nine enters the comparison, so no number changes.
- 318 files have a declaration-use pair and 313 have a tree path. In 76 of the 318, some or all
  pairs have no tree path. `pairs.csv.gz` holds the 53,604 pairs with a path and leaves out the
  other 692. It does not hold the sampled uses of other signals, which `measure.py` draws again
  from the seed.
- Offsets in `pairs.csv.gz` are positions in the preprocessed source. Text that comes from one
  macro can share an offset, so a pair of offsets is not a unique key.
- The binding share counts expression names spelled like a declared signal at whose position the
  parser resolved an expression. It does not confirm that the name resolved to that signal.
- The parser ignored modules with missing definitions, and `cc_clk_mux_glitch_free.sv` was given
  4 for its one required parameter.
- The check on 222 files above ran outside the run log. No number in the book uses it.
- The parser reported 2,551 semantic errors, 2,547 of them in `axi`. The cause of the low
  binding share there was not tested.
