# When a GPU call beats the host for matrix products, measured again

The chapter now shows study 35 (`../35-offload-repeat/`), which repeats these runs under stricter
rules. An audit reproduced the numbers here and failed the record.

`PLAN.md` was committed at 21d3e4ea, before any run. It replaces study 27
(`../27-offload-break-even/`), which stays as the record of a study that failed its audit.

    python3 collect.py --run-id K    # K from 1 to 5, one fresh process per run
    python3 analyze.py               # medians.csv and summary.json
    python3 plot.py                  # figure.* here and the chapter's copy

Do not run this `plot.py` or study 27's. Each writes to the same chapter image.

`raw/run-K.csv` holds every timed repetition. `raw/run-K.host.json` holds the machine, the
software versions, the power source, the load, the hashes of the plan and script, and the
processor time used. `runs.jsonl` logs every attempt.

## Result

The batched call first led at 256 in every run, and the sixteen separate calls at 512 or 768.
One product first led at 768 or 1,024 with its operands on the GPU and at 1,024 or 1,536 with
copies. Every GPU arm stayed ahead at every larger size. `summary.json` holds all the numbers.

## Notes on the runs

- One start was refused because the laptop was on battery power. It timed nothing. The five runs
  followed and are the whole sample.
- The plan says that no agent of this project would be at work during a run. No audit or labeling
  agent ran. The session that started the runs made short text edits and status checks during
  them.
- The load average was below the limit of 6 at the start of every run. It was 6.02 at the end of
  run 3. The plan sets no limit for the end.
- The first four runs took 48 to 50 seconds, just under the expected range of 50 to 300, which was
  a guess made before any full run.
- The host process used about one core's worth of processor time in every host timing except one,
  the single product of size 16 in run 1 (0.25).
- The figure was drawn twice from the same table. The second log entry adds the shared style file to
  the inputs.
- All logged runs were made with uncommitted changes elsewhere in the repository. `PLAN.md` and
  `collect.py` matched the commit, as `study_folder_changes` in each host file shows.

## Limits

One laptop, one session, one PyTorch release, and 32-bit products only. The CPU and GPU share
memory, so the copies do not cross a discrete link. The two GPU versions of the sixteen products
use different operations and allocate their outputs differently, so their ratio is not the cost of
waiting alone. No size between grid points was timed.
