---
name: jdict-reproduce
description: Reproduce and audit the published Japanese dictionary ranking experiment, including all four methods, paper tables, and example cases. Use when asked to rerun or verify this repository's reported results.
---

# Reproduce Japanese dictionary ranking results

Use the repository containing `verify_results.py` and `hw3-kana/validation_study.py` as the working directory. Read its README for the pinned dictionary, environment, seeds, and data provenance. Python 3.11+ and the standard library are sufficient.

Run the bundled pipeline:

```text
python -B -X utf8 .agents/skills/jdict-reproduce/scripts/run.py
```

The runner creates a new timestamped folder under `verification-output/`. To choose its name:

```text
python -B -X utf8 .agents/skills/jdict-reproduce/scripts/run.py --out verification-output/my-check
```

The output directory must not already exist. First use downloads the pinned dictionary if `hw3-kana/data/jmdict.tgz` is missing; its checksum is validated by the existing evaluator. An offline run requires that archive beforehand.

The pipeline runs the method behavior tests, evaluates the fixed published dataset, and invokes `verify_results.py` against the fresh results. It records stage logs, a JSON report, the three-arm M2/M4 comparison, and output checksums. A successful run checks six recorded outputs byte for byte, both compact paper tables, and the published examples. This reproduces evaluation on the published cases; it does not recreate historical target sampling.

Read the generated `report.json` and the evaluator's `results/audit.json` before reporting success. Report the output location, test/check status, target and query counts, and the actual M2/M4 Top-1 and Top-3 scores. Explain both true-confusion gains and decoy-stress losses. Stress Top-1 is structurally zero under this constructed protocol; the arm proportions do not estimate natural error frequencies.

Keep the frozen programs, dataset, seeds, and reference results unchanged. If a stage fails, inspect its log and report the mismatch; do not regenerate reference files to make it pass. The runner returns a nonzero exit code on failure and retains diagnostic output. This skill evaluates data only; manuscript editing, PDF compilation, and publishing are separate tasks.

Attribute an agent-run check as agent-run. The submission's author verification should describe only the work the author actually performed.
