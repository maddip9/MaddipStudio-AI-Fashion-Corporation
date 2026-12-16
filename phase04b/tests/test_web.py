import unittest, tempfile, threading, http.client, re, json, io, zipfile, sqlite3, sys
from pathlib import Path
from urllib.parse import urlencode
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from smart_click_web import make_server,token
from core.engine import Production,SHOTS,mock_review,verify_baseline
from test_core import manifest,png
class Web(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.db=Path(self.tmp.name)/'test.sqlite';e=Production(self.db,ROOT);self.d=manifest();self.r=e.new_run(self.d,{'ref1':png(64,64)});e.close();self.start()
 def start(self):
  self.server=make_server(self.db,self.r,0);self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
 def stop(self):self.server.shutdown();self.server.server_close();self.thread.join()
 def tearDown(self):self.stop();self.tmp.cleanup()
 def request(self,method,path='/',data=None):
  c=http.client.HTTPConnection('127.0.0.1',self.server.server_port);c.request(method,path,urlencode(data,doseq=True) if data else None);r=c.getresponse();out=r.status,r.read();c.close();return out
 def state(self):
  e=Production(self.db,ROOT);s=e.status(self.r);e.close();return s
 def fields(self,s,a):
  code,b=self.request('GET');self.assertEqual(code,200);return {'csrf':re.search(rb'name="csrf" value="([^"]+)"',b).group(1).decode(),'version':token(self.state()),'shot':s,'action':a}
 def post(self,s,a,**kw):return self.request('POST','/action',dict(self.fields(s,a),**kw))
 def review(self,s,revision=False):
  q=next(x for x in self.state()['shots'] if x['name']==s);a,b=mock_review(self.d,s,revision);return self.fields(s,'review')|{'candidate':q['current'],'reviewer':'MOCK test','confirm':'yes'}|{'check.'+k:'yes' for k in a}|{'feature.'+k:v for k,v in b.items()}
 def complete(self):
  for s in SHOTS:
   self.assertEqual(self.post(s,'submit')[0],303);self.assertEqual(self.request('POST','/action',self.review(s))[0],303)
 def test_flow_export(self):
  self.complete();code,b=self.post('hero','export');self.assertEqual(code,200)
  with zipfile.ZipFile(io.BytesIO(b)) as z:self.assertEqual(set(z.namelist()),{s+'.png' for s in SHOTS}|{'manifest.json'});self.assertTrue(json.loads(z.read('manifest.json'))['mock_only'])
 def test_stale_and_double(self):
  p=self.fields('hero','submit');self.assertEqual(self.request('POST','/action',p)[0],303);self.assertEqual(self.request('POST','/action',p)[0],409);p=self.review('hero');self.assertEqual(self.request('POST','/action',p)[0],303);self.assertEqual(self.request('POST','/action',p)[0],409)
 def test_order_and_export_gate(self):
  for s,a in [('editorial','submit'),('hero','export'),('fifth','submit')]:self.assertEqual(self.post(s,a)[0],409)
 def test_review_incomplete(self):
  self.post('hero','submit');p=self.review('hero');p.pop('confirm');self.assertEqual(self.request('POST','/action',p)[0],409);p=self.review('hero');p.pop('check.no_grid');self.assertEqual(self.request('POST','/action',p)[0],409)
 def test_revision_rollback(self):
  self.complete();old=[q['approved'] for q in self.state()['shots']];self.assertEqual(self.post('flatlay','revise',aspect=['pose'],reason='test')[0],409);self.assertEqual(self.post('alternative','revise',aspect=['branding'],reason='test')[0],303);self.assertEqual(self.post('hero','export')[0],409);self.assertEqual(self.post('alternative','submit')[0],303);self.assertEqual(self.post('alternative','rollback')[0],303);self.assertEqual(old,[q['approved'] for q in self.state()['shots']])
 def test_restart(self):
  self.post('hero','submit');old=self.state();self.stop();self.start();self.assertEqual(old,self.state());self.assertEqual(self.request('POST','/action',self.review('hero'))[0],303)
 def test_csrf(self):
  p=self.fields('hero','submit');p['csrf']='wrong';self.assertEqual(self.request('POST','/action',p)[0],403)
 def test_baseline(self):self.assertEqual(verify_baseline(ROOT),107)
if __name__=='__main__':unittest.main()
