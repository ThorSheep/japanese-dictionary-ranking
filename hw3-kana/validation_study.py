"""Frozen, target-disjoint synthetic validation; CSV/JSON outputs only."""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime, timezone, timedelta
import hashlib
import json
from pathlib import Path
import random
from statistics import mean
from experiment import get_data, editset, length_band, perturb, SHA, VERSION
from experiment_yu_yo import METHODS, FOURTH_RULE, SWAP, rankings, is_yu_yo_confusion, write_csv

ROOT=Path(__file__).resolve().parent
PLAN={'version':'validation_v1','general_per_cell':100,'positive_per_cell':20,'stress_per_cell_max':50,
      'sample_seed':26121601,'noise_seed':26121602,'stress_seed':26121603,'bootstrap_seed':26121604,
      'bootstrap_replicates':2000,'target_lengths':[2,8],
      'general_operations':['substitution','deletion','insertion','transpose'],
      'primary_baseline':'exact_first','fourth_method':'exact_confusion_common',
      'fourth_rule':FOURTH_RULE,
      'stress_policy':'query absent from dictionary; at least one dictionary yu/yo decoy; gold is another one-edit candidate; no ranking-based selection; one selected target per query; targets unique across arms',
      'sampling_note':'six commonness by length strata; stress capped by available distinct targets; each arm reported separately',
      'evaluation_note':'protocol recorded locally before scoring, not externally preregistered; same dictionary, synthetic errors, no human behavior claims'}


def require(ok,message):
    if not ok:raise ValueError(message)


def read_csv(path):
    with Path(path).open(encoding='utf-8-sig',newline='') as stream:return list(csv.DictReader(stream))


def save_json(path,data):
    Path(path).write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def priority_words(query,dictionary):
    words=[]
    for i,char in enumerate(query):
        if char in SWAP:
            candidate=query[:i]+SWAP[char]+query[i+1:]
            if candidate in dictionary:words.append(candidate)
    return sorted(set(words))


def prepare(workspace,out):
    workspace,out=Path(workspace).resolve(),Path(out).resolve()
    require(not out.exists() or not any(out.iterdir()),'Dataset output must be new or empty.')
    excluded=set(['きゅうり','きゅう','きぼり'])
    prior_queries={'きゅり'}
    sources=[]
    # Capture every available earlier target, including original runs and agent checks.
    paths=sorted(set(workspace.rglob('targets.csv'))|set(workspace.rglob('trials.csv')))
    for path in paths:
        if path.is_relative_to(out):continue
        rows=read_csv(path)
        excluded.update(row['target'] for row in rows if row.get('target'))
        prior_queries.update(row['query'] for row in rows if row.get('query'))
        sources.append({'path':str(path.relative_to(workspace)),'sha256':sha(path)})
    out.mkdir(parents=True,exist_ok=True)
    protocol={**PLAN,'recorded_at':datetime.now(timezone(timedelta(hours=8))).isoformat(),
              'excluded_readings':len(excluded),'previous_sources':sources,
              'additional_explanatory_examples_excluded':['きゅうり','きゅう','きぼり'],
              'stress_previously_observed_queries_excluded':len(prior_queries)}
    save_json(out/'protocol.json',protocol)  # Written before selecting or scoring.
    write_csv(out/'excluded_readings.csv',['reading'],({'reading':w} for w in sorted(excluded)))
    dictionary,entries=get_data(ROOT/'data/jmdict.tgz')
    alphabet=''.join(sorted(set(''.join(dictionary))))
    rng=random.Random(PLAN['sample_seed']);noise=random.Random(PLAN['noise_seed'])
    targets=[];cases=[];used=set(excluded)
    strata=[(c,b) for c in (False,True) for b in ('2–3','4–5','6–8')]
    def add_target(arm,word):
        tid={'general':'G','positive':'P','stress':'S'}[arm]+f'{1+sum(t["arm"]==arm for t in targets):04d}'
        record=dict(target_id=tid,arm=arm,target=word,common=int(dictionary[word]),length_band=length_band(len(word)))
        targets.append(record);used.add(word)
        return record
    def add_case(target,condition,query):
        special=priority_words(query,dictionary)
        cases.append(dict(**target,case_id=target['target_id']+'-'+condition,condition=condition,query=query,
                          query_in_lexicon=int(query in dictionary),gold_priority=int(is_yu_yo_confusion(query,target['target'])),
                          false_priority_count=sum(w!=target['target'] for w in special),
                          priority_candidates=json.dumps(special,ensure_ascii=False)))
    def sample(arm,count,eligible):
        pools={key:[] for key in strata}
        for word in sorted(dictionary):
            if word not in used and 2<=len(word)<=8 and eligible(word):
                pools[dictionary[word],length_band(len(word))].append(word)
        require(all(len(pool)>=count for pool in pools.values()),'Insufficient target-disjoint stratum: '+arm)
        for key in strata:
            for word in rng.sample(pools[key],count):yield word
    for word in sample('general',PLAN['general_per_cell'],lambda w:len(set(w))>1):
        target=add_target('general',word);add_case(target,'clean',word)
        for operation in PLAN['general_operations']:
            add_case(target,operation,perturb(word,operation,noise,alphabet))
    for word in sample('positive',PLAN['positive_per_cell'],lambda w:any(c in SWAP for c in w)):
        target=add_target('positive',word);pos=noise.choice([i for i,c in enumerate(word) if c in SWAP])
        query=word[:pos]+SWAP[word[pos]]+word[pos+1:]
        add_case(target,'clean',word);add_case(target,'confusion',query)
    # Generate stress queries by reversing a decoy; select gold without computing any rankings.
    queries=set()
    for word in sorted(dictionary):
        if 2<=len(word)<=8:
            for i,char in enumerate(word):
                if char in SWAP:
                    q=word[:i]+SWAP[char]+word[i+1:]
                    if q not in dictionary and q not in prior_queries:queries.add(q)
    ordered=sorted(queries);stress_rng=random.Random(PLAN['stress_seed']);stress_rng.shuffle(ordered)
    counts=Counter();inspected=0
    for query in ordered:
        if all(counts[key]>=PLAN['stress_per_cell_max'] for key in strata):break
        inspected+=1
        special=set(priority_words(query,dictionary))
        candidates=editset(query,alphabet,dictionary)
        eligible=[word for word in sorted(candidates-special-used) if 2<=len(word)<=8
                  and counts[dictionary[word],length_band(len(word))]<PLAN['stress_per_cell_max']]
        if not eligible:continue
        word=stress_rng.choice(eligible);key=dictionary[word],length_band(len(word))
        target=add_target('stress',word);counts[key]+=1
        add_case(target,'clean',word);add_case(target,'decoy_error',query)
    require(all(counts[key]>0 for key in strata),'A stress stratum has no samples.')
    require(len({t['target'] for t in targets})==len(targets),'Targets overlap across arms.')
    require(not ({t['target'] for t in targets}&excluded),'Development target leakage.')
    write_csv(out/'targets.csv',list(targets[0]),targets)
    write_csv(out/'cases.csv',list(cases[0]),cases)
    manifest=dict(study='target_disjoint_validation_v1',dictionary_sha256=SHA,dictionary_version=VERSION,
                  dictionary_entries=entries,methods=list(METHODS),fourth_rule=FOURTH_RULE,
                  targets_by_arm=dict(Counter(t['arm'] for t in targets)),queries_by_arm=dict(Counter(c['arm'] for c in cases)),
                  stress_strata={str(key):counts[key] for key in strata},stress_queries_inspected=inspected,
                  previously_seen_query_overlap_by_arm=dict(Counter(c['arm'] for c in cases if c['query'] in prior_queries)),
                  duplicate_query_strings=len(cases)-len({c['query'] for c in cases}),
                  frozen_files={name:sha(out/name) for name in ['protocol.json','excluded_readings.csv','targets.csv','cases.csv']},
                  frozen_source={name:sha(ROOT/name) for name in ['experiment.py','experiment_yu_yo.py','validation_study.py']})
    save_json(out/'dataset_manifest.json',manifest)
    print('Frozen dataset:',manifest['targets_by_arm'],manifest['queries_by_arm'],flush=True)
    return out


def independent_priority(query,word):
    if len(query)!=len(word):return False
    ix=[i for i in range(len(query)) if query[i]!=word[i]]
    return len(ix)==1 and {query[ix[0]],word[ix[0]]}=={'ゅ','ょ'}


def hit(row,method,k):return int(0<int(row[method+'_rank'])<=k)


def evaluate(dataset,out):
    dataset,out=Path(dataset).resolve(),Path(out).resolve()
    require(not out.exists() or not any(out.iterdir()),'Results output must be new or empty.')
    manifest=json.loads((dataset/'dataset_manifest.json').read_text(encoding='utf-8'))
    for name,digest in manifest['frozen_files'].items():require(sha(dataset/name)==digest,'Frozen dataset changed: '+name)
    for name,digest in manifest['frozen_source'].items():require(sha(ROOT/name)==digest,'Frozen code changed: '+name)
    require(manifest['fourth_rule']==FOURTH_RULE,'Fourth rule changed.')
    dictionary,_=get_data(ROOT/'data/jmdict.tgz');alphabet=''.join(sorted(set(''.join(dictionary))))
    cases,targets=read_csv(dataset/'cases.csv'),read_csv(dataset/'targets.csv')
    excluded={r['reading'] for r in read_csv(dataset/'excluded_readings.csv')}
    require(len({r['case_id'] for r in cases})==len(cases),'Duplicate case identifiers.')
    require(len({r['target'] for r in targets})==len(targets),'Duplicate target readings.')
    target_map={r['target_id']:r for r in targets}
    rows=[];details=[]
    for index,case in enumerate(cases):
        word,query=case['target'],case['query']
        require(word not in excluded and word in dictionary,'Invalid or development target.')
        require(all(case[k]==v for k,v in target_map[case['target_id']].items()),'Target metadata mismatch.')
        require(int(case['common'])==int(dictionary[word]) and case['length_band']==length_band(len(word)),'Wrong stratum.')
        special=priority_words(query,dictionary)
        require(json.loads(case['priority_candidates'])==special,'Wrong priority candidate metadata.')
        require(int(case['false_priority_count'])==sum(w!=word for w in special),'Wrong decoy count.')
        require(int(case['gold_priority'])==independent_priority(query,word),'Wrong gold-priority label.')
        pred=rankings(query,dictionary,alphabet);candidate_set=set(pred['exact_first'])
        require(word in candidate_set,'Gold is outside unchanged candidate search.')
        if case['condition']=='clean':require(query==word,'Invalid clean case.')
        else:require(query!=word,'Error does not change target.')
        if case['arm']=='stress' and case['condition']!='clean':
            require(query not in dictionary and special and word not in special,'Invalid stress case.')
        if case['arm']=='positive' and case['condition']!='clean':require(word in special,'Invalid positive case.')
        keys={'distance_lexical':lambda w:(w!=query,w),
              'exact_first':lambda w:(w!=query,not dictionary[w],w),
              'common_first':lambda w:(not dictionary[w],w!=query,w),
              'exact_confusion_common':lambda w:(w!=query,not independent_priority(query,w),not dictionary[w],w)}
        row={**case,'candidate_count':len(candidate_set)}
        for method in METHODS:
            require(set(pred[method])==candidate_set,'Candidate sets differ across methods.')
            rank=pred[method].index(word)+1
            independently_counted=1+sum(keys[method](w)<keys[method](word) for w in candidate_set)
            require(rank==independently_counted,'Rank audit mismatch.')
            row[method+'_rank']=rank
        if case['condition']=='clean':require(row['exact_confusion_common_rank']==1,'Exact match displaced.')
        rows.append(row)
        details.append({'case_id':case['case_id'],'target':word,'query':query,
                        'rankings':{method:words[:10] for method,words in pred.items()}})
        if (index+1)%500==0:print(f'Validated {index+1}/{len(cases)} queries',flush=True)
    out.mkdir(parents=True,exist_ok=True)
    write_csv(out/'trials.csv',list(rows[0]),rows)
    (out/'candidates.jsonl').write_text(''.join(json.dumps(d,ensure_ascii=False)+'\n' for d in details),encoding='utf-8')
    summaries=[];comparisons=[]
    for arm in ['general','positive','stress']:
        arm_rows=[r for r in rows if r['arm']==arm]
        conditions=['all_errors',*sorted({r['condition'] for r in arm_rows})]
        for condition in conditions:
            selected=[r for r in arm_rows if (r['condition']!='clean' if condition=='all_errors' else r['condition']==condition)]
            subsets={'all':selected,'valid':[r for r in selected if r['query_in_lexicon']=='1'],
                     'non_word':[r for r in selected if r['query_in_lexicon']=='0'],
                     'false_priority':[r for r in selected if int(r['false_priority_count'])>0 and not int(r['gold_priority'])],
                     'gold_priority':[r for r in selected if int(r['gold_priority'])]}
            for subset,records in subsets.items():
                n=len(records)
                for method in METHODS:
                    summaries.append(dict(arm=arm,condition=condition,subset=subset,method=method,n=n,
                        top1_hits=sum(hit(r,method,1) for r in records),top3_hits=sum(hit(r,method,3) for r in records),
                        top1=f'{100*mean(hit(r,method,1) for r in records):.6f}' if n else '',
                        top3=f'{100*mean(hit(r,method,3) for r in records):.6f}' if n else ''))
                record=dict(arm=arm,condition=condition,subset=subset,n=n,
                            rank_improved=sum(r['exact_confusion_common_rank']<r['exact_first_rank'] for r in records),
                            rank_worsened=sum(r['exact_confusion_common_rank']>r['exact_first_rank'] for r in records),
                            rank_unchanged=sum(r['exact_confusion_common_rank']==r['exact_first_rank'] for r in records))
                for k in [1,3]:
                    changes=[hit(r,'exact_confusion_common',k)-hit(r,'exact_first',k) for r in records]
                    record[f'top{k}_gained']=sum(v>0 for v in changes);record[f'top{k}_lost']=sum(v<0 for v in changes)
                    record[f'top{k}_delta_pp']=f'{100*mean(changes):.6f}' if n else ''
                comparisons.append(record)
    # Stratified target-cluster bootstrap: keep all errors of a target together.
    ci=[]
    for arm_index,arm in enumerate(['general','positive','stress']):
        selected=[r for r in rows if r['arm']==arm and r['condition']!='clean']
        grouped=defaultdict(list)
        for r in selected:grouped[r['target_id']].append(r)
        for k in [1,3]:
            strata=defaultdict(list)
            for group in grouped.values():
                strata[group[0]['common'],group[0]['length_band']].append(mean(hit(r,'exact_confusion_common',k)-hit(r,'exact_first',k) for r in group))
            generator=random.Random(PLAN['bootstrap_seed']+10*arm_index+k);samples=[]
            for _ in range(PLAN['bootstrap_replicates']):
                total=sum(sum(generator.choices(values,k=len(values))) for _,values in sorted(strata.items()))
                samples.append(100*total/len(grouped))
            samples.sort();estimate=100*mean(mean(hit(r,'exact_confusion_common',k)-hit(r,'exact_first',k) for r in group) for group in grouped.values())
            ci.append(dict(arm=arm,metric=f'top{k}',n_targets=len(grouped),delta_pp=f'{estimate:.6f}',
                           ci95_low_pp=f'{samples[int(.025*len(samples))]:.6f}',ci95_high_pp=f'{samples[int(.975*len(samples))]:.6f}',
                           bootstrap_replicates=PLAN['bootstrap_replicates'],scope='conditional on synthetic protocol; not natural error prevalence'))
    write_csv(out/'summary.csv',list(summaries[0]),summaries)
    write_csv(out/'method_comparison.csv',list(comparisons[0]),comparisons)
    write_csv(out/'paired_bootstrap.csv',list(ci[0]),ci)
    save_json(out/'audit.json',dict(status='passed',targets=len(targets),queries=len(cases),
        target_disjoint_from_development=True,all_four_ranks_independently_checked=True,
        no_human_data=True,tex_pdf_generated=False,dataset_manifest_sha256=sha(dataset/'dataset_manifest.json'),
        frozen_source=manifest['frozen_source']))
    print('Completed data-only validation:',out,flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='action',required=True)
    p=sub.add_parser('prepare');p.add_argument('--workspace',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    p=sub.add_parser('evaluate');p.add_argument('--dataset',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    if args.action=='prepare':prepare(args.workspace,args.out)
    else:evaluate(args.dataset,args.out)
