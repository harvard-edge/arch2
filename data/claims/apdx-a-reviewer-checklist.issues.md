# Appendix A issues

- CLM-A-002: "much more informative" and the 1 to 5 percent band carry no support.
- CLM-A-021: inference tokens as "often a fraction" has no cost record, and the next sentence warns against assuming which factor dominates.
- CLM-A-003: the sentence cites nothing for planar 130 nm. The opened documentation page states neither.
- CLM-A-020: Sculley supports the ML-code clause, not the hardware clause that follows it.
- CLM-A-017: neither source concerns simulators, so the transfer is analogy.
- CLM-A-024: no opened page confirmed a public ChiPBench repository.

## Ledger decisions, 2026-11-06 (claim-ledger agent, front and back matter)

- CLM-A-002, CLM-A-021: no bib entry in the appendix supports the comparative or the cost-share statement (SculleyEtAl2015Hidden is cited for the ML-code clause only). Left for the author: cite a source, reword as advice, or cut.

## Resolutions, 2026-11-07 (front and back matter claims pass)

- CLM-A-002, outcome 4 (narrowed): "within the top 1% to 5% of candidates is much more informative" became "within the top candidates, for example the top 1% to 5%, measures fidelity where the optimizer selects and should be reported beside the aggregate figures". The uncited comparative is gone; what remains is a definition (a subset rank correlation measures agreement within that subset) and a reviewer instruction, with the band as an example cutoff. Moved to not_claims.
- CLM-A-021, outcome 4 (narrowed and cited): "often a fraction of a hardware workflow whose real cost lies in" became "account for only part of a hardware workflow's cost, which also includes", which states composition, not shares, and no longer clashes with "Rather than assuming which factor dominates". Cited Synopsys2026Cloud for metered license cost (unopened in this pass; bib note records pay-per-use billing by the minute).

## Author sign-off, 2026-11-07

The author reviewed the agent-made text corrections in commit ca61a1cc (published in v0.2.29) and accepted all of them. Licensing and open-access status are out of scope for the manuscript text; they are the author's and legal's decision with the publisher, and the disclosure takes no position.

## Retired in the 2026-12-23 trim of repeated material

The IDs are not reused.

- **CLM-A-018, retired.** The BOOM-Explorer and Ansor examples of differing objectives were deleted from Check 4.4.

## Repairs after audit, 2026-12-26

- **CLM-A-004, reworded.** The text compared run-to-run spread with the claimed margin. It now judges the uncertainty in the estimated difference.
- **CLM-A-009, 011, 012, 014, 015, 016, 022.** Quotes refreshed to match the text. CLM-A-012 is now labeled assumed, because it is the author's reasoning.
- **CLM-A-025 and CLM-A-026, added.** They cover the array study and the constructed pool of 10,000 designs. Neither has had an independent audit.

## Repairs after the second audit, 2026-12-26

- **Check 5.1, simulator runs, narrowed.** The worked finding said the archive keeps the software versions. The historical record has the Python and simulator versions but not those of NumPy or pandas. The replay instructions, written later, pin NumPy. The finding now supports readiness to replay only.
- **CLM-A-025.** The check now cites the audit that counted DRAM requests, because the request traces were not retained.

## Citation pass, 2026-12-27

The IDs are not reused. No entry changed here has had an independent audit of its new wording.

- **CLM-A-008, retired.** The cited paper did not support the whole statement. The sentence is now an instruction to the reviewer.
- **CLM-A-014, retired.** The general statement on distribution shift gave way to CLM-A-030.
- **CLM-A-005, 007, 009, 010, 015, 016, 017, 021, 023, 024.** Reworded to what each source supports.
- **CLM-A-027, added.** The prompt-hash mismatch had no entry.
- **CLM-A-028 to CLM-A-032, added.** They cover the new citations and the moved ones.
