# Log Template Normalizer

[![CI](https://github.com/MHKhan50/log-template-normalizer/actions/workflows/ci.yml/badge.svg)](https://github.com/MHKhan50/log-template-normalizer/actions/workflows/ci.yml)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25128627.svg)](https://doi.org/10.5281/zenodo.25128627)

**Turning raw log lines into event templates (`user <*> logged in from <*>`) is the first step of log triage. How
well do simple, untuned methods do on real logs, and how much of the accuracy reported in the literature comes from
tuning each method on the test logs themselves?**

Version `0.1.0` · Python 3.9+ · standard library only · seconds on a laptop

## Methods
| Method | What it does |
|---|---|
| `mask` | replaces variable-looking tokens with `<*>`; identical results form one event. The variables are numbers, IPs, hex values, UUIDs, HDFS block ids and paths. |
| `drain` | the Drain fixed-depth parse tree (He, Zhu, Zheng and Lyu, ICWS 2017) on top of the same masks |
| `drain-raw` | Drain with no masks (ablation) |

All methods use **one fixed setting for every system**: depth 4, similarity 0.4, 100 children per node, and the same
masks. Nothing is tuned per dataset.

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

![Grouping accuracy](results/grouping_accuracy.svg)

| System | events | GA mask | GA drain | GA drain-raw |
|---|---|---|---|---|
| Android | 166 | 0.828 | 0.817 | 0.789 |
| Apache | 6 | 1.000 | 1.000 | 1.000 |
| BGL | 120 | 0.844 | 0.971 | 0.971 |
| HDFS | 14 | 0.998 | 0.998 | 0.998 |
| HPC | 46 | 0.946 | 0.900 | 0.754 |
| Hadoop | 114 | 0.946 | 0.945 | 0.955 |
| HealthApp | 75 | 1.000 | 0.778 | 0.658 |
| Linux | 118 | 0.189 | 0.235 | 0.690 |
| Mac | 341 | 0.832 | 0.737 | 0.742 |
| OpenSSH | 27 | 0.336 | 0.787 | 0.787 |
| OpenStack | 43 | 0.527 | 0.807 | 0.818 |
| Proxifier | 8 | 0.001 | 0.000 | 0.025 |
| Spark | 36 | 0.925 | 0.943 | 0.924 |
| Thunderbird | 149 | 0.231 | 0.952 | 0.950 |
| Windows | 50 | 0.707 | 0.570 | 0.571 |
| Zookeeper | 50 | 0.995 | 0.967 | 0.967 |
| **mean** | | **0.706** | **0.775** | **0.787** |

The mean pairwise F1 is 0.843 for `mask`, 0.919 for `drain` and 0.946 for `drain-raw`. Template accuracy and
per-system timings are in `results/summary.md` and `summary.json`.

**How much does tuning on the test logs add?** Mean GA of Drain over the 16 systems, sweeping the similarity
threshold from 0.2 to 0.8:

| Variant | fixed 0.4 | best single threshold for all systems | best threshold chosen per system |
|---|---|---|---|
| drain (with masks) | 0.775 | 0.814 | 0.852 |
| drain-raw | 0.787 | 0.796 | **0.879** |

What this shows:
1. **Untuned Drain reaches GA 0.78–0.79, not the ~0.86 often quoted.** Choosing the threshold separately for each
   system on the same logs that are then scored raises it to 0.88. That is roughly the whole gap. Accuracy reported
   with per-dataset settings is an optimistic estimate of how a parser does on new logs.
2. **Generic masks help on some systems and hurt on others.** They are essential where variables sit at the start of
   a line, such as HPC (+0.15) and HealthApp (+0.12). They cost a lot on Linux (−0.45), where masking numbers merges
   events that differ only in a number the labels treat as constant. On average they do not help: 0.775 against
   0.787.
3. **Masking alone is not a parser.** It does well where variables look like variables, for example Apache, HDFS and
   Zookeeper. It fails where they do not, such as user names and host names in Thunderbird, OpenSSH and Linux.
4. **Two systems defeat every untuned method.** On Proxifier the true events are "open" and "close" lines that vary
   in length, and Drain's first split is by line length. Windows mixes many near-identical lines. Both need
   system-specific rules.

## Limitations
- The labels are the original LogHub-2k templates, which contain known errors. Corrected labels (Khan et al., ICSE
  2022) and LogHub-2.0 (He et al., ISSRE 2023) would change some numbers. This is why template accuracy is low on
  HDFS and Hadoop even where grouping is right.
- There are 2,000 messages per system, so the results say nothing about speed or drift on months of logs.
- Only Drain and masking are compared, not newer parsers based on language models.

## Run
```bash
python3 -m pytest -q
PYTHONPATH=src python3 -m logtemplate.cli benchmark --out results            # downloads LogHub-2k on first use
PYTHONPATH=src python3 -m logtemplate.cli benchmark --loghub path/to/loghub --out results
echo "Accepted password for alice from 10.0.0.7 port 5022 ssh2" | PYTHONPATH=src python3 -m logtemplate.cli mask
```

## References
- He, P., Zhu, J., Zheng, Z. and Lyu, M. R. (2017). Drain: an online log parsing approach with fixed depth tree. ICWS.
- Zhu, J. et al. (2019). Tools and benchmarks for automated log parsing. ICSE-SEIP.
- Khan, Z. A. et al. (2022). Guidelines for assessing the accuracy of log message template identification
  techniques. ICSE.
- He, S. et al. (2023). Loghub: a large collection of system log datasets for AI-driven log analytics. ISSRE.

## Licence and citation
Code: MIT. See `CITATION.cff`. LogHub data: see the loghub repository.

## Authors

**Muzammal Hussain**

Software engineer, data scientist and AI researcher based in Glasgow, United Kingdom (ORCID: [0009-0001-2570-5686](https://orcid.org/0009-0001-2570-5686)).
