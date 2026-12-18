"""Run the frozen evaluation and its audits without changing reference artifacts."""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import uuid

ROOT = Path(__file__).resolve().parents[4]
REFERENCE = ROOT / 'runs/validation-20261216-v1'
OUTPUTS = ('trials.csv', 'candidates.jsonl', 'summary.csv',
           'method_comparison.csv', 'paired_bootstrap.csv', 'audit.json')


def read_csv(path):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path,
                        help='New directory under verification-output/ (relative to repository root).')
    args = parser.parse_args()
    default = Path('verification-output') / (
        'skill-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '-' + uuid.uuid4().hex[:8])
    out = (ROOT / (args.out or default)).resolve()
    allowed = (ROOT / 'verification-output').resolve()
    if not out.is_relative_to(allowed) or out == allowed:
        parser.error('--out must be a new subdirectory of verification-output/.')
    if out.exists():
        parser.error('Output already exists; choose a new directory.')
    out.mkdir(parents=True)
    report = {
        'status': 'running',
        'executed_at_utc': datetime.now(timezone.utc).isoformat(),
        'python_version': sys.version.split()[0],
        'execution': 'tool-run; not evidence of personal author operation',
        'scope': 'fresh evaluation of published cases; not historical resampling',
        'output': out.relative_to(ROOT).as_posix(),
        'tex_pdf_generated': False,
        'stages': [],
    }
    stages = [
        ('behavior-tests', ['-m', 'unittest', 'discover', '-s', 'tests']),
        ('evaluate', ['hw3-kana/validation_study.py', 'evaluate', '--dataset',
                      'runs/validation-20261216-v1/dataset', '--out',
                      (out / 'results').relative_to(ROOT).as_posix()]),
        ('compare', ['verify_results.py', (out / 'results').relative_to(ROOT).as_posix()]),
    ]
    try:
        for name, arguments in stages:
            print('Running ' + name + '...', flush=True)
            command = [sys.executable, '-B', '-X', 'utf8', *arguments]
            log = out / (name + '.log')
            with log.open('w', encoding='utf-8') as stream:
                completed = subprocess.run(command, cwd=ROOT, stdout=stream,
                                           stderr=subprocess.STDOUT, check=False)
            report['stages'].append({'name': name, 'command': ['python', '-B', '-X', 'utf8', *arguments],
                                     'exit_code': completed.returncode, 'log': log.name})
            if completed.returncode:
                raise RuntimeError(name + ' failed; see ' + log.name)
            print('PASS: ' + name, flush=True)
        audit = json.loads((out / 'results/audit.json').read_text(encoding='utf-8'))
        if audit.get('status') != 'passed':
            raise RuntimeError('Evaluator audit did not pass.')
        report['targets'] = audit['targets']
        report['queries'] = audit['queries']
        report['main_results'] = [row for row in read_csv(out / 'results/summary.csv')
                                  if row['condition'] == 'all_errors' and row['subset'] == 'all'
                                  and row['method'] in ('exact_first', 'exact_confusion_common')]
        report['output_sha256'] = {name: hashlib.sha256((out / 'results' / name).read_bytes()).hexdigest()
                                   for name in OUTPUTS}
        report['dataset_manifest_sha256'] = audit['dataset_manifest_sha256']
        report['frozen_source'] = audit['frozen_source']
        report['status'] = 'passed'
    except Exception as error:
        report['status'] = 'failed'
        report['error'] = str(error)
    finally:
        (out / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n',
                                        encoding='utf-8')
    print(report['status'].upper() + ': ' + str(out / 'report.json'), flush=True)
    return 0 if report['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
