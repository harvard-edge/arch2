# When a GPU call beats the host for matrix products, repeated under stricter rules

Reference: *Architecture 2.0*, `fig-ch02-offload-break-even`.

`PLAN.md` was committed at 761d9e44, before any timed run. It says why the runs of study 34
(`../34-offload-planned/`) were repeated. Studies 27 and 34 stay as they are.

    sh data/studies/35-offload-repeat/run_all.sh   # from the repository root; the five runs
    python3 analyze.py                             # checks the plan's conditions; medians.csv, summary.json
    python3 plot_print.py                          # figure.* here and the chapter's copy
    python3 check_runs.py                          # stricter checks on the raw files, added after the runs

`plot.py` is the script logged with the runs, and `check_runs.py` requires it unchanged. It draws the
same chart with smaller lettering. `plot_print.py` draws the version in the book.

Do not run the `plot.py` of study 27, 34, or 35 on its own. Each writes to the same chapter image.

`raw/run-K.csv` holds every timed repetition. `raw/run-K.host.json` holds the machine, the
software versions, the power source, the load, the hashes of the plan and script, and the
processor time used. `runs.jsonl` logs every attempt, including the smoke test and the trial of the
analysis that came before the plan was committed.

## Result

| First size at which the GPU's median is lower | Run 1 | Run 2 | Run 3 | Run 4 | Run 5 |
| --- | ---: | ---: | ---: | ---: | ---: |
| One product, operands on the GPU | 768 | 1,024 | 768 | 768 | 512 |
| One product, copies in and out | 1,024 | 1,536 | 1,024 | 1,024 | 1,536 |
| Sixteen separate calls | 512 | 768 | 768 | 512 | 512 |
| One batched call | 256 | 256 | 256 | 256 | 192 |

Every GPU arm stayed ahead at every larger size. `summary.json` holds all the numbers.

## Notes on the runs

- All five runs finished on the first attempt. The session that started them ran no other command,
  edited no file, and started no agent until the last one ended. The author keeps its transcript
  privately. The SHA-256 of the archived file is
  ba23e9341ca859dcabe689b25a329e1dfc42916127459f866bc15a574e95a526.
- The load average was below 6 at the start of every run. It rose to 8.7 by the end of run 1 and
  8.1 by the end of run 3, so other programs were at work on the laptop during those runs. The plan
  sets no limit for the end of a run.
- The runs did not follow one another at once. The script waited up to six minutes for the load to
  fall.
- An audit found that `analyze.py` would accept some impossible inputs, such as an infinite time or
  a wrong run order. `check_runs.py` rejects them. It was written after the runs, and the five runs
  pass it. `analyze.py` stays as it was committed, and no result changed.
- The host process used at most about one core's worth of processor time in every host timing.
- All logged runs were made with uncommitted changes elsewhere in the repository. The plan and the
  scripts matched the commit, as `study_folder_changes` in each host file shows.

## Limits

One laptop, one session, one PyTorch release, and 32-bit products only. The CPU and GPU share
memory, so the copies do not cross a discrete link. The two GPU versions of the sixteen products
use different operations and allocate their outputs differently, so their ratio is not the cost of
waiting alone. No size between grid points was timed.
