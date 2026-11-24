# OpenTitan UART queue depths

The engineering sample, the two merged queue-depth revisions, and the final production tapeout milestone identify the UART designs used in Chapter 4. These source observations establish the configured payload capacities, in bytes per UART. The reviews explain which change separated the depth settings and which followed customer discussions. The plot marks the final revision once because its capacities persisted in the production milestone.

From the repository root, run:

```sh
python3 data/studies/29-opentitan-uart-depths/extract.py
python3 data/studies/29-opentitan-uart-depths/plot.py
```

The source files were collected November 23, 2026 and fetched again on November 24, 2026 at the pinned commits. The study run ledger records the commands, timestamps, environment, input and output hashes, and console logs for the online and offline checks.

The extractor runs offline against the complete upstream files stored compressed in `raw/`. The source manifest lists the four Git commits, file locations, and SHA-256 hashes of the uncompressed bytes. The extractor checks each hash, resolves the receive and transmit FIFO depth expressions in the RTL, verifies eight-bit entries, and checks the top-level UART instances for configuration overrides. Its optional `--fetch` argument downloads the same immutable files using curl. The original source is copyright lowRISC contributors and distributed under the [Apache License 2.0](raw/LICENSE). The plot uses Matplotlib and the book’s shared figure style.

The engineering sample used a fixed local constant. If that one value changes, the two depths must remain equal. The diagonal describes this constraint. Other settings on the diagonal were not tested here. Die area, throughput, and customer traffic are unobserved.

[Engineering-sample source](https://github.com/lowRISC/opentitan/blob/21ce4e9761abdf5c919b46e5ae64a5a8e24992f7/hw/ip/uart/rtl/uart_core.sv) · [Transmit queue review](https://github.com/lowRISC/opentitan/pull/22026) · [Receive queue review](https://github.com/lowRISC/opentitan/pull/22046) · [Production release](https://github.com/lowRISC/opentitan/releases/tag/Earlgrey-PROD-M6)
