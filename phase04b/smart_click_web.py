"""Private loopback-only Smart Click adapter. No generator or automatic approval."""
import argparse, html, io, json, secrets, tempfile, zipfile, base64
from pathlib import Path
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlsplit
from core.engine import Production, SHOTS, COMMON, MODEL, FLAT, ASPECTS, Stop, sha, canon
ROOT=Path(__file__).resolve().parent

def token(status): return sha(canon(status).encode())
def render(e,r,csrf):
 st=e.status(r); dna=json.loads(e.getrun(r)['dna']); esc=lambda x:html.escape(str(x),quote=True)
 def form(s,action,body):
  return f'<form method="post" action="/action"><input type="hidden" name="csrf" value="{csrf}"><input type="hidden" name="version" value="{token(st)}"><input type="hidden" name="shot" value="{s}"><input type="hidden" name="action" value="{action}">{body}</form>'
 out=['<!doctype html><html lang="id"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>MaddipStudio</title><style>body{font:16px system-ui;background:#f5f5f4;color:#202522;max-width:760px;margin:auto;padding:16px}section{background:white;border:1px solid #ddd;border-radius:12px;padding:16px;margin:16px 0}img{width:100%;max-width:300px;border-radius:8px}label{display:block;margin:12px 0}button,select,input{font:inherit;padding:8px;max-width:100%}button{background:#164e43;color:white;border:0;border-radius:8px;margin:8px 0}small{color:#555}progress{width:100%}</style><h1>MaddipStudio Smart Click</h1><p>Private prototype | '+esc(st['mode'])+' | QC visual manual</p>',f'<progress max="4" value="{sum(q["status"]=="APPROVED" for q in st["shots"])}"></progress>']
 for q in st['shots']:
  s=q['name'];out.append(f'<section><h2>{esc(s)}</h2><p>{esc(q["status"])} | percobaan {q["tries"]}/2 | revisi {q["cycle"]}/2</p>')
  for kind,c in [('Approved',q['approved']),('Candidate',q['current'] if q['status']=='REVIEW_REQUIRED' else None)]:
   if c:out.append(f'<p>{kind}</p><img src="/image?shot={s}&id={esc(c)}" alt="{kind}">')
  if q['status']=='REVIEW_REQUIRED':
   body=f'<input type="hidden" name="candidate" value="{esc(q["current"])}"><p>Technical PASS. Periksa visual secara manual.</p>'
   for k in COMMON+(FLAT if s=='flatlay' else MODEL)+(('unchanged_outside_revision_scope',) if q['cycle'] else ()):
    body+=f'<label>{esc(k)} <select name="check.{k}" required><option value="">Pilih</option><option value="yes">Lulus</option><option value="no">Gagal</option></select></label>'
   for i in dna['items']:
    for k,f in i['features'].items():
     body+=f'<label>{esc(i["name"])} / {esc(k)} <small>{esc(f["state"])}: {esc(f["value"])}</small><select required name="feature.{i["id"]}.{k}"><option value="">Pilih</option>'+''.join(f'<option>{v}</option>' for v in ('match','not_visible','mismatch','unknown_not_invented'))+'</select></label>'
   body+='<label>Reviewer <input name="reviewer" required maxlength="200"></label><label><input type="checkbox" name="confirm" value="yes" required> Saya telah memeriksa kandidat ini.</label><button>Simpan QC</button>'
   out.append(form(s,'review',body))
  if q['status'] in ('READY','REVISION_READY'):
   if st['mode']=='mock':out.append(form(s,'submit','<button>Buat fixture MOCK</button>'))
   else:out.append(form(s,'submit','<label>PNG individual 9:16 <input type="file" accept="image/png" required onchange="const f=this.files[0];if(f.size>25165824){this.value=\'\';alert(\'File terlalu besar\');return}const r=new FileReader();r.onload=()=>{this.form.elements.image.value=r.result.split(\',\')[1];this.form.querySelector(\'button\').disabled=false};r.readAsDataURL(f)"></label><input type="hidden" name="image"><button disabled>Import kandidat</button>'))
  if st['complete']:
   body=''.join(f'<label><input type="checkbox" name="aspect" value="{a}">{a}</label>' for a in ASPECTS if s!='flatlay' or a not in ('pose','expression'))+'<label>Alasan <input name="reason" required></label><button>Revisi foto ini</button>'
   out.append(form(s,'revise',body))
  if q['cycle'] and q['status'] in ('REVISION_READY','REVIEW_REQUIRED','STOP'):out.append(form(s,'rollback','<button>Rollback</button>'))
  out.append('</section>')
 if st['complete']:out.append(form('hero','export','<button>Ekspor 4 foto ZIP</button>'))
 out.append('<details><summary>Riwayat produksi</summary><pre>'+esc('\n'.join(str(tuple(x)) for x in e.db.execute('SELECT seq,shot,action FROM events WHERE run=? ORDER BY seq',(r,))))+'</pre></details>')
 return ''.join(out).encode()

def make_server(db,r,port=8765):
 csrf=secrets.token_hex(24)
 class Handler(BaseHTTPRequestHandler):
  def log_message(self,*args):pass
  def reply(self,code,data=b'',mime='text/html; charset=utf-8',headers=()):
   self.send_response(code);self.send_header('Content-Type',mime);self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('X-Frame-Options','DENY');self.send_header('Content-Length',str(len(data)))
   for k,v in headers:self.send_header(k,v)
   self.end_headers();self.wfile.write(data)
  def do_GET(self):
   e=Production(db,ROOT)
   try:
    u=urlsplit(self.path)
    if u.path=='/':self.reply(200,render(e,r,csrf))
    elif u.path=='/image':
     p=parse_qs(u.query);self.reply(200,e.candidate(r,p['shot'][0],p['id'][0])['bytes'],'image/png')
    else:self.reply(404,b'Not found')
   except (Stop,KeyError,ValueError):self.reply(400,b'Invalid request')
   finally:e.close()
  def do_POST(self):
   if self.path!='/action':return self.reply(404)
   e=Production(db,ROOT)
   try:
    n=int(self.headers.get('Content-Length','0'))
    if not 0<n<=100_000_000:raise Stop('request size')
    p=parse_qs(self.rfile.read(n).decode(),max_num_fields=200); get=lambda k:p.get(k,[''])[0]
    if not secrets.compare_digest(get('csrf'),csrf):return self.reply(403,b'Invalid token')
    st=e.status(r)
    if get('version')!=token(st):raise Stop('stale state; reload')
    s=get('shot');a=get('action');e.getshot(r,s)
    if a=='review':
     if get('confirm')!='yes':raise Stop('explicit confirmation required')
     checks={k[6:]:v[0]=='yes' for k,v in p.items() if k.startswith('check.') and v[0] in ('yes','no')};features={k[8:]:v[0] for k,v in p.items() if k.startswith('feature.')}
     e.review(r,s,get('candidate'),get('reviewer'),checks,features,mock=st['mode']=='mock')
    elif a=='submit':e.submit(r,s,None if st['mode']=='mock' else base64.b64decode(get('image'),validate=True))
    elif a=='revise':e.revise(r,s,p.get('aspect',[]),get('reason'))
    elif a=='rollback':e.rollback_revision(r,s)
    elif a=='export':
     with tempfile.TemporaryDirectory() as t:
      dest=Path(t)/'export';e.export(r,dest);b=io.BytesIO()
      with zipfile.ZipFile(b,'w',zipfile.ZIP_DEFLATED) as z:
       for f in dest.iterdir():z.write(f,f.name)
      return self.reply(200,b.getvalue(),'application/zip',[('Content-Disposition','attachment; filename="approved.zip"')])
    else:raise Stop('unknown action')
    self.reply(303,headers=[('Location','/')])
   except (Stop,ValueError,KeyError) as ex:self.reply(409,('<p>'+html.escape(str(ex))+'</p><a href="/">Kembali / reload</a>').encode())
   finally:e.close()
 return HTTPServer(('127.0.0.1',port),Handler)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--db',required=True);p.add_argument('--run',required=True);p.add_argument('--port',type=int,default=8765);a=p.parse_args();print('Private local UI: http://127.0.0.1:'+str(a.port));make_server(a.db,a.run,a.port).serve_forever()
