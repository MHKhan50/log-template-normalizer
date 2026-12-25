# Log Template Normalizer: Untuned Log Parsing and How Much Tuning Really Adds

[![CI](https://github.com/MHKhan50/log-template-normalizer/actions/workflows/ci.yml/badge.svg)](https://github.com/MHKhan50/log-template-normalizer/actions/workflows/ci.yml)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25128627.svg)](https://doi.org/10.5281/zenodo.25128627)

**Turning raw log lines into event templates (`user <*> logged in from <*>`) is the first step of log triage. How
well do simple, untuned methods do on real logs? How much of the accuracy reported in the literature comes from
tuning each method on the test logs themselves? And how much of that tuning would carry over to a system the parser
has never seen?**

Version `0.2.0` · Python 3.10+ · standard library (matplotlib for figures) · about 6 minutes on a laptop

## Key findings

1. **About half of Drain's tuning gain is real, and half is optimism.**
   - Untuned Drain reaches a mean grouping accuracy (GA) of 0.775.
   - Tuning the similarity threshold separately on each system's own test logs gives 0.852.
   - Tuning it on the other 15 systems and testing on the held-out one gives 0.805. This is how a tuned parser would
     do on a new system.
   - The gap between per-system tuning and the held-out estimate is +0.047 (95% interval +0.009 to +0.104). That gap
     is test-set optimism.
2. **Without masks, the tuning gain is all optimism.** Drain without masks gets 0.787 untuned and 0.783 when tuned on
   other systems, against 0.879 when tuned on each test system. The gap is +0.096 (95% interval +0.028 to +0.177).
3. **The LCS-based Spell parser is weaker untuned and the most tuning-sensitive.**
   - It is 0.130 GA below Drain at its paper default (95% interval −0.210 to −0.061).
   - Per-system tuning flatters it by +0.141.
   - It also depends more on message order: GA moves by up to 0.05 across random orders, while Drain moves by at most
     0.01.
4. **Masks are a strong baseline, not a parser.** Masking alone is 0.069 GA below Drain on average, and the interval
   includes zero (−0.029 to +0.187). Masking wins outright where variables look like variables (HealthApp,
   Zookeeper, Windows), and collapses where they do not (Thunderbird, OpenSSH, Linux).
5. **Proxifier needs a length-free parser with the right threshold.** Every Drain variant scores near zero, because
   Drain's first split is by line length and Proxifier's events vary in length. Spell, which does not split by
   length, reaches 0.53 at the threshold chosen on the other systems.

## Methods
| Method | What it does |
|---|---|
| `mask` | replaces variable-looking tokens with `<*>`; identical results form one event. The variables are numbers, IPs, hex values, UUIDs, HDFS block ids and paths. |
| `drain` | the Drain fixed-depth parse tree (He, Zhu, Zheng and Lyu, ICWS 2017) on top of the same masks |
| `drain-raw` | Drain with no masks (ablation) |
| `spell` | Spell (Du and Li, ICDM 2016): longest-common-subsequence matching on the same masks; no split by length |

The main table uses **one fixed setting for every system**: Drain depth 4, similarity 0.4, 100 children per node;
Spell τ = 0.5; the same masks everywhere. The tuning study then sweeps the threshold from 0.2 to 0.8 in three ways:
- one threshold chosen on all test logs
- **leave one system out:** the threshold is chosen on the other 15 systems and scored on the held-out one
- one threshold per system, chosen on that system's own test logs (what many published tables report)

Order robustness: each online parser is run on 5 random orders of the same messages.

## Data
**LogHub-2k** (Zhu et al., ICSE-SEIP 2019; He et al., ISSRE 2023;
[github.com/logpai/loghub](https://github.com/logpai/loghub)) has 16 systems with 2,000 log messages each, and every
message is labelled with its true event. The data is downloaded on first use and is not redistributed here. LogHub is
free for research and academic use; please cite the loghub repository.

Scores:
- **GA (grouping accuracy):** a message counts as correct only if its predicted group is exactly one true event
  group (Zhu et al. 2019).
- **Pairwise F1:** the F1 score over pairs of messages placed in the same group.
- **PA (template accuracy):** the share of messages whose predicted template equals the labelled one, after
  whitespace and repeated `<*>` are merged.

## Results

![Grouping accuracy per system](figures/grouping_accuracy.png)

| System | events | GA mask | GA drain | GA drain-raw | GA spell |
|---|---|---|---|---|---|
| Android | 166 | 0.828 | 0.817 | 0.789 | 0.619 |
| Apache | 6 | 1.000 | 1.000 | 1.000 | 0.576 |
| BGL | 120 | 0.844 | 0.971 | 0.971 | 0.845 |
| HDFS | 14 | 0.998 | 0.998 | 0.998 | 0.851 |
| HPC | 46 | 0.946 | 0.900 | 0.754 | 0.607 |
| Hadoop | 114 | 0.946 | 0.945 | 0.955 | 0.882 |
| HealthApp | 75 | 1.000 | 0.778 | 0.658 | 0.681 |
| Linux | 118 | 0.189 | 0.235 | 0.690 | 0.158 |
| Mac | 341 | 0.832 | 0.737 | 0.742 | 0.757 |
| OpenSSH | 27 | 0.336 | 0.787 | 0.787 | 0.250 |
| OpenStack | 43 | 0.527 | 0.807 | 0.818 | 0.803 |
| Proxifier | 8 | 0.001 | 0.000 | 0.025 | 0.015 |
| Spark | 36 | 0.925 | 0.943 | 0.924 | 0.920 |
| Thunderbird | 149 | 0.231 | 0.952 | 0.950 | 0.853 |
| Windows | 50 | 0.707 | 0.570 | 0.571 | 0.565 |
| Zookeeper | 50 | 0.995 | 0.967 | 0.967 | 0.939 |
| **mean** | | **0.706** | **0.775** | **0.787** | **0.645** |

The mean pairwise F1 is:
- mask 0.843
- drain 0.919
- drain-raw 0.946
- spell 0.917

Template accuracy, per-system timings and order robustness are in `results/summary.md`.

**How much does tuning add, and how much of it carries over?** Mean GA over the 16 systems:

| Parser | default | tuned on other systems (leave one out) | one threshold tuned on the test logs | tuned per system on the test logs | optimism: per-system minus leave-one-out (95% CI) |
|---|---|---|---|---|---|
| drain | 0.775 | **0.805** | 0.814 | 0.852 | +0.047 [+0.009, +0.104] |
| drain-raw | 0.787 | 0.783 | 0.796 | 0.879 | +0.096 [+0.028, +0.177] |
| spell | 0.645 | 0.664 | 0.703 | 0.806 | +0.141 [+0.069, +0.219] |

![Tuning optimism](figures/tuning_optimism.png)

**Paired differences in mean GA (95% CI, systems resampled)**

| Comparison | Difference | 95% interval |
|---|---|---|
| drain minus mask | +0.069 | −0.029 to +0.187 |
| drain-raw minus drain | +0.012 | −0.035 to +0.083 |
| spell minus drain | −0.130 | −0.210 to −0.061 |

## Limitations
- The labels are the original LogHub-2k templates, which contain known errors. Corrected labels (Khan et al., ICSE
  2022) and LogHub-2.0 (He et al., ISSRE 2023) would change some numbers. This is why template accuracy is low on
  HDFS and Hadoop even where grouping is right.
- There are 2,000 messages per system, so the results say nothing about speed or drift on months of logs.
- Drain, Spell and masking are compared, not newer parsers based on language models.
- With 16 systems, the intervals over systems are wide. The leave-one-out estimate is the honest number to quote,
  not a precise one.

## Run
```bash
pip install -e ".[dev]"
pytest -q
logtemplate benchmark --out results --figures figures          # downloads LogHub-2k on first use
logtemplate benchmark --loghub path/to/loghub --out results     # a local clone
echo "Accepted password for alice from 10.0.0.7 port 5022 ssh2" | logtemplate mask
```

## Changelog

- **0.2.0:**
  - added the Spell parser
  - added leave-one-system-out tuning, which gives an honest estimate of tuned accuracy on a new system
  - added bootstrap intervals over systems and message-order robustness
  - added matplotlib figures and the `logtemplate` command
  - added 7 tests
- **0.1.0:** mask, drain and drain-raw with a threshold sweep.

## References
- He, P., Zhu, J., Zheng, Z. and Lyu, M. R. (2017). Drain: an online log parsing approach with fixed depth tree. ICWS.
- Du, M. and Li, F. (2016). Spell: streaming parsing of system event logs. ICDM.
- Zhu, J. et al. (2019). Tools and benchmarks for automated log parsing. ICSE-SEIP.
- Khan, Z. A. et al. (2022). Guidelines for assessing the accuracy of log message template identification
  techniques. ICSE.
- He, S. et al. (2023). Loghub: a large collection of system log datasets for AI-driven log analytics. ISSRE.

## Licence and citation
Code: MIT. See `CITATION.cff`. LogHub data: see the loghub repository.

## Authors

**Muzammal Hussain**

Software engineer, data scientist and AI researcher based in Glasgow, United Kingdom (ORCID: [0009-0001-2570-5686](https://orcid.org/0009-0001-2570-5686)).
