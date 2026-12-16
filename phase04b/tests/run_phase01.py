"""Offline staging audit only. Baseline never written; outputs in temporary tree."""
from pathlib import Path
from collections import Counter
import hashlib, json, os, shutil, subprocess, sys, tempfile, importlib.util, zipfile, platform, importlib.metadata
import numpy as np
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]
B=ROOT/'baseline'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def snap():
    return {p.relative_to(B).as_posix():sha(p) for p in sorted(B.rglob('*')) if p.is_file()}
def check_baseline():assert snap()==json.loads((ROOT/'BASELINE_SHA256.json').read_text()),'baseline changed'
def load(p):return json.loads(p.read_text())
def imp(p):
    spec=importlib.util.spec_from_file_location(p.stem,p);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);return mod
def cmd(*args):
    return subprocess.run([sys.executable,*map(str,args)],capture_output=True,text=True,timeout=150,env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1'})
def image(p):return np.array(Image.open(p).convert('RGB'))
def check_pixels(orig,outdir):
    r=load(outdir/'report.json'); a=image(orig);b=image(outdir/'candidate.png')
    d=np.any(a!=b,axis=2);m=np.array(Image.open(outdir/'locked_mask.png'))>0;prot=np.array(Image.open(outdir/'protected_mask.png'))>0
    assert d.sum()==r['changed_pixels'] and not (d&~m).any() and not (d&prot).any()
    assert r['output_sha256']==sha(outdir/'candidate.png') and r['visual_user_approval'] is False
    return int(d.sum())
def main():
    sys.dont_write_bytecode=True
    check_baseline(); reports=[]; findings=[]
    def test(name,fn):
        try: reports.append({'test':name,'pass':True,'detail':fn()})
        except Exception as e: reports.append({'test':name,'pass':False,'detail':repr(e)})
        print(('PASS' if reports[-1]['pass'] else 'FAIL'),name,flush=True)
    with tempfile.TemporaryDirectory(prefix='maddip-phase01-') as t:
        t=Path(t);shutil.copytree(B,t/'b');b=t/'b'
        av=imp(b/'avl/select_visuals.py'); rows=load(b/'avl/library.json')
        def schema():
            assert len(rows)==1000
            assert all(set(r)=={'id','category','family','base','detail','description','tags','constraints'} and all(isinstance(r[k],str) and r[k].strip() for k in ('id','category','family','base','detail','description')) and all(isinstance(r[k],list) and all(isinstance(x,str) and x.strip() for x in r[k]) for k in ('tags','constraints')) for r in rows)
            assert len({r['description'].strip().casefold() for r in rows})==1000
            return av.validate(rows)
        test('AVL schema, count and exact duplicate check',schema)
        def select(seed=42,h=()):return av.select(rows,'urban olive streetwear',h,seed)
        def ids(z):return {r['id'] for f in z for r in list(f.get('identity',{}).values())+list(f['visuals'].values())}
        def selection():
            z=select();assert len(z)==4 and z==select()
            assert z[:3][0]['identity']==z[1]['identity']==z[2]['identity']
            assert len({f['visuals']['background']['family'] for f in z[:3]})==3 and 'identity' not in z[3]
            for c in ['pose','expression','lighting','camera','photography']:
                assert len({f['visuals'][c]['base'] for f in z[:3]})==3
            assert not ids(z)&ids(select(h=ids(z)))
            assert ids(z)!=ids(select(seed=453))
            return {'frames':4,'unique_ids':len(ids(z))}
        test('AVL deterministic seed, identity lock, diversity and history exclusion',selection)
        def exhausted():
            try: select(h=[r['id'] for r in rows if r['category']=='face'])
            except ValueError:return 'selection exhausted; explicit review'
            raise AssertionError('did not stop')
        test('AVL exhausted history fails closed',exhausted)
        for p in sorted((b/'archive').glob('*.zip')):
            test('archive integrity '+p.name,lambda p=p: 'OK' if zipfile.ZipFile(p).testzip() is None else (_ for _ in ()).throw(ValueError('bad zip')))
        def replay41():
            out=t/'out41';r=cmd(b/'ppce_4_1_experimental/run_ppce41.py','--output',out)
            assert r.returncode==0,r.stderr
            expected=b/'evidence/MaddipStudio_PPCE_4_1.png'
            assert np.array_equal(image(expected),image(out/expected.name))
            assert sha(expected)==load(b/'ppce_4_1_experimental/manifest.json')['approved_result_sha256']
            return {'approved_hash':sha(expected),'replay_file_identical':sha(out/expected.name)==sha(expected)}
        test('PPCE 4.1 approved Hero replay',replay41)
        def negative41():
            r=cmd(b/'ppce_4_1_experimental/run_ppce41.py','--hero',b/'ppce50g/fixtures/alternative_original.png','--output',t/'bad41')
            assert r.returncode!=0 and 'Input differs' in r.stderr and not (t/'bad41').exists()
            return r.stderr.strip()
        test('PPCE 4.1 rejects wrong input',negative41)
        def replay50():
            r=cmd(b/'ppce50g/test_engine.py');assert r.returncode==0,r.stdout+r.stderr
            summary=load(b/'ppce50g/outputs/test_summary.json');assert len(summary)==17 and all(x['passed'] for x in summary)
            results={}
            for case in ('hero','alternative'):
                c=load(b/'ppce50g/cases'/f'{case}.json');out=b/'ppce50g/outputs'/case
                results[case]=check_pixels(b/'ppce50g'/c['target'],out)
                assert np.array_equal(image(out/'candidate.png'),image(B/'ppce50g/outputs'/case/'candidate.png'))
            return {'suite':summary,'replay_changed_pixels':results}
        test('PPCE 5.0-G 17-case suite + approved candidate comparison',replay50)
        for case in ('hero','editorial','alternative'):
            def replay(case=case):
                cpath=b/'ppce50g_reg03/cases'/f'{case}.json';out=t/f'reg03-{case}'
                r=cmd(b/'ppce50g/engine.py',cpath,'--out',out)
                if case=='hero':
                    assert r.returncode==2 and 'STOP:' in r.stdout and not out.exists(),r.stdout+r.stderr
                    return r.stdout.strip()
                assert r.returncode==0,r.stdout+r.stderr
                n=check_pixels(b/'ppce50g_reg03'/load(cpath)['target'],out)
                assert np.array_equal(image(out/'candidate.png'),image(B/'ppce50g_reg03/outputs'/case/'candidate.png'))
                return {'changed_pixels':n,'outside_mask':0,'protected':0,'status':'REVIEW_REQUIRED'}
            test('Test03 replay '+case,replay)
        # Probe gaps without changing existing modules.
        case=b/'ppce50g/cases/hero.json';out=t/'collision'
        r1=cmd(b/'ppce50g/engine.py',case,'--out',out)
        if r1.returncode==0:
            (out/'report.json').write_text('SENTINEL');r2=cmd(b/'ppce50g/engine.py',case,'--out',out)
            findings.append({'probe':'output collision','observed':'existing report overwritten' if r2.returncode==0 and (out/'report.json').read_text()!='SENTINEL' else 'not reproduced','severity':'high'})
        broken=b/'ppce50g/cases/malformed.json';broken.write_text('{')
        r=cmd(b/'ppce50g/engine.py',broken,'--out',t/'malformed')
        findings.append({'probe':'malformed JSON','exit':r.returncode,'traceback':'Traceback' in r.stderr,'severity':'medium'})
        missing=b/'ppce50g/cases/missing.json';missing.write_text('{}')
        r=cmd(b/'ppce50g/engine.py',missing,'--out',t/'missing')
        findings.append({'probe':'missing fields','exit':r.returncode,'traceback':'Traceback' in r.stderr,'severity':'medium'})
    test('baseline SHA256 unchanged',check_baseline)
    n=sum(x['pass'] for x in reports)
    env={'python':platform.python_version(),'platform':platform.platform(),'packages':{x:importlib.metadata.version(x) for x in ['numpy','scipy','Pillow']},'opencv_backend':'native C API (cv2 not installed in test host)'}
    report={'passed':n,'total':len(reports),'checks':reports,'technical_gap_probes':findings,'environment':env,'paid_api_calls':0,'gpu_required':False,'visual_approval':'external only'}
    path=ROOT/'audit/phase01_replay_new.json';path.parent.mkdir(exist_ok=True);path.write_text(json.dumps(report,indent=2)+'\n')
    print(f'{n}/{len(reports)} audit groups passed; report: {path}',flush=True)
    return 0 if n==len(reports) else 1
if __name__=='__main__':sys.exit(main())
