# Appendix B issues

- CLM-B-019: chapter 7 says the write metric was chosen after the run. The appendix omits that.
- CLM-B-017: "Execution harnesses enforce" reads as present fact. No harness in the book is shown doing so, and the bound is the author's own derivation with no citation.
- CLM-B-013: the formula is attributed to Amdahl 1967, which was not opened.

## Ledger decisions, 2026-11-06 (claim-ledger agent, front and back matter)

- CLM-B-017: relabeled modeled to constructed with its stated assumptions, and cited Kleinrock1975QueueingSystems (unopened) for the utilization-below-one stability condition behind the bound. The relabel covers the derived bound only. "Execution harnesses enforce" as a present-fact statement about real harnesses remains unsupported; the author should reword to "should enforce" or point to a harness that does.

## Retired in the 2026-12-23 trim of repeated material

The IDs are not reused.

- **CLM-B-019, retired.** The array study's numbers were a repeat of Chapter 7, which the entry now points to through its figure.
- **CLM-B-021, retired.** The FATE and DESTINI analogy was deleted. Chapter 6 keeps the fault-injection source.

## Repairs after audit, 2026-12-26

The IDs are not reused.

- **CLM-B-012, retired.** The hypothetical generator that cut drafting from weeks to seconds is no longer in the text.
- **CLM-B-017, retired.** The feed-forward stability bound is no longer in the text.
- **CLM-B-007.** The text names the two suites and says four open repositories. The audit hash was that of an older record for the same data; it now matches the current one.
- **CLM-B-016.** The note said the mean turnaround stood in for age. The text averages over the turnaround distribution, and the note now says so.
- **CLM-B-022.** The text now says the write counts were noticed after the study, which answers the open point under CLM-B-019.
- **CLM-B-023 to CLM-B-026.** Quotes refreshed or extended to cover every computed value.
- **CLM-B-027 to CLM-B-029, added.** They cover the constructed Amdahl figures. None has had an independent audit.

## Repairs after the second audit, 2026-12-26

- **Queueing section, two sentences removed.** They said how runtime variability and bursty arrivals move the peak rate of fresh returns. The direction can reverse. With the section's rates and Pareto runtimes of shape 2.4 and minimum 7/120 day, the mean queueing time at 8 jobs a day rises from 0.400 to 0.408 days, yet the peak moves toward capacity, from 8.772 to 8.834 submissions a day. No claim entry covered the sentences.
- **CLM-B-029.** The description and the section contract misstated the condition. Both now match the text.
- **CLM-B-022.** The check now cites the audit that counted DRAM requests, because the request traces were not retained.
- **CLM-B-002.** The scratch simulation is replaced by the calculation below.

### Calculation for CLM-B-002

It integrates the joint distribution of true value and estimate directly, then evaluates the formula in the text. It needs Python with NumPy.

```python
import math
import numpy as np

sv, se = 1.0, 0.7  # spread of true values, spread of errors
s = math.hypot(sv, se)  # spread of estimates
y = np.linspace(-9 * s, 9 * s, 3601)  # estimate
v = np.linspace(-9 * sv, 9 * sv, 1801)  # true value
h, k = y[1] - y[0], v[1] - v[0]


def pdf(x, sd):
    return np.exp(-((x / sd) ** 2) / 2) / (sd * math.sqrt(2 * math.pi))


cdf = np.array([0.5 * (1 + math.erf(t / (s * math.sqrt(2)))) for t in y])
joint = pdf(v, sv) * pdf(y[:, None] - v, se)
for n in (10, 1000):
    selected = n * cdf ** (n - 1)
    mean_estimate = (y * joint.sum(1) * selected).sum() * h * k
    mean_true = ((joint * v).sum(1) * selected).sum() * h * k
    formula = se**2 / (sv**2 + se**2) * mean_estimate
    leading = s * math.sqrt(2 * math.log(n))
    print(
        f"N={n}: integrated {mean_estimate - mean_true:.3f}, formula {formula:.3f}, "
        f"maximum {mean_estimate:.2f}, sqrt(2 ln N) form {leading:.2f}"
    )
```

## Citation pass, 2026-12-27

The IDs are not reused. No entry changed here has had an independent audit of its new wording.

- **CLM-B-006, 007, 009, 010.** Reworded to what each source supports.
- **CLM-B-030 to CLM-B-033, added.** Kingman and Goodhart were not opened in full. The Vivado rule was read in the 2017.3 edition, and the bibliography cites 2026.2.
- **Open: the queueing contract.** It still says that pull dispatch exceeds "the best possible open-loop arrival rate". The text now claims this only against Poisson submissions.

## Recheck, 2026-12-27

- **CLM-B-006, 030, 031, 032, 033.** Locators and labels made more exact. The Vivado rule is now read in the cited 2026.2 edition and is stated as a default.
- **CLM-B-034 and CLM-B-035, added.** They cover the forecast and the pull-dispatch comparison, both deductions from the stated models.
