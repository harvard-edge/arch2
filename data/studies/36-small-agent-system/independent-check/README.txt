A second check of the harness, made in a separate session from the one that wrote and repaired it.
mine.py   22 further designs and a separate program for reading netlists; also compared with Icarus Verilog
edge.py   an edit to the test that is undone during an attempt, and an interrupted harness
cmp.py    compares a fresh run with ../receipts
man.py    compares every file with ../receipts/manifest.txt
fz.json   results for 300 randomly altered netlists
Found: no wrong netlist recorded as right. A Verilog file can simulate differently from its netlist
and still be recorded as right; an undone edit to the test is missed; an interrupted harness leaves
its tool running. The scripts hold paths of the temporary folder they ran in.
