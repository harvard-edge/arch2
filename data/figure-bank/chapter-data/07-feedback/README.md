# When another formal engine settles an open property

**Editorial decision.** Retain this figure as a candidate for independent review. After ric3 left 71 properties open in the 2024 Hardware Model Checking Competition (HWMCC) bit-level track, the archived runs of supercar supplied checked answers for eight of them. Four were counterexamples and four were proofs of safety. Each implies a different next step for the hardware team. Other checkers supplied no additional answers on that same set. The matrix covers every ordered pair, including those zeros. These are counts derived from measured tool returns. [Pairwise counts](tables/pairs.csv) · [Archived results](https://doi.org/10.5281/zenodo.14775242)

## Chapter placement

In **Bounded Search and Vacuity** (`#sec-bounded-search-vacuity`), place the figure after the paragraph ending with the following sentence.

> For the design loop, the essential distinction is whether the engine completed an unbounded proof, found a realizable violation, or left the obligation open.

The paragraph discusses changing the abstraction, resource limit, or decomposition after an inconclusive return. An architect also has the option to hold the encoded obligation fixed and run a different engine. The data let a reader look up how often that would have added a checked answer for this benchmark set. Precede the chart with “Before changing the model, a verification team can try another engine on the same unresolved property.” Follow it with the four proofs and four counterexamples in the opening paragraph above. Those outcomes direct the team toward discharging the scoped obligation or inspecting a violating trace, respectively. [Chapter section](../../../../book/contents/chapters/07-feedback/07-feedback.qmd#sec-bounded-search-vacuity)

The nearby status table already maps proof, counterexample, bound, and timeout to actions. The unscaled status diagram repeats several of those branches. If page space is tight, replace that diagram and redirect its prose reference to the table. The later CV32E40P issue-attribution chart lacks paired observations for each checker. The RISC-V mutation panel runs successive suites on survivors in one order. Neither supplies both directions of overlap on the same formal obligation. A search of the base revision’s datasets, study directories, figure bank, chapter images, and audit names found no HWMCC solver-overlap plot.

**Draft caption.** **A second checker can settle properties the first leaves open.** In the HWMCC 2024 bit-level track, each cell counts additional properties for which the column checker supplied a validated safety proof or counterexample. Parentheses give the row checker’s unresolved count. Across all nine configurations, 58 of 319 properties remained open. Data from Preiner, Froleyks, and Biere, CC BY 4.0. [Dataset and license](https://doi.org/10.5281/zenodo.14775242)

**Alt text.** Heat map with the first checker on rows and the second checker on columns. In the ric3 row, four checkers add zero certified results and supercar adds eight. In the reverse direction, ric3 settles 79 properties that supercar left open. Dashes mark same-checker comparisons.

[SVG](figures/fig-ch07-second-checker.svg) · [PDF](figures/fig-ch07-second-checker.pdf) · [300 dpi PNG](figures/fig-ch07-second-checker.png)

## What the counts mean

The observed cohort comprises all 319 single-safety-property AIGER benchmarks and all nine submitted configurations listed by the organizers for this track. The unit is one benchmark file with one encoded property, even if files share a source design. Preserve the full benchmark path as the instance key. Each configuration ran with a one-hour wall-clock limit and 120 GB memory limit on a dedicated AMD Ryzen 9 7950X node. The organizers separately checked counterexample traces with aigsim and safety certificates with Certifaiger under a separate validation budget. Per the release README, pavy and fric3 used an ABC-normalized reset encoding. They faced the same named obligations with different input bytes. [Competition rules and corrections](https://hwmcc.github.io/2024/) · [Organizer release notes](raw/README.md) · [Validation setup, slide 3](https://hwmcc.github.io/2024/hwmcc24slides.pdf#page=4)

The extractor joins the solver and certificate records by full benchmark ID and submitted checker name. Certificate status `sat` counts as a validated counterexample to safety and `unsat` as validated safety. The extractor requires each accepted status to match the solver’s own status. An explicit `unknown` or `none` from the certificate table leaves the instance open for that configuration. There were 44 solver SAT/UNSAT returns whose corresponding certificate row was `none`. This field alone does not distinguish absent certificates, invalid certificates, or resource limits. Both input tables have 2,871 unique checker–instance rows, with zero absent cells and zero conflicting accepted verdicts across configurations. [Status reconciliation](tables/summary.json) · [Per-configuration counts](tables/checkers.csv)

For each ordered pair, take the first checker’s unresolved instances with both records available for both checkers. Count the members for which the second checker obtained a definitive certificate status. Parentheses on each row give its denominator. Self-pairs have no second configuration and are displayed as dashes. For ric3 and supercar, the same 63 instances remain open in either order. The changing marginal count reflects the different sets each checker had already resolved. Summing cells counts some instances multiple times. [All directional comparisons and denominators](tables/pairs.csv) · [Per-instance outcomes](tables/instances.csv)

The matrix reconstructs overlap from separate competition runs. It measures neither sequential rerun cost nor a scheduling policy. Each engine faced an encoded property and the same intended benchmark semantics. Shared specification omissions could persist even if every engine agreed. Separate benchmark files need not be independent samples of designs. The descriptive census gives no defect prevalence, causal benefit of switching a deployed workflow, AI effect, or coverage guarantee for other RTL.

## Sources and rights

- Mathias Preiner, Nils Froleyks, and Armin Biere, *HWMCC’24 Benchmarks and Results*, Zenodo v4, January 30, 2025. The record licenses the deposited data under Creative Commons Attribution 4.0 International. Unmodified copies of the solving CSV, certificate CSV, and release README are in `raw/`. The pairwise tables and graphic are new aggregations of the attributed data. [Version DOI](https://doi.org/10.5281/zenodo.14775242) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- The upstream inputs are [hwmcc24_results_aiger.csv](https://zenodo.org/records/14775242/files/hwmcc24_results_aiger.csv?download=1) and [hwmcc24_results_aiger_cert.csv](https://zenodo.org/records/14775242/files/hwmcc24_results_aiger_cert.csv?download=1). The CSV bytes came through the competition’s mirror at revision `f32ccbbf2f803e6ea6eead22a54d0903c869472d` and match the v4 archive’s published MD5s. SHA-256 values, access times, original URLs, mirror URLs, and failed retrieval attempts are in [acquisition.json](acquisition.json). [Mirror revision](https://github.com/hwmcc/hwmcc.github.io/tree/f32ccbbf2f803e6ea6eead22a54d0903c869472d/2024)
- Direct search used “2024 hardware model checking competition HWMCC 2024 official results raw downloads bit level single safety track zenodo log files CSV results.” The first source in the frozen search order supplied the full run tables. Older releases and conference slides predate organizer corrections to fric3 and supercar. The current organizer results and v4 archive capture those reruns. Word-level tracks, later competitions, the Petri-net Model Checking Contest, and single-number leaderboards fall outside the prespecified cohort. The optional certificate archive is available for replaying individual proofs. The present analysis reads the organizers’ validation verdicts. [Competition results](https://hwmcc.github.io/2024/) · [Archive with certificates and logs](https://zenodo.org/records/14775242)

## Rebuild and review

The source order, sample, metric, null outcome, discrepancy handling, and stop rule were written locally at **2026-12-10 12:18:04 UTC**, before the first HWMCC search or access to its numerical results. This was a local freeze without a public registration or commit. The chapter’s existing examples were read before the freeze. After the search exposed the published aggregate counts and the separation of solver answers from certification, the analysis applied the frozen “organizer-accepted” rule using the certificate table. The ric3/supercar pair was chosen afterward to illustrate the complete matrix and the two types of actionable result. [Frozen specification](spec.json)

From the repository root, rebuild and compare the seven deterministic outputs with the producer manifest.

```sh
cd data/figure-bank/chapter-data/07-feedback
python3 build.py
python3 - <<'PY'
from hashlib import sha256
import json
from pathlib import Path
m = json.loads(Path("manifest.json").read_text())
for entry in [m["generator"], *m["style"], *m["inputs"], *m["outputs"]]:
    assert sha256(Path(entry["path"]).read_bytes()).hexdigest() == entry["sha256"], entry["path"]
print("Package hashes match the recorded run.")
PY
```

The analysis uses no random draws. The manifest names the producer’s runtime, renderer, selected font files, base commit, dirty state, source and output hashes. Rendering on another platform can change typographic output hashes. Rebuilding the derived CSVs does not execute the upstream solvers. The producer inspected the PNG. Independent review is pending. [Build manifest](manifest.json)
