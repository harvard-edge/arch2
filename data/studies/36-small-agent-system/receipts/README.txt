Every proposal in these folders is fixed text in a script. No model was called.

first-parser/               the first harness, whose parser read the wrong cell count.
                            Its script and console output were not kept.
break-it/, break-it.txt     the second harness (audited-version/harness.py), first proposals
without-system-task-rule/   the second harness with the $ rule removed
manifest-first.txt          tool versions and hashes for the three sets above
audited-version/            the second harness beaten by three designs, and left without a
                            record by a missing tool. original_break_it.py made break-it/.
repaired/                   the present harness, from ../break_it.py
repaired-attacks/           the present harness, from ../attack_it.py
repaired-without-rule/      the present harness with the $ rule removed
crosscheck.txt              each tested netlist simulated again with Icarus Verilog
manifest.txt                tool versions and hashes of all files

To repeat: python3 break_it.py; python3 attack_it.py. Attempt names and times will differ.
