from pathlib import Path
import copy, json, tempfile
import numpy as np
from engine import GateError, choose_geometry, project, run, pixel_guard, read_rgb, sha_array
ROOT=Path(__file__).resolve().parent
base=json.loads((ROOT/'cases/hero.json').read_text())
results=[]
def test(name,fn,expected_stop=False):
    try:
        fn()
        assert not expected_stop,'expected STOP'
        results.append(dict(test=name,passed=True,expected='STOP' if expected_stop else 'PASS'))
    except GateError as e:
        results.append(dict(test=name,passed=expected_stop,expected='STOP' if expected_stop else 'PASS',actual=str(e)))
    except Exception as e:results.append(dict(test=name,passed=False,error=repr(e)))
def synthetic(M,expected):
    s=np.array([[10,10],[100,10],[100,100],[10,100],[60,30],[30,60]],float)
    check=np.array([[45,45],[75,75],[30,80]],float);region=np.array([[20,20],[30,20],[30,30],[20,30]],float)
    model,R,c=choose_geometry((s,project(M,s)),(check,project(M,check)),.01,region)
    assert model==expected,(model,expected)
    assert np.max(np.abs(project(R,check)-project(M,check)))<1e-6
test('synthetic similarity',lambda:synthetic(np.array([[.8,-.2,9],[.2,.8,4],[0,0,1]]),'similarity'))
test('synthetic affine',lambda:synthetic(np.array([[.8,.24,9],[-.1,1.1,4],[0,0,1]]),'affine'))
test('synthetic projective',lambda:synthetic(np.array([[.8,.24,9],[-.1,1.1,4],[.002,.001,1]]),'homography'))
def real(shot):
    c=json.loads((ROOT/f'cases/{shot}.json').read_text())
    out=ROOT/f'outputs/{shot}'
    r=run(c,ROOT,out)
    orig=read_rgb(ROOT/c['target']);after=read_rgb(out/'candidate.png')
    from PIL import Image
    m=np.array(Image.open(out/'locked_mask.png'))>0;p=np.array(Image.open(out/'protected_mask.png'))>0
    assert sha_array(m)==r['frozen_mask_sha256']
    assert sha_array(p)==r['protected_mask_sha256']
    assert pixel_guard(orig,after,m,p)==r['changed_pixels']
    assert r['visual_user_approval'] is False
test('real Hero',lambda:real('hero'))
test('real Alternative',lambda:real('alternative'))
def bad(changes):
    c=copy.deepcopy(base);changes(c)
    with tempfile.TemporaryDirectory() as p:
        run(c,ROOT,Path(p))
test('wrong product/source provenance',lambda:bad(lambda c:c.update(source_sha256='bad')),True)
test('wrong side',lambda:bad(lambda c:c.update(target_side='medial')),True)
test('occluded brand',lambda:bad(lambda c:c.update(occluded=True)),True)
test('source quality not verified',lambda:bad(lambda c:c.update(source_quality_reviewed=False)),True)
test('product structure not verified',lambda:bad(lambda c:c.update(structure_reviewed=False)),True)
test('unconfirmed semantic anchor',lambda:bad(lambda c:c['anchors'][0].update(target_semantic='stripe2_upper_heel_edge')),True)
test('nonplanar fold',lambda:bad(lambda c:c.update(surface='folded')),True)
test('inconsistent independent check',lambda:bad(lambda c:c['anchors'][-1].update(target=[570,1391])),True)
test('protected overlap',lambda:bad(lambda c:c['protected_polygons'].append(c['old_brand_polygon'])),True)
test('attempt limit',lambda:bad(lambda c:c.update(attempt=3)),True)
test('insufficient anchor spread',lambda:bad(lambda c:c['anchors'][1].update(source=[299,745])),True)
def illegal_pixel():
    a=np.zeros((10,10,3),np.uint8);b=a.copy();b[0,0]=1
    m=np.zeros((10,10),bool);m[2:5,2:5]=True
    pixel_guard(a,b,m,np.zeros_like(m))
test('outside-mask pixel tamper',illegal_pixel,True)
p=ROOT/'outputs'/'test_summary.json';p.write_text(json.dumps(results,indent=2)+'\n')
for r in results:print(('PASS' if r['passed'] else 'FAIL'),r['test'],r.get('actual',r.get('error','')))
assert all(r['passed'] for r in results), 'test failures'
print('all tests:',len(results))
