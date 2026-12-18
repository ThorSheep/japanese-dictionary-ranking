# Confusion-Priority Ranking for Japanese Dictionary Lookup

**English** | [繁體中文](README.zh-TW.md)

Reproducibility materials for a mini-thesis comparing four ranking strategies over the same one-edit candidate set. The fourth strategy prioritizes one small-kana ゅ/ょ substitution after exact matching and before the binary dictionary commonness flag.

## Manuscript status

The manuscript includes the author-confirmed motivation, consolidated limitations, reproducibility statement and AI-use reflection, including shortcomings of the initial AI draft and the author's requested corrections. The source includes the GitHub repository link, and the included PDF has been recompiled by the author and synchronized with the local English working copy. Main results can be reproduced using the commands below.

## Contents

```text
README.md
README.zh-TW.md
.gitignore
.gitattributes
verify_results.py
.agents/skills/jdict-reproduce/
  SKILL.md
  scripts/run.py
skill-demo/report.json
hw3-kana/
  experiment.py
  experiment_yu_yo.py
  validation_study.py
tests/
  test_method4.py
paper-en/
  main.tex
  main.pdf
  arxiv.sty
runs/validation-20261216-v1/
  dataset/
    protocol.json
    excluded_readings.csv
    targets.csv
    cases.csv
    dataset_manifest.json
  en/results/
    trials.csv
    candidates.jsonl
    summary.csv
    method_comparison.csv
    paired_bootstrap.csv
    audit.json
  main_results.csv
  main_comparison.csv
  example_cases.csv
```

The repository includes the English-facing implementation and recorded results, with English and Traditional Chinese README files. Japanese readings and original-language bibliographic metadata are retained. Tutorials, Chinese project/manuscript copies, historical document mirrors, archives, local editor configuration, and build intermediates are excluded.

## Environment

- Python 3.11 or newer; the portable package was checked with Python 3.11.9 on Windows.
- The experiment and its checks use only the Python standard library.
- An internet connection is needed to obtain the pinned dictionary on first use. No external service or AI API is used for evaluation.
- LaTeX is needed only to rebuild the paper, separately from experiment evaluation.

Run the commands below from the repository root. On systems where Python is named `python3`, substitute that command for `python`.

## Data and fixed settings

The dictionary archive is the English-gloss JMdict conversion from [jmdict-simplified](https://github.com/scriptin/jmdict-simplified), version `3.6.2+20261201004531`. The task retrieves Japanese readings; English glosses are not used as retrieval targets.

The evaluator automatically downloads a missing archive to `hw3-kana/data/jmdict.tgz` and verifies its SHA-256 before parsing. The full archive is not included in Git. For offline use, place the exact archive at that path beforehand. The pinned download is:

[jmdict-eng-3.6.2+20261201004531.json.tgz](https://github.com/scriptin/jmdict-simplified/releases/download/3.6.2%2B20261201004531/jmdict-eng-3.6.2%2B20261201004531.json.tgz)

Required SHA-256:

```text
7cfd77275c340adce8bd71041a6f5d36a3f27c8b459f7a650c8f74b87ce0c5c1
```

The archive contains 219,330 entries, yielding 209,051 normalized distinct readings. The published test set contains 1,020 unique targets excluded from earlier target records. It balances common/non-common status and lengths 2–3, 4–5, and 6–8 within each arm.

| Arm | Targets | Error queries | Clean controls |
| --- | ---: | ---: | ---: |
| General errors | 600 | 2,400 | 600 |
| True ゅ/ょ confusion | 120 | 120 | 120 |
| Decoy stress | 300 | 300 | 300 |
| Total | 1,020 | 2,820 | 1,020 |

The general arm creates one deletion, insertion, substitution and adjacent transposition per target. The true-confusion arm swaps one ゅ/ょ position. Stress queries are absent from the dictionary, have at least one non-target confusion-priority candidate, and designate another one-edit candidate as gold. One gold is sampled per stress query without consulting method ranks.

| Setting | Value |
| --- | --- |
| Target sampling seed | 26121601 |
| Error generation seed | 26121602 |
| Stress sampling seed | 26121603 |
| Bootstrap base seed | 26121604 |
| Bootstrap replicates | 2,000 |
| Frozen fourth rule | exact_confusion_common_v1 |

Bootstrap resampling is paired, stratified into six cells, and clustered by target. All four errors of a general target stay together. The implemented seed is the base plus `10 * arm_index + k`, with arm indices 0/1/2 for general/positive/stress and k equal to 1 or 3.

## Reproduce every recorded validation output

```powershell
python -B -X utf8 hw3-kana/validation_study.py evaluate --dataset runs/validation-20261216-v1/dataset --out runs/reproduced/en/results
```

The destination must be new or empty. To repeat the run, choose a new destination and pass that same destination to the comparison command below. Evaluation checks frozen data/source hashes, target exclusions, candidate-set equality and independently computed ranks. It writes CSV, JSON and JSONL, leaving the manuscript and PDF untouched.

Compare the new output with the recorded experiment:

```powershell
python -B -X utf8 verify_results.py runs/reproduced/en/results
```

Expected final message:

```text
PASS: all six recorded outputs, two compact tables and paper examples match.
```

The comparison checks the six complete outputs byte for byte, extracts the two compact result tables, and checks each published example against the trial data. This reproduces scores on the fixed published cases. Recreating the original sampling process also requires the historical exclusion sources listed in `dataset/protocol.json`; those development logs are not part of this compact release. The exclusion list and published cases are included.

Keep the frozen files unchanged while reproducing reported scores. `.gitattributes` disables line-ending normalization to preserve hash-checked bytes across platforms. Automatic formatting or newline changes to the three frozen programs or dataset files will cause validation to reject them. Use a separate research version for modified rules or sampling.

## Agent skill (HW3 bonus)

The repository includes [jdict-reproduce](.agents/skills/jdict-reproduce/SKILL.md), a skill that packages the experiment reproduction and results audit. Open this repository as the working folder in Codex and request:

```text
Use $jdict-reproduce to rerun the published experiment, check the paper tables and examples, and explain both the improvements and regressions.
```

If the host does not discover repository skills, point the agent to `.agents/skills/jdict-reproduce/SKILL.md` directly. The same pipeline is available without an agent:

```powershell
python -B -X utf8 .agents/skills/jdict-reproduce/scripts/run.py
```

It runs the behavior tests, a fresh frozen-dataset evaluation and the recorded-output comparison, then writes stage logs, checksums and `report.json` to a new folder under `verification-output/`. A failed stage returns a nonzero exit code. The report distinguishes tool execution from personal author operation. It does not edit or compile the manuscript. The first run needs the pinned dictionary, as described above. This skill wraps existing scientific logic; it adds no method or changes to the reported results.

[skill-demo/report.json](skill-demo/report.json) records a successful agent-run demonstration on December 19, 2026 (Asia/Taipei): five behavior tests, 1,020 targets and 3,840 queries. All six outputs, both compact tables and the published examples matched. This historical report is an example of the skill's output; run the command above to perform a fresh check.

## Locate the numbers

Paths in this table are relative to `runs/validation-20261216-v1/`.

| File | Purpose |
| --- | --- |
| `dataset/protocol.json` | Sampling settings, historical source hashes and seeds |
| `dataset/excluded_readings.csv` | Excluded target readings |
| `dataset/targets.csv` and `dataset/cases.csv` | Published targets and queries |
| `dataset/dataset_manifest.json` | Frozen data, dictionary and source hashes |
| `en/results/trials.csv` | Per-query target ranks under all four methods |
| `en/results/candidates.jsonl` | Top ten candidates per method and query |
| `en/results/summary.csv` | Full arm, condition and subset hit rates |
| `en/results/method_comparison.csv` | Paired gains, losses and rank changes against exact_first |
| `en/results/paired_bootstrap.csv` | Paired effect intervals |
| `en/results/audit.json` | Runtime validation checks |
| `main_results.csv` | Twelve rows for the main four-method result table |
| `main_comparison.csv` | Three error-arm comparisons against exact_first |
| `example_cases.csv` | Inspectable paper examples |

Primary M4-versus-M2 results on error queries:

| Arm | Baseline Top-1 | Fourth Top-1 | Baseline Top-3 | Fourth Top-3 |
| --- | ---: | ---: | ---: | ---: |
| General errors | 56.96% | 56.92% | 71.17% | 71.17% |
| True confusion | 32.50% | 69.17% | 53.33% | 100.00% |
| Decoy stress | 34.00% | 0.00% | 64.67% | 57.67% |

These are synthetic, same-dictionary tests. Stress Top-1 is structurally zero because a non-gold priority candidate precedes gold. Arm proportions do not estimate natural typing frequencies. Exact-first strategies retain 100% Top-1 on the 1,020 clean controls; common_first retains 710 (69.61%).

## Run behavior checks

```powershell
python -B -X utf8 -m unittest discover -s tests
```

Five existing tests check the confusion predicate, exact-match priority, commonness tie-breaking and shared candidate sets without downloading the dictionary.

## Compile the English draft

The existing draft uses the [arXiv preprint style by George Kour](https://github.com/kourgeorge/arxiv-style), included as `paper-en/arxiv.sty`. With Tectonic available:

```powershell
cd paper-en
tectonic --synctex --keep-logs main.tex
cd ..
```

The manuscript currently uses Windows fonts Times New Roman, Arial and Yu Gothic. Compiling on a different system requires installing these fonts or deliberately selecting available equivalents. PDF generation is separate from the Python experiment. The included PDF was compiled from the updated source; recompile whenever the manuscript changes.

## Data attribution and AI assistance

Japanese dictionary readings originate from JMdict, maintained by the [Electronic Dictionary Research and Development Group](https://www.edrdg.org/wiki/JMdict-EDICT_Dictionary_Project.html), via scriptin's jmdict-simplified conversion. See the [upstream licence](https://github.com/scriptin/jmdict-simplified/blob/master/LICENSE.txt). The dictionary-derived reading subsets are shared under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Transformations include NFKC normalization, katakana-to-hiragana conversion, duplicate merging, stratified sampling and synthetic query construction. The full source archive is downloaded separately with its original version and checksum.

Codex/ChatGPT assisted with implementation, test construction, execution, analysis and drafting. This validation was executed through local tools by the agent; the author's personal checks are to be stated according to work actually completed. The manuscript includes the author's confirmed account of topic selection, method observations, personal operation, AI-assisted validation, and LaTeX editing.
