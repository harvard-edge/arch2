# AMD accumulator range and FPGA resource use

The floating-point operator can keep its input and output ports fixed while changing the range of its internal fixed-point accumulator. Chapter 7 pairs the resource report with the product specification to ask whether a smaller design can replace the original.

## Sources and observations

The [Vivado 2025.1 resource tables](https://download.amd.com/docnav/documents/ip_attachments/floating-point.html) report out-of-context implementations of the Floating-point v7.1 core. Each row in `observations.csv` pairs AMD’s full-range and quarter-range configurations on the same device, package, speed grade, speedfile and port precision. The extraction checks all reported configuration fields. Only the configuration name and the three internal range settings may differ. The CSV contains independently organized factual fields for all published half-, single- and double-precision accumulator pairs. It preserves the configuration names as row locators.

The [v7.1 product guide](https://docs.amd.com/api/khub/documents/ym1A7qsltTGP_saZFTrikQ/content) defines the summand’s highest bit, highest partial-sum bit and lowest retained bit on printed page 17. Table 3-3 on page 18 specifies a NaN result when a finite summand exceeds the input bound. For one positive power of two in a fresh accumulation, the table and the numerical limits determine the expected result directly. The figure uses the first power of two above the reduced Kintex-7 input bound. The selected power of two also fits the full-range input, internal sum and FP64 output exactly.

Each LUT ratio divides the vendor’s full count by its reduced count on the same part and precision. These are implementation-tool resource counts. The data supply no board measurements, whole-system area results, or workload-level frequency of overflow. Bounds on accumulated magnitude and on low-bit truncation are separate conditions when qualifying a proposed replacement.

## Reproduction

From the study directory, `python3 plot.py` regenerates all three chapter images offline from `observations.csv`. The plotting environment uses the book’s Matplotlib dependencies and shared style. To rebuild the numeric extract offline, run `python3 extract.py CACHE --output /tmp/amd-accumulator.csv` against local copies of the two versioned files and compare the result with the checked-in CSV. With network access, `python3 extract.py --fetch CACHE --output /tmp/amd-accumulator.csv` downloads missing inputs. Choose a local cache outside the repository. The original vendor documents remain with their publishers.

`source_manifest.json` records the two source URLs, releases, and expected SHA-256 digests. The vendor may update its live resource URL. A changed digest stops extraction before it can mix releases. The frozen numeric observations suffice to rebuild the published chart when that happens.

To record an end-to-end offline verification, set `AMD_ACCUMULATOR_SOURCE_CACHE` to that source cache. From the repository root run the following command. It rebuilds the CSV and all three figure files in a temporary directory, compares their bytes with the retained versions, and appends a timestamped result to `runs.jsonl`.

```sh
python3 data/run_study.py 30-amd-accumulator-range \
  --expected 1 90 --reason "Verify pinned AMD sources and reproduce chapter artwork offline" \
  --inputs data/studies/30-amd-accumulator-range/source_manifest.json book/_python/plots.py book/_styles/arch2.mplstyle \
  --outputs data/studies/30-amd-accumulator-range/observations.csv \
    book/contents/chapters/07-feedback/images/fig-ch07-accumulator-range.svg \
    book/contents/chapters/07-feedback/images/fig-ch07-accumulator-range.pdf \
    book/contents/chapters/07-feedback/images/fig-ch07-accumulator-range.png \
  -- python3 reproduce.py
```
