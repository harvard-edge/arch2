# Plan: which parts of a processor do published errata concern?

Written on 2026-12-24 and committed before any erratum in this study is scored or labeled.

## Why this study exists

Study 01 asked the same question. Its audit failed for three reasons. The scraper cut one problem statement short, the vendor had revised five Intel documents and no copy of the earlier editions was kept, and no record of the labeling survived. Study 01 also combined classes by a written rule that it did not always follow. This study replaces it.

## What was known when this plan was written

- Study 01's results on nearly the same documents. Its rule order put debug and performance monitoring first among the twelve classes, and the largest class changed when the order changed. Memory controllers, coherence, and caches together held 12.6% by rule. Four of 231 sampled errata concerned arithmetic. Vendors planned no fix for 87%. We expect similar results.
- For this study: the documents, and the ids, titles, fix status, and problem statements extracted from them. No rule has been applied and no label exists.

## Documents

The 15 Intel specification updates and 4 AMD revision guides in `families.csv`, the same families as study 01, downloaded on 2026-12-24. `sources.csv` gives each edition and its SHA-256. The PDFs are vendor copyright and are not in the repository. We keep a copy of all 19.

## Extraction

`data/scrapers/mine_cpu_errata.py`, with three corrections made for this study. A field heading must stand alone or end in a colon, which repairs the entry study 01 cut short (ICX48). Running heads, footers, and titles reprinted at a page break are removed. An entry ends when a later section of the document begins. The run stops if an extracted id list differs from the document's own summary table.

`check_text.py` compares every problem statement with a second PDF reader. They agree letter for letter on 1,752 of 1,780. We read the other 28 against their pages. In 27 the extracted text was right, and the second reader had taken a table row or a reprinted title out of order. One statement (SKX90) lacks a single digit.

## Scoring by rule

The keyword rules are study 01's, unchanged (`classification_rules.yml`). They were written with study 01's documents in view, so this is not a test of the rules on new text. Titles are tried first, then the problem statement. The first class in the recorded order that matches is assigned. An erratum that matches nothing is reported as unmatched.

`analyze.py score` also assigns every erratum again under 2,000 random class orders.

## Labels

`analyze.py` draws 25 errata from each rule class, or all of them when a class has fewer, with seed 20261225. Two models label every sampled erratum from its title, problem statement, and implication. They see the class descriptions. They do not see the rule's answer, each other's answers, or the keyword patterns.

- Labeler A is OpenAI's gpt-6.2-sol.
- Labeler B is Anthropic's Claude Sonnet 5.6 in a session with no tools and no project files. An earlier Claude session wrote the rules and class descriptions, so labeler B is not independent of them.

We planned to use a Gemini model as labeler B. Its quota was exhausted, so we changed the plan before labeling began.

`label.py` saves every prompt, reply, command, and time, including failed requests. No person labels the sample. The labels are two models' readings and not ground truth.

## What will be reported

1. Each class's share by rule in the recorded order, and its range over the 2,000 orders.
2. Each class's share as estimated from each labeler's labels, with a 95% interval from 10,000 stratified resamples. The two labelers are reported separately and never averaged.
3. How often the labelers agree with each other, and how often each keeps the rule's class.
4. The class that is largest by rule, by each labeler, and in how many of the orders.
5. The combined share of memory controllers, coherence, and caches, by the same three routes. Study 01 suggested this sum, so it is not a new finding.
6. How many sampled errata concern arithmetic, according to both labelers and according to either.
7. The share of errata with no planned fix.

No cutoff decides whether a class is shown, and no classes are combined. The chart shows all twelve and the unmatched errata.

## What the chapter will say

- **If the largest class differs across orders or between routes,** the chapter says that the ranking depends on the method and gives the spread.
- **If one class is largest by rule, by both labelers, and in every order,** the chapter names it and withdraws the statement that the ranking depends on the method.
- **The memory and arithmetic results** are reported as measured, whichever way they fall.

**If the results differ from study 01, this sentence goes in the chapter:** "An earlier version of this study reported different shares, and these replace them."

The documents do not say how much logic each part of a processor contains, so no share says where defects are likelier. Most errata come from Intel, and nearly identical entries recur across related processors.

## Runs

`run_study.py` logs every attempt. The scoring and labeling each run once. A run that stops on an error is repeated after the error is fixed, and the fix is recorded below. A reply that cannot be read is kept, and the same request is sent again, at most three times.

A fresh auditor then recomputes the main results from the saved files without this code.

## Changes after this plan was committed

All of these were made on 2026-12-24, after the results were known. An independent audit failed the first version of the figure and found items 1, 3, and 4 and the missing digit in item 2. No label was requested again.

1. **Intervals.** The plan called for stratified resamples and did not say how they would treat a sample drawn without replacement. The first version resampled as if each class were very large. The resampled deviations in each class are now multiplied by sqrt((k / (k - 1)) (1 - k / K)), where k errata were drawn from a class of K. This is the rescaling bootstrap of Rao and Wu (1988) for sampling without replacement.
2. **Extraction.** The scraper now keeps a number that stands alone inside a statement (SKX90) and drops a reprinted title that is split by a hyphen in another font (ARL070). The section above says that the extracted text was right in 27 of the 28 statements we read. That was wrong. ARL070 carried a fragment of its own title. Neither erratum is in the sample. `text_decisions.csv` now records each decision.
3. **Unassigned errata.** When a model answers "None of these" for an erratum that matched no rule, the two now count as the same answer. The first version counted them as different.
4. **Last row of the chart.** Its tick, count, and sample size now come from the errata that matched no rule. The first version stored zeros and the plot replaced one of them.
5. **Text check.** The counts under "Extraction" describe the first version of the extracted text. After the two corrections in item 2, the two readers agree on 1,753 of 1,780 statements, and `text_decisions.csv` records a decision for the other 27. "Letter for letter" there means that the letters and digits match once spacing and punctuation are removed.
6. **Logging.** `run_study.py` did not log every attempt, as "Runs" says it would. The first text check and one Gemini request that failed for lack of quota ran outside the log. Neither returned a label.
