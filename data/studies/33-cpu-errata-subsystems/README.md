# Published CPU errata by part of the processor

Reference: *Architecture 2.0*, `fig-errata-subsystem-shares`.

`PLAN.md` was committed before any erratum was scored or labeled. It replaces study 01
(`../01-silicon-errata-archaeology/`), which stays as the record of a study that failed
its audit.

    python3 ../../scrapers/mine_cpu_errata.py --study .   # download and extract (needs pdftotext)
    python3 check_text.py                                 # compare the text with a second PDF reader, then with its page
    python3 analyze.py score                              # apply the rules, shuffle the class order, draw the sample
    python3 label.py labeler_a                            # gpt-6.2-sol through the Codex command line
    python3 label.py labeler_b                            # Claude Sonnet 5.6 through the Claude command line
    python3 analyze.py summary                            # summary.json
    python3 plot.py                                       # the figure

Scoring needs the extracted text in `.cache/`, which holds vendor text and is not
committed. Everything after scoring can be rerun from the committed files, except that a
model asked again may give a different label. Each vendor address serves the current
revision only, so a later download may not match the hashes in `sources.csv`.

`runs.jsonl` logs every scoring, labeling, summary, and plotting attempt from the first
extraction on. It does not hold the first text check, which ran outside the log, or the Gemini
request that failed for lack of quota before labeling began. The first summary ran faster than
the expected range, and the log explains why.

Seven early runs hash no inputs, the first scoring run hashes only the plan, and several later runs
leave some inputs out. The first three extractions do not record the hash of their script. The two
labeling runs are among the seven, and repeating them would give new labels. The last extraction, text check, scoring, summary,
and plotting runs hash every data file they read. The first version of the chart and its plotting
script were not kept. All logged runs were made with uncommitted changes in the repository.

`text_decisions.csv` lists every statement on which the two PDF readers disagree, with its page
and the decision. `sha256-manifest.txt` gives the hash of every prompt, reply, and receipt in
`labels/` and of the extracted text, which is not committed.

`check_text.py` compares letters and digits only and accepts a statement that the second reader
holds inside a longer one. It finds missing or misplaced text and cannot show that every
statement is exact.

The rules and class descriptions came from study 01. No transcript of the session that wrote them
was kept. The prompts ask for one class from a list whose last entry is "None of these", which
covers both a part the list omits and a text that does not say.

Independent audits failed the first versions of the figure. `PLAN.md` lists what changed. No
share that the rules gave to any of the twelve classes changed, and no class order or sampled
erratum changed.
