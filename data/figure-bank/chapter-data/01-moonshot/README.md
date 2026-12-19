# Controller latency at movement onset and midpoint

**Candidate for independent review.** A wearable XR brief that specifies a single motion-to-photon target still leaves the test motion unspecified. In Warburton and colleagues' external-camera measurements, each tested headset setting took longer to display the start of a controller movement than to reflect passage through the middle of its travel. On the Valve Index at 80 Hz, the corresponding means were 41.5 ms and 12.8 ms. Choosing the midpoint alone would describe a different part of the interaction. These are descriptive means of the authors' released event records. [Recomputed means and denominators](derived/means.csv) · [Original study](https://doi.org/10.3758/s13428-022-01983-5)

## Placement and draft figure text

Place in Chapter 1, “The Lighthouse Mobile XR Challenge” (`#sec-intent-vs-spec`), under “A Compact Request and Coupled Choices.” Immediately after the following sentence:

> Perception, pose estimation, and rendering can run at different rates, each against its own deadline, and the delay from a head movement to the updated image, the motion-to-photon latency, carries a separate target [@HuzaifaEtAl2021ILLIXR].

Suggested bridge: “A controller gives a second example of an input-to-display deadline. Even with the same hardware and display rate, the measurement depends on when in a movement the delay is sampled.” The preceding Lighthouse diagram lists workload and timing choices. The nearby Pixel figure records requests made by a thermal policy. Neither supplies externally observed motion and display events. This example gives architects a reason to specify both the event that starts the clock and the displayed response that stops it. The study did not measure head rotation.

**Draft caption.** **Controller latency depends on when the motion is sampled.** For each headset and refresh rate, a camera recorded controller movement and a display color code linked to the rendered pose. Mean delay at movement onset exceeded mean delay at the midpoint in every setting. Points use all available frame pairs. Original analysis of data from [Warburton et al. (2023)](https://doi.org/10.3758/s13428-022-01983-5).

**Draft alt text.** Horizontal dot plot of controller motion-to-photon latency by headset and refresh rate. Each onset diamond lies to the right of its midpoint circle. Across the Valve Index settings, midpoint circles cluster near twelve milliseconds while the onset diamonds span a much wider interval.

**Analytical landing.** The Valve Index readings illustrate the choice of acceptance test. At 144 Hz the mean onset delay was 28.2 ms, while the midpoint delay was 12.0 ms. A specification intended to cover a sudden response needs a sudden movement in the workload and an external observation of that response. The product team must set the acceptable delay. [Source-derived results](derived/means.csv)

## Sample and evidence

The authors moved a controller along a linear guide. A 240-frame/s camera recorded the controller and headset display. The headset displayed a sequence of colors linked to successive virtual controller positions logged by Unity/SteamVR. This links a physical movement to the display update associated with its virtual position. Onset compares the detected beginnings of physical and virtual motion. Midpoint compares crossings halfway between the calibrated extremes. The input records are the authors' camera/virtual frame pairs following their alignment and event-detection processing. The original camera movies for every run were not reprocessed here. [Published apparatus and methods](https://pmc.ncbi.nlm.nih.gov/articles/PMC10616216/) · [Author's data and analysis project](https://osf.io/emh5z/)

The census includes all seven setup files in the project's `latency_script/output_data`. Each setup has ten video runs and the extractor considers the first forty movement slots per run. For each phase, the denominator starts at 2,800 slots across all setups. Onset has 14 absent event rows and one matched row with a missing difference. Midpoint has 15 absent rows and no missing differences. Each plotted phase therefore contributes 2,785 observations across setups, with each mark computed separately from the finite observations for that setting. Phase counts are independent. The segment connects setting means and does not assert that every individual movement yielded both observations. The upstream frame-matching window and skipped-frame checks bound which events can appear. Missing events can bias a mean. [Per-setting counts and missingness](derived/means.csv) · [Versioned extraction sources](raw/sources.json)

Both phases use the same calculation. Subtract the physical camera-frame index from the matched virtual frame index, compare this to the authors' recorded difference, then convert camera frames to milliseconds and average with one vote per finite record. Zero and negative differences remain. The authors' publication summary also excluded values at least three sample standard deviations from each setup/phase mean. The plotted means follow this analysis's prespecified no-additional-trimming rule. The last two columns of the table reproduce the publication mask for comparison. The distribution table records all signed frame offsets and multiplicities, so a reader can recompute the displayed means without copying the original event records. [Count distribution](derived/frame-offset-counts.csv) · [Frozen specification](spec.json) · [Pre-extraction clarification](method-note.json)

These repeated observations describe the tested configurations. A mean can fall below one camera-frame interval when events straddle measurement frames. The data do not establish worst-case latency, a perceptual threshold, motion-prediction causality, the contribution of any pipeline stage, or performance on Lighthouse hardware. The study used controller translation and the authors' desktop VR hardware/software combinations. Its refresh-rate settings are not candidate mobile chips or a controlled comparison of design methods.

## Sources, rights and reproduction

The data were downloaded from version 1 of each OSF file on December 10, 2026. The source index gives per-file UTC acquisition time, byte length, SHA-256, versioned download and metadata URLs, and upstream modification date. The OSF project is public and its API returned `node_license: null`. Source files are fetched on demand and hash-checked. This package redistributes only the new plot, aggregate counts and summaries. The Unity application's MIT license covers its codebase. The paper describes the apparatus and does not supply a separate redistribution license for those OSF files. [Source index](raw/sources.json) · [Project metadata](https://api.osf.io/v2/nodes/emh5z/) · [Unity apparatus](https://github.com/immersivecognition/motion-to-photon-measurement)

From this directory:

```sh
uv run --no-project --python 3.12 reproduce.py
```

The command downloads the archived inputs into temporary storage, checks hashes, writes both derived CSV files, plots the means, and records the environment and file hashes. An optional `--cache DIRECTORY` accepts an existing private download cache and checks it before use. The plot uses the book's style and the Arial font. Matching the original platform, package versions and font is necessary for byte-for-byte image comparison. The producer ran the command with the hash-checked cache and inspected the PNG for clipping, overlap and legibility. Independent rerun and audit remain pending. [Run manifest](manifest.json) · [Source search and retrieval attempts](attempts.json) · [SVG](figure/controller-latency.svg) · [PDF](figure/controller-latency.pdf) · [PNG](figure/controller-latency.png)
