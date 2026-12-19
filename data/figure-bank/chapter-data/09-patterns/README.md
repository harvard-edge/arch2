# Does the fastest GPU kernel configuration transfer?

**Status at cutoff.** The producer extracted the archived GPU profiler records and ran the analysis and figure generator once. Each retained raw CSV matched the publisher's SHA-256 over its uncompressed bytes. The three generated image files are unaudited working outputs. Visual inspection, an independent replay, and publication approval are pending. The quantitative findings below describe the producer's output.

## Where the example belongs

Place after the workload-transfer paragraph in **Transfer Under Distribution Shift**, `#sec-transfer-distribution-shift`, immediately after its closing sentence, “Both require target checks to determine what remains valid.” That paragraph introduces hardware-specific autotuning. This example isolates one transferable object, the complete kernel configuration, then looks up what happened when the target GPU ran it on the same input dimensions. The reader can decide whether to retain the setting, retain a shortlist, or remeasure other settings.

The existing array-transposition study changes workload on a simulated array. The chapter's MLPerf comparisons change a latency contract or system-submission version. The Linux erratum counts track configuration history. None reports what happened to the same tuning setting on two GPU generations with a matched workload.

## What the records show

KTT reported one kernel duration per retained configuration on each device. The source was the GeForce GTX 1070 (Pascal) and the target was the GeForce RTX 2080 (Turing). For each kernel, the ratio divides the target time of the source-selected setting by the shortest recorded time in the entire eligible target table. Both quantities are in microseconds on the RTX 2080. The sensitivity interval includes every valid source configuration within one percent of the fastest recorded source time. It describes configurations and has no sampling interpretation.

The matrix-transpose records give a concrete design decision. The defined source tie-break selected a setting that took 1,599 µs on the target, compared with 1,368 µs for the target's fastest recorded setting. Two configurations tied for shortest source time. Of the 22 configurations in the source's one-percent group, one or more reached the shortest target time, while the slowest took nearly half again as long. The other inherited settings took 2,388 versus 2,296 µs for convolution, 1,017 versus 1,006 µs for Coulomb summation and 964 versus 951 µs for N-body. These are published kernel durations and descriptive comparisons of archived configurations. The reviewable figures and exact denominators are in [the kernel summary](derived/kernel-summary.csv). The [near-source table](derived/near-source-configurations.csv) retains each configuration, and the [selection table](derived/winning-configurations.csv) gives the actual tuning knobs.

The five advertised kernel families comprised the sampling frame. Hozzová et al., Table 3, identifies matching workloads for convolution (4,096-square input), Coulomb (256-cubed grid, 64 atoms), transpose (8,192-square input), and N-body (16,384 bodies). Standard GEMM used 1,024-square matrices on the source and 2,048-square matrices on the target. The release contains additional GEMM sizes only on the source. GEMM contributed no matched comparison. The authors omit configurations that could not execute. Reasons and the complete nominal count of omitted configurations cannot be reconstructed. The summary distinguishes target-only and source-only keys. Every member of the near-source groups had an eligible target timing. The replay checks both launch-size fields for every shared valid tuning tuple.

These finite search spaces describe these launches, devices and inputs. A source tie at microsecond precision makes the chosen transpose point sensitive to tie-breaking. The reported times have no exposed independent replicate distribution. They cannot separate hardware effects from code generation, profiling, clocks, or the rest of the device environment, establish how decisions generalize to other GPUs, or quantify the engineering cost of tuning. No learning algorithm or AI contribution was tested.

## Draft caption and alt text for review

**Kernel tuning settings that tie on one GPU can separate on another.** Points mark the target runtime of the fastest recorded GTX 1070 configuration relative to the fastest RTX 2080 configuration for the same kernel and input. Lines span the target ratios of all settings within one percent of the source minimum. The source tie-break selects one of two transpose configurations. Original analysis of Filipovič et al.'s KTT measurements, [Mendeley Data v1, CC BY 4.0](https://doi.org/10.17632/nn53dskr7z.1)

Alt text draft. Four horizontal rows compare target runtime ratios against a dashed line at one. Convolution, Coulomb summation and N-body cluster near the line. Matrix transpose has the longest interval, extending from the target minimum to nearly one and a half times that minimum. A point within each interval marks the configuration selected on the source.

## Source and replay

- Jiří Filipovič, Jana Hozzová, Amin Nezarat, Jaroslav Oľha and Filip Petrovič published version 1 on February 9, 2021. The CC BY 4.0 grant covers sharing and adaptation with attribution. The raw files here are losslessly gzip-compressed. The summaries and plot are new analyses. The [release metadata](raw/release.json) and [publisher file records](raw/files.json) retain rights, direct upstream URLs, file hashes, sizes and retrieval dates. [Original release](https://data.mendeley.com/datasets/nn53dskr7z/1) · [License](https://creativecommons.org/licenses/by/4.0/)
- The data paper identifies the kernel and timing columns, tuning-parameter convention, device generations, Table 3 input sizes and omission of non-executable configurations. KTT 1.3 generated the observations. Its simulator and fitted prediction models were excluded. [Data paper](https://doi.org/10.1016/j.dib.2021.107631) · [KTT source release](https://github.com/HiPerCoRe/KTT/tree/v1.3-profile-searcher)
- Source discovery also surfaced a later cross-vendor tuning repository. No results were drawn from it. The original release provided the planned within-family comparison. [Alternative dataset](https://github.com/MiloLurati/AutoTuning_AMD_vs_Nvidia_GPUs)

Run from the Arch2 worktree root with the system's Python and Matplotlib:

```sh
python3 data/figure-bank/chapter-data/09-patterns/analyze.py
```

[Frozen selection rules](spec.md) record the timing of the design decision and prior exposure. [Run manifest](manifest.json) records hashes, environment, git state and invocation. [Retrieval notes](retrieval.json) describe the transport and its failed attempts. The generator rechecks upstream content hashes, writes the three derived tables, and reads the summary table to produce the SVG, PDF and 300-dpi PNG. The archived raw receipts permit offline replay. The hidden landing-page, catalog, client bundle and archive-range files are temporary acquisition caches and should be excluded when promoting this package. The retained inputs are in `raw/`.
