"""Controlled Japanese reading retrieval benchmark. Python 3.11+, stdlib only."""
import argparse, collections, csv, hashlib, json, pathlib, random, re, tarfile, unicodedata, urllib.request
VERSION='3.6.2+20261201004531'
URL=f'https://github.com/scriptin/jmdict-simplified/releases/download/{VERSION.replace("+","%2B")}/jmdict-eng-{VERSION}.json.tgz'
SHA='7cfd77275c340adce8bd71041a6f5d36a3f27c8b459f7a650c8f74b87ce0c5c1'
SEEDS=(1701, 1702, 1703)
PER_CELL=200
BANDS=('2–3', '4–5', '6–8')
METHODS=('exact', 'distance_lexical', 'exact_first', 'common_first')
OPS=('clean','substitution','deletion','insertion','transpose')
KANA=re.compile(r'[ぁ-ゖー]+')
TRANS=str.maketrans({k:k-96 for k in range(0x30A1,0x30F7)})
def normalize(t):
    return unicodedata.normalize('NFKC',t).translate(TRANS)
def length_band(n):
    return BANDS[0] if n<=3 else BANDS[1] if n<=5 else BANDS[2]
def get_data(path):
    if not path.exists():
        path.parent.mkdir(parents=True,exist_ok=True)
        with urllib.request.urlopen(URL,timeout=90) as f: blob=f.read()
        if hashlib.sha256(blob).hexdigest()!=SHA: raise ValueError("Input SHA-256 mismatch")
        path.write_bytes(blob)
    if hashlib.sha256(path.read_bytes()).hexdigest()!=SHA: raise ValueError("Input SHA-256 mismatch")
    out={}
    with tarfile.open(path,'r:gz') as tf:
        mem=next(x for x in tf if x.isfile() and x.name.endswith('.json'))
        src=json.load(tf.extractfile(mem))
    for w in src['words']:
        for k in w['kana']:
            s=normalize(k['text'])
            if KANA.fullmatch(s):
                out[s]=out.get(s,False) or k['common']
    return out,len(src['words'])
def editset(s, alphabet, dictionary):
    out=set()
    for i,x in enumerate(s):
        a,b=s[:i],s[i+1:]
        v=a+b
        if v in dictionary: out.add(v)
        if i+1<len(s) and x!=s[i+1]:
            v=a+s[i+1]+x+s[i+2:]
            if v in dictionary: out.add(v)
        out.update(v for c in alphabet if c!=x and (v:=a+c+b) in dictionary)
    for i in range(len(s)+1):
        a,b=s[:i],s[i:]
        out.update(v for c in alphabet if (v:=a+c+b) in dictionary)
    out.discard(s)
    return out
def perturb(s,op,rng,alphabet):
    if op=='clean': return s
    if op=='insertion':
        i=rng.randrange(len(s)+1)
        return s[:i]+rng.choice(alphabet)+s[i:]
    if op=='transpose':
        i=rng.choice([i for i in range(len(s)-1) if s[i]!=s[i+1]])
        return s[:i]+s[i+1]+s[i]+s[i+2:]
    i=rng.randrange(len(s))
    if op=='deletion': return s[:i]+s[i+1:]
    return s[:i]+rng.choice(alphabet.replace(s[i],''))+s[i+1:]
def load_settings(path=None, seeds=None, per_cell=None):
    settings=json.loads(path.read_text(encoding='utf-8-sig')) if path and path.exists() else {}
    if path and not path.exists(): raise ValueError(f'Configuration not found: {path}')
    seeds=seeds if seeds is not None else settings.get('seeds',list(SEEDS))
    per_cell=per_cell if per_cell is not None else settings.get('per_cell',PER_CELL)
    if not isinstance(seeds,list) or not seeds or any(type(s) is not int for s in seeds) or len(set(seeds))!=len(seeds):
        raise ValueError('seeds must be a nonempty list of distinct integers')
    if type(per_cell) is not int or per_cell<1: raise ValueError('per_cell must be a positive integer')
    unknown=set(settings)-{'seeds','per_cell'}
    if unknown: raise ValueError(f'Unknown configuration fields: {sorted(unknown)}')
    return seeds,per_cell

def run(path,outdir,seeds=SEEDS,per_cell=PER_CELL):
    print('Loading and verifying dictionary ...',flush=True)
    d,nentries=get_data(path)
    alphabet=''.join(sorted(set(''.join(d))))
    pools=collections.defaultdict(list)
    for s in sorted(d):
        if 2<=len(s)<=8 and len(set(s))>1: pools[d[s],length_band(len(s))].append(s)
    for key,pool in pools.items():
        if per_cell>len(pool): raise ValueError(f'per_cell={per_cell} exceeds available readings in {key}: {len(pool)}')
    outdir.mkdir(parents=True,exist_ok=True)
    buckets=collections.defaultdict(lambda: [0,0,0,0])
    included=collections.Counter()
    fields=['seed','common','length','operation','target','query','query_in_lexicon','candidates']+list(METHODS)
    with (outdir/'trials.csv').open('w',encoding='utf-8',newline='') as f:
        wr=csv.writer(f); wr.writerow(fields)
        for seed in seeds:
            print(f'Running seed {seed}, {per_cell} readings per stratum ...',flush=True)
            rng=random.Random(seed)
            for (common,length),pool in sorted(pools.items()):
                selected=rng.sample(pool,per_cell)
                for s in selected:
                    included[s]+=1
                    for op in OPS:
                        q=perturb(s,op,rng,alphabet)
                        present=q in d
                        assert (q==s)==(op=='clean')
                        edit=editset(q,alphabet,d)
                        if op!='clean': assert s in edit
                        c=edit | ({q} if present else set())
                        ranks=[]
                        ranked=[
                            [q] if present else [],
                            sorted(c,key=lambda x:(x!=q,x)),
                            sorted(c,key=lambda x:(x!=q,not d[x],x)),
                            sorted(c,key=lambda x:(not d[x],x!=q,x))]
                        for method, pred in zip(METHODS,ranked):
                            rank=1+pred.index(s) if s in pred else 0
                            ranks.append(rank)
                            slices=['all',op]
                            if op!='clean':
                                slices+=['typo','typo:len='+length,'typo:'+('common' if common else 'other'),
                                         'typo:real_word' if present else 'typo:non_word']
                            for sl in slices:
                                agg=buckets[sl,method]
                                agg[0]+=1; agg[1]+=rank==1; agg[2]+=0<rank<=3; agg[3]+=bool(rank)
                        wr.writerow([seed,int(common),length,op,s,q,int(present),len(c),*ranks])
    for sl in ['typo:real_word','typo:non_word']:
        for method in METHODS: buckets[sl,method]
    with (outdir/'summary.csv').open('w',encoding='utf-8',newline='') as f:
        w=csv.writer(f);w.writerow(['slice','method','n','top1','top3','candidate_recall'])
        for (sl,met),(n,a,b,c) in sorted(buckets.items()):
            w.writerow([sl,met,n,*[f'{100*x/n:.4f}' if n else '0.0000' for x in (a,b,c)]])
    manifest=dict(entries=nentries, readings=len(d), common_readings=sum(d.values()), alphabet_size=len(alphabet),
       seeds=seeds, per_cell=per_cell, unique_test_readings=len(included), reading_seed_pairs=sum(included.values()),
       pools={str(k):len(v) for k,v in pools.items()}, data_sha256=SHA, data_url=URL)
    (outdir/'manifest.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    print(f'Completed {sum(included.values())*5:,} queries. Output: {outdir}',flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data',type=pathlib.Path,default=pathlib.Path('data/jmdict.tgz'))
    p.add_argument('--out',type=pathlib.Path,default=pathlib.Path('results'))
    p.add_argument('--config',type=pathlib.Path,help='JSON settings file (default: config.json next to this script, if present)')
    p.add_argument('--seeds',help='Comma-separated integer seeds; overrides config.json')
    p.add_argument('--per-cell',type=int,help='Readings sampled per stratum; overrides config.json')
    a=p.parse_args()
    config=a.config or pathlib.Path(__file__).resolve().with_name('config.json')
    if not a.config and not config.exists(): config=None
    try:
        seeds,per_cell=load_settings(config,[int(s.strip()) for s in a.seeds.split(',')] if a.seeds is not None else None,a.per_cell)
        run(a.data,a.out,seeds,per_cell)
    except (ValueError,json.JSONDecodeError) as error:
        p.exit(2,str(error)+'\n')
