# HWMCC'24 Benchmarks and Results

https://hwmcc.github.io/2024

## Results

The summarized competition results can be found at https://hwmcc.github.io/2024.
The raw results for each solver/benchmark pair are provided for each track as
CSV file:

- `hwmcc24_results_aiger.csv`: Solving data for the bit-level track.
- `hwmcc24_results_aiger_cert.csv`: Certificate validation runs.
- `hwmcc24_results_btor2_bv.csv`: Solving data for the word-level bit-vector track.
- `hwmcc24_results_btor2_array.csv`: Solving data for the word-level
                                     bit-vectors+arrays track.

## Benchmarks

The HWMCC'24 benchmarks are split up into one archive per track:

- `benchmarks_aiger.tar.gz`: This archive contains all bit-level benchmarks used
                             in the bit-level track (319 in total).
                             They were translated from the word-level
                             bit-vector track.

- `benchmarks_btor2_bv.tar.gz`: This archive contains the word-level benchmarks
                                for the bit-vector track (319 in total).

- `benchmarks_btor2_array.tar.gz`: This archive contains the word-level benchmarks
                                   for the bit-vectors+arrays track (321 in total).

## Certificates

The sat and unsat certificates produced by the bit-level model checkers in the
AIGER track are provided in `hwmcc24_certificates.tar.gz`. The directory
structure of the archive is as follows:

`<model checker>/<benchmark set with subsets>/<benchmark name>.aig/certificate.[sat|unsat.aig]`

Note that `pavy` and `fric3` did not support non-zero resets as allowed in
AIGER 1.9 . As an exception this year to enable them to enter the competition,
the input benchmarks were first normalized with ABC using the following script:

```
#!/usr/bin/env bash
if [ "$#" -lt 2 ]; then
    echo Usage: $(basename $0) new_aiger old_aiger
fi
echo "&r $1; &put; fold; write $2" | abc
```

Both model checkers were then executed on the normalized input file. All other
model checkers were run on the original benchmarks.
