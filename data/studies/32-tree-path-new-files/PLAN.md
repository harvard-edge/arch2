# Plan: tree paths to a signal's own uses and to other signals' uses

Written on 2026-12-24 and committed before any distance is measured on these files.

## Why this study exists

Study 09 compared the same two paths on 344 files. Its audit failed for two reasons. The cutoffs in its reading were set after the result was known, and its early attempts were not logged. Neither can be repaired afterward. This study asks the question again on files study 09 did not use, with the plan fixed first and with no cutoffs.

## Question

In a syntax tree, how does the path from a declaration to its own uses compare in length with the path to uses of other signals in the same module?

## What was known when this plan was written

- Study 09's result: a median ratio of 0.999 (95% interval 0.998 to 1.000). We therefore expect a ratio near one.
- For the new files: their names, sizes, hashes, and parse-error counts, from `select_files.py`. No distance, binding count, or ratio has been computed on them.
- `measure.py --validate` reproduced study 09's per-file results on study 09's files. The summary code was also tried on those files. Both runs used old files only.

## Files

Seven public repositories at the commits in `corpora.py`, each the head of its default branch on 2026-12-24. Study 09 used none of them. They were chosen from their file lists because they are widely used Verilog and SystemVerilog libraries and processor cores by several authors. They are a convenience sample, not a random sample of hardware, and they contain no benchmark reference solutions.

`manifest.csv` lists every `.v` or `.sv` file in the named folders, 331 in all. One is a byte-identical duplicate and is not measured. The other 330 all enter the run.

## Method

The definitions, parser version, measurement code, and the draw of up to 20 uses of other signals per pair are study 09's, imported unchanged. The seed is 20261224.

A file has a ratio when at least one pair has a declaration and use in one module and that module has a use of a different signal. Its ratio is the mean path to other signals' uses divided by the mean path to the signal's own uses. Files without a ratio stay in `by_file.csv` with a reason.

## What will be reported

1. **Main result.** The median ratio over files, with a 95% interval from 10,000 resamples of files.
2. The median share of other signals' uses that are no farther away than the signal's own use, and the shares farther and tied.
3. The median ratio for each repository, without the largest file, and for files with at least 10 pairs.
4. The ratio for pairs that meet below the module declaration, with the note that this group is chosen by the signal's own path.
5. The slopes of token distance and tree path against file length.
6. Counts of files and pairs, the share of names the parser bound, and semantic errors.

No cutoff turns these into a pass or a fail. Files from one repository are not independent, so the interval describes this collection and not hardware in general.

## What the chapter will say

The wording depends only on where the 95% interval for the main result falls relative to one, which means equal length.

- **The interval includes one.** The chapter gives the ratio and says that in these files the two paths were about equally long.
- **The interval lies above one.** The chapter gives the ratio, says that uses of other signals were farther by that much, and withdraws the statement that the paths are about equally long.
- **The interval lies below one.** The chapter gives the ratio, says that uses of other signals were closer by that much, and withdraws the same statement.

If an interval excludes one by less than one percent, the chapter still reports the direction and the size and lets the reader see how small it is.

**If the result differs from study 09, this sentence goes in the chapter:** "An earlier comparison on other files gave a ratio of 0.999. These files gave a different answer, so path length may depend on how the source is written."

## Runs

`run_study.py` logs every attempt. There is one planned run. If it stops on an error before it writes `summary.json`, the error is fixed, the fix is recorded below, and the run is repeated. If it finishes, its output stands. `measure.py` refuses to run again once `summary.json` exists.

A fresh auditor then recomputes the main result from the retained files without this code.

## Changes after this plan was committed

None.
