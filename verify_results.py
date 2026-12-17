"""Compare a fresh evaluation with the recorded validation and compact paper tables."""
import argparse
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REFERENCE = ROOT / 'runs/validation-20261216-v1'


def read(path):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


def verify(actual):
    actual = Path(actual).resolve()
    names = ['trials.csv', 'candidates.jsonl', 'summary.csv',
             'method_comparison.csv', 'paired_bootstrap.csv', 'audit.json']
    for name in names:
        if (actual / name).read_bytes() != (REFERENCE / 'en/results' / name).read_bytes():
            raise ValueError('Recorded output differs: ' + name)
    for full, compact in [('summary.csv', 'main_results.csv'),
                          ('method_comparison.csv', 'main_comparison.csv')]:
        selected = [r for r in read(actual / full)
                    if r['condition'] == 'all_errors' and r['subset'] == 'all']
        if selected != read(REFERENCE / compact):
            raise ValueError('Compact paper table differs: ' + compact)
    trials = {r['case_id']: r for r in read(actual / 'trials.csv')}
    for example in read(REFERENCE / 'example_cases.csv'):
        if trials[example['case_id']] != example:
            raise ValueError('Paper example differs: ' + example['case_id'])
    print('PASS: all six recorded outputs, two compact tables and paper examples match.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('results', type=Path)
    verify(parser.parse_args().results)
