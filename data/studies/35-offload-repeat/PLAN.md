# Plan: when a GPU call beats the host for matrix products, repeated under stricter rules

Written on 2026-12-25 and committed before any timed run of this study.

## Why this study exists

Study 34 timed the same products under a plan written first. An audit reproduced its numbers and
found no wrong statement, but it failed the record. The session that started the runs edited files
during them, although the plan ruled out other work. The test of the script and the trial of the
analysis were not logged. The analysis did not check every condition in the plan. This study repeats
the runs with those three things corrected. We are not repeating them because of what they showed.

The chapter will show this study's runs, whatever they show, and will report study 34's break-even
sizes beside them. Studies 27 and 34 stay as they are.

## Question

For 32-bit floating-point products of two n by n matrices in PyTorch on one Apple laptop, at
which tested size does a GPU call first take less time than the host CPU, and does sending
sixteen products in one call lower that size?

## What was known when this plan was written

Study 34's result: one product first led at 768 or 1,024 with its operands on the GPU and at 1,024 or
1,536 with copies, sixteen separate calls led at 512 or 768, and one batched call led at 256 in every
run. We expect the same pattern. The machine and software are the same. Before this plan was
committed, `collect.py --smoke` ran once, with two sizes and three repetitions. It prints no
comparison and writes no timing. `runs.jsonl` logs it.

## Method

- `collect.py`, one fresh process per run, five runs one after another.
- Sizes: 16, 24, 32, 48, 64, 96, 128, 192, 256, 384, 512, 768, 1024, 1536, 2048, 3072.
- Six arms. One product: the host with `torch.matmul`; the GPU with operands already there; the
  GPU with both operands copied in and the result copied out. Sixteen products: the host with
  one `torch.bmm`; the GPU with sixteen `torch.matmul` calls and a wait after each; the GPU with
  one `torch.bmm` and one wait.
- Each arm runs 5 times untimed and then 31 times timed, in an order drawn per size from the
  run's seed, 3500 plus the run number.
- The timed region includes issuing the call, allocating the output, and waiting for the GPU.
- A run starts only on external power, with a one-minute load average below 6. `collect.py` checks
  both and refuses otherwise. A refused start is logged and is not a run. The load average and power
  source are recorded again at the end of each run.
- `run_all.sh` starts all five runs. It waits for a load below 5.6 before each one. The session that starts it runs no other command, edits no file,
  and starts no agent until the last run ends. Other programs of the laptop's owner may be open. The
  load average is the only record of them.

## Analysis

`analyze.py` and `plot.py` were written and committed with this plan. `analyze.py --trial` ran the
same arithmetic on study 34's raw files and gave study 34's break-even sizes. `runs.jsonl` logs that
trial. `analyze.py` stops if a run departs from the design or misses a condition above that its host
record can show.

## What will be reported

1. For each GPU arm and run, the smallest tested size at which its median is below the host's
   median for the same panel, and whether it stays below at every larger size.
2. The same by mean time.
3. The ratio of sixteen calls to one batched call at sizes up to 256: the median over sizes of
   the ratio of pooled medians, and the range over single runs and sizes.
4. Every size at which a median falls below the median at the previous size.
5. Median time in every run, drawn as separate lines.

No cutoff turns these into a pass or a fail.

## What the chapter will say

- If the batched call leads first at a smaller size than the separate calls in every run, the
  chapter says that batching lowered the break-even size. **If it does not in every run, the
  chapter says:** "Batching did not lower the break-even size in every run."
- The chapter says in how many of the five runs the case without copies led at a smaller size than
  the case with copies.
- If the GPU leads at the smallest size in any arm, the chapter drops the statement that the
  host is faster for small products.
- If an arm never leads, or falls behind again at a larger size, the chapter says so.

## Runs

`data/run_study.py` logs every attempt. The five runs are the whole sample. A run that stops on
an error is logged, the cause is recorded in `README.md`, and that run number is repeated. A run that
finishes is kept, whatever it shows. `collect.py` will not overwrite a finished run. There will be no
third repeat for the chapter.
