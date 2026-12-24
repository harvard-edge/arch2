# Plan: when a GPU call beats the host for matrix products, measured again

Written on 2026-12-24 and committed before any run of this study.

## Why this study exists

Study 27 timed the same products. Three audits reproduced its numbers from its raw files, but
nobody had recorded which version of the timing script produced those files, and its written
method came after its runs. Neither can be repaired afterward. This study times the products
again with the plan fixed first and every attempt logged. Study 27's files stay as they are.

## Question

For 32-bit floating-point products of two n by n matrices in PyTorch on one Apple laptop, at
which tested size does a GPU call first take less time than the host CPU, and does sending
sixteen products in one call lower that size?

## What was known when this plan was written

Study 27's result: the GPU first led between 256 and 1,024, and the batched call led first, at
256. We expect the same pattern. The machine is the same model. No timing has been taken with
the script in this folder except with `--smoke`, which uses two sizes and three repetitions,
prints no comparison, and writes nothing.

## Method

- `collect.py`, one fresh process per run, five runs one after another.
- Sizes: 16, 24, 32, 48, 64, 96, 128, 192, 256, 384, 512, 768, 1024, 1536, 2048, 3072.
- Six arms. One product: the host with `torch.matmul`; the GPU with operands already there; the
  GPU with both operands copied in and the result copied out. Sixteen products: the host with
  one `torch.bmm`; the GPU with sixteen `torch.matmul` calls and a wait after each; the GPU with
  one `torch.bmm` and one wait.
- Each arm runs 5 times untimed and then 31 times timed, in an order drawn per size from the
  run's seed, 3400 plus the run number.
- The timed region includes issuing the call, allocating the output, and waiting for the GPU.
- A run starts only on external power, with a one-minute load average below 6 and no agent of
  this project at work. `collect.py` checks power and load and refuses otherwise. A refused start is logged and
  is not a run. The load average is recorded again at the end of each run.

## Analysis

`analyze.py` and `plot.py` were written and committed with this plan. They were tested on a copy
of study 27's raw files, where they gave study 27's break-even sizes and ratio. `analyze.py`
stops if a run departs from the design above or came from another version of `collect.py`.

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
- If the GPU leads at the smallest size in any arm, the chapter drops the statement that the
  host is faster for small products.
- If an arm never leads, the chapter says so.

## Runs

`data/run_study.py` logs every attempt. The five runs are the whole sample. A run that stops on
an error is logged, the cause is recorded below, and that run number is repeated. A run that
finishes is kept, whatever it shows. `collect.py` will not overwrite a finished run.

## Changes after this plan was committed

None.
