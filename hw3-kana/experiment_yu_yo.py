"""Paired random-substitution versus small-yu/yo experiment. No TeX/PDF output."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import platform
import random
from datetime import datetime
from experiment import get_data, editset, length_band, SHA, VERSION

ROOT = Path(__file__).resolve().parent
LEGACY_METHODS = ('distance_lexical', 'exact_first', 'common_first')
METHODS = (*LEGACY_METHODS, 'exact_confusion_common')
FOURTH_RULE = {'version':'exact_confusion_common_v1', 'frozen_on':'2026-12-16',
               'order':['exact_match','one_yu_yo_swap','dictionary_common_flag','unicode_order'],
               'candidate_search':'unchanged_one_edit', 'uses_gold_or_condition':False}
CONDITIONS = ('clean', 'random', 'confusion')
SWAP = {'ゅ': 'ょ', 'ょ': 'ゅ'}
DEFAULTS = dict(sample_seed=1701, position_seed=1702, replacement_seed=1703, per_cell=50)


def read_config(path):
    settings = json.loads(Path(path).read_text(encoding='utf-8-sig'))
    if not isinstance(settings, dict) or set(settings) != set(DEFAULTS):
        raise ValueError('Config must contain sample_seed, position_seed, replacement_seed, per_cell.')
    if any(type(value) is not int for value in settings.values()) or settings['per_cell'] < 1:
        raise ValueError('Seeds must be integers; per_cell must be a positive integer.')
    return settings


def write_csv(path, fields, rows):
    with Path(path).open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def rankings(query, dictionary, alphabet):
    candidates = editset(query, alphabet, dictionary) | ({query} if query in dictionary else set())
    return {
        'distance_lexical': sorted(candidates, key=lambda word: (word != query, word)),
        'exact_first': sorted(candidates, key=lambda word: (word != query, not dictionary[word], word)),
        'common_first': sorted(candidates, key=lambda word: (not dictionary[word], word != query, word)),
        'exact_confusion_common': sorted(candidates,key=lambda word:
            (word!=query,not is_yu_yo_confusion(query,word),not dictionary[word],word)),
    }


def is_yu_yo_confusion(query, candidate):
    """One and only one small-yu/yo swap, at any position; no gold information."""
    if len(query)!=len(candidate):
        return False
    changes=[(left,right) for left,right in zip(query,candidate) if left!=right]
    return len(changes)==1 and SWAP.get(changes[0][0])==changes[0][1]


def read_csv(path):
    with Path(path).open(encoding='utf-8-sig',newline='') as stream:
        return list(csv.DictReader(stream))


def select_targets(dictionary, settings, limit=None):
    pools = {(common, band): [] for common in (False, True) for band in ('2–3', '4–5', '6–8')}
    for word in sorted(dictionary):
        if 2 <= len(word) <= 8 and any(char in SWAP for char in word):
            pools[dictionary[word], length_band(len(word))].append(word)
    count = settings['per_cell']
    if any(len(pool) < count for pool in pools.values()):
        raise ValueError('per_cell exceeds a stratum size: '+str({str(k): len(v) for k,v in pools.items()}))
    if limit is not None and (type(limit) is not int or not 1 <= limit <= count*6):
        raise ValueError('pilot_targets must be between 1 and 6 * per_cell.')
    sample_rng, position_rng = random.Random(settings['sample_seed']), random.Random(settings['position_seed'])
    samples = {key: sample_rng.sample(pool, count) for key, pool in sorted(pools.items())}
    targets = []
    # Round-robin order makes the pilot a prefix of the formal target list.
    for index in range(count):
        for common, band in sorted(samples):
            word = samples[common, band][index]
            positions = [i for i,c in enumerate(word) if c in SWAP]
            position = position_rng.choice(positions)
            targets.append(dict(target_id=f'T{len(targets)+1:04d}', target=word,
                                common=int(common), length_band=band, position=position+1,
                                original=word[position]))
    if limit is not None:
        targets = targets[:limit]
    return targets, {str(key):len(pool) for key,pool in sorted(pools.items())}


def make_queries(target, position, alphabet, rng):
    original = target[position]
    replacement = rng.choice([char for char in alphabet if char != original])
    def change(char):
        return target[:position]+char+target[position+1:]
    return {'clean': target, 'random': change(replacement), 'confusion': change(SWAP[original])}


def run(config, out, data=None, pilot_targets=10, replay=None):
    source_manifest=None
    if replay is not None:
        replay=Path(replay).resolve()
        source_manifest=json.loads((replay/'manifest.json').read_text(encoding='utf-8'))
        settings=source_manifest['config']
        pilot_targets=source_manifest['pilot_targets']
        if source_manifest['data_sha256']!=SHA:
            raise ValueError('Replay dictionary differs from the pinned dataset.')
    else:
        settings = read_config(config)
    out = Path(out).resolve()
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise ValueError('Output must be a new or empty folder: '+str(out))
    dictionary, entries = get_data(Path(data) if data else ROOT/'data/jmdict.tgz')
    alphabet = ''.join(sorted(set(''.join(dictionary))))
    targets, pools = select_targets(dictionary, settings, pilot_targets)
    replay_rows={}
    if replay is not None:
        source_targets=read_csv(replay/'targets.csv')
        if source_targets!=[{k:str(v) for k,v in row.items()} for row in targets]:
            raise ValueError('Replay target list or positions differ from the recorded sampling rules.')
        for row in read_csv(replay/'trials.csv'):
            key=row['target_id'],row['condition']
            if key in replay_rows or row['condition'] not in CONDITIONS:
                raise ValueError('Duplicate or unknown replay condition.')
            replay_rows[key]=row
        if len(replay_rows)!=len(targets)*3:
            raise ValueError('Replay is missing paired queries.')
    rng = random.Random(settings['replacement_seed'])
    trials, details = [], []
    for target in targets:
        word, position = target['target'], target['position']-1
        queries=make_queries(word, position, alphabet, rng) if replay is None else {
            condition:replay_rows[target['target_id'],condition]['query'] for condition in CONDITIONS}
        for condition, query in queries.items():
            if replay is not None:
                old=replay_rows[target['target_id'],condition]
                if any(old.get(key)!=str(value) for key,value in target.items()):
                    raise ValueError('Replay metadata does not match targets.csv.')
                changes=[i for i,(a,b) in enumerate(zip(word,query)) if a!=b]
                if len(word)!=len(query) or (query!=word if condition=='clean' else changes!=[position]):
                    raise ValueError('Invalid replay edit.')
                if condition=='confusion' and query[position]!=SWAP[word[position]]:
                    raise ValueError('Invalid replay confusion.')
            predictions = rankings(query, dictionary, alphabet)
            row = dict(**target, condition=condition, query=query, replacement=query[position],
                       query_in_lexicon=int(query in dictionary), candidate_count=len(predictions['exact_first']))
            for method, words in predictions.items():
                row[method+'_rank'] = words.index(word)+1 if word in words else 0
            if replay is not None:
                for method in LEGACY_METHODS:
                    if row[method+'_rank']!=int(old[method+'_rank']):
                        raise ValueError('Legacy ranking changed during replay: '+method)
            trials.append(row)
            details.append(dict(target_id=target['target_id'], condition=condition, target=word, query=query,
                                rankings={method:words[:10] for method,words in predictions.items()}))
    out.mkdir(parents=True, exist_ok=True)
    write_csv(out/'targets.csv', list(targets[0]), targets)
    write_csv(out/'trials.csv', list(trials[0]), trials)
    (out/'candidates.jsonl').write_text(''.join(json.dumps(row,ensure_ascii=False)+'\n' for row in details),encoding='utf-8')
    manifest = dict(experiment='yu_yo_paired_v2', methods=list(METHODS),fourth_rule=FOURTH_RULE,
                    mode='full' if pilot_targets is None else 'pilot',
                    config=settings, pilot_targets=pilot_targets, target_count=len(targets), query_count=len(trials),
                    strata=pools, dictionary_entries=entries, dictionary_readings=len(dictionary),
                    dictionary_version=VERSION, data_sha256=SHA, python=platform.python_version(),
                    random_policy='uniform dictionary alphabet excluding original; retain overlap with confusion',
                    position_indexing='1-based Unicode code points', candidates_saved_per_method=10,
                    source_sha256={name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest()
                                   for name in ['experiment.py','experiment_yu_yo.py','audit_yu_yo.py']})
    if replay is not None:
        manifest['replay']={'source_experiment':source_manifest['experiment'],
                            'targets_sha256':hashlib.sha256((replay/'targets.csv').read_bytes()).hexdigest(),
                            'trials_sha256':hashlib.sha256((replay/'trials.csv').read_bytes()).hexdigest(),
                            'original_queries_reused':True,'legacy_ranks_unchanged':True}
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    print(f'Generated {len(targets)} targets, {len(trials)} queries: {out}',flush=True)
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',type=Path,default=ROOT/'config_yu_yo.json')
    parser.add_argument('--out',type=Path)
    parser.add_argument('--data',type=Path,default=ROOT/'data/jmdict.tgz')
    parser.add_argument('--full',action='store_true',help='Run all six strata; default is a ten-target pilot')
    parser.add_argument('--pilot-targets',type=int,default=10)
    parser.add_argument('--replay',type=Path,help='Reuse recorded targets and queries; verify all three legacy ranks')
    args = parser.parse_args()
    out = args.out or ROOT/'runs'/('yu-yo-'+datetime.now().strftime('%Y%m%d-%H%M%S-%f'))
    try:
        run(args.config,out,args.data,None if args.full else args.pilot_targets,args.replay)
    except (ValueError,OSError) as error:
        parser.exit(2,str(error)+'\n')


if __name__=='__main__':
    main()
