import json,random,argparse,pathlib,collections
P=pathlib.Path(__file__).parent
EXPECTED=dict(background=300,face=100,body=30,pose=150,expression=80,lighting=60,camera=50,photography=80,ootd=100,flatlay=50)
def validate(rows):
    assert collections.Counter(r['category'] for r in rows)==EXPECTED
    assert len({r['id'] for r in rows})==1000
    assert len({(r['category'],r['description'].casefold().strip()) for r in rows})==1000
    return {'count':len(rows),'categories':EXPECTED,'duplicate_ids':0,'duplicate_descriptions':0}
def select(rows,brief,history,seed):
    rng=random.Random(seed); used=set(history); words=set(brief.lower().replace(',',' ').split()); chosen=[]; families=set(); bases=collections.defaultdict(set)
    def pick(cat):
        pool=[r for r in rows if r['category']==cat and r['id'] not in used and r['base'] not in bases[cat] and (cat!='background' or r['family'] not in families)]
        if not pool: raise ValueError('Selection exhausted; review history explicitly')
        def score(r): return 2*len(words & set(r['description'].lower().split()))+rng.random()
        r=max(pool,key=score); used.add(r['id']); bases[cat].add(r['base']);
        if cat=='background': families.add(r['family'])
        return r
    identity={c:pick(c) for c in ['face','body','ootd']}
    for i in range(3): chosen.append({'frame':i+1,'identity':identity,'visuals':{c:pick(c) for c in ['background','pose','expression','lighting','camera','photography']},'format':'single vertical 9:16 photograph'})
    chosen.append({'frame':4,'visuals':{'flatlay':pick('flatlay'),'lighting':pick('lighting')},'format':'single vertical 9:16 flat lay','outfit':'match approved hero exactly'})
    return chosen
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--brief',default='modest street editorial');p.add_argument('--seed',type=int,default=42);p.add_argument('--history',default='');p.add_argument('--validate',action='store_true');a=p.parse_args();rows=json.loads((P/'library.json').read_text());report=validate(rows);print(json.dumps(report if a.validate else select(rows,a.brief,a.history.split(',') if a.history else [],a.seed),indent=2))
