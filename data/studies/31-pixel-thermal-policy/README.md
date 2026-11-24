# Pixel 7 Pro thermal policy

The source for this inset is the public Android 14 release for Cheetah. The default thermal configuration maps each severity of the estimated surface temperature to a TPU cooling vote. The driver indexes a compiled device-tree table with that vote and passes the first value in the row to the power controller. The startup vote denotes no cooling request. Other sensors can vote for more cooling.

`policy.csv` retains every severity in source order. An empty temperature denotes the initial severity with no rising threshold. An empty final field means the registered TPU residency provider has no named bin for that policy argument. The provider reads a firmware frequency histogram and publishes time and entry counts for configured names. Lower-level telemetry can contain additional information.

Run these commands from the repository root with Python 3.10 or later, curl, and the book’s Matplotlib environment.

```sh
python3 data/studies/31-pixel-thermal-policy/extract.py
python3 data/studies/31-pixel-thermal-policy/plot.py
```

The extraction downloads each immutable URL in `sources.json`, checks its SHA-256, and compares its reconstructed CSV against the retained bytes. Add `--write` to regenerate the CSV. The offline plot reads that CSV and writes the figure to Chapter 1. The release binaries are read in memory.

The extractor decodes both SoC base trees in the release DTB image, checks for a board-specific table or TPU target in the overlay image, and identifies the Cheetah production overlay by its model string. It matches the prebuilt module’s embedded source revisions to the kernel table and driver. The power-state header and named residency states establish the frequency encoding. The phone’s residency report need not expose every request at this interface. Determining the delivered clock requires workload telemetry.
