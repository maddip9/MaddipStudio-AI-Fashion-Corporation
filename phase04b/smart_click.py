"""Private local mobile UI; run with streamlit run smart_click.py."""
from pathlib import Path
import json, tempfile, zipfile, io
import streamlit as st
from core.engine import Production, SHOTS, COMMON, MODEL, FLAT, ASPECTS, Stop
ROOT=Path(__file__).resolve().parent
st.set_page_config(page_title='MaddipStudio Smart Click',layout='centered')
st.title('MaddipStudio | Smart Click')
st.caption('Phase 04 experimental - manual import, human QC')
e=Production(ROOT/'recovery/production.sqlite',ROOT)
try:
 r=json.loads((ROOT/'recovery/run.json').read_text())['run']; status=e.status(r); dna=json.loads(e.getrun(r)['dna'])
 st.progress(sum(q['status']=='APPROVED' for q in status['shots'])/4)
 for q in status['shots']:
  s=q['name']; st.subheader(s.title()); st.write(q['status'])
  if q['approved']: st.image(e.candidate(r,s,q['approved'])['bytes'],caption='Approved version')
  if q['status']=='REVIEW_REQUIRED':
   cid=q['current']; st.image(e.candidate(r,s,cid)['bytes'],caption='Candidate - technical gate passed')
   with st.form('review'+cid):
    checks={k:st.checkbox(k,key=cid+k) for k in COMMON+(FLAT if s=='flatlay' else MODEL)+(('unchanged_outside_revision_scope',) if q['cycle'] else ())}
    features={}
    for item in dna['items']:
     for k,f in item['features'].items():
      key=item['id']+'.'+k; st.caption(key+' | '+str(f['value']))
      features[key]=st.selectbox(key,['unreviewed','match','not_visible','mismatch','unknown_not_invented'],key=cid+key)
    reviewer=st.text_input('Reviewer'); confirm=st.checkbox('I confirm this visual review')
    if st.form_submit_button('Submit QC'):
     if confirm and 'unreviewed' not in features.values(): e.review(r,s,cid,reviewer,checks,features,mock=status['mode']=='mock');st.rerun()
     else: st.warning('Complete review first')
  if q['status'] in ('READY','REVISION_READY'):
   f=st.file_uploader('Import exact 9:16 RGB PNG',type=['png'],key=s+str(q['cycle']))
   if st.button('Import candidate',key='import'+s,disabled=f is None): e.submit(r,s,f.getvalue());st.rerun()
  if status['complete']:
   with st.form('rev'+s):
    aspects=st.multiselect('Revision aspects',[a for a in ASPECTS if s!='flatlay' or a not in ('pose','expression')]);reason=st.text_input('Reason')
    if st.form_submit_button('Request revision'): e.revise(r,s,aspects,reason);st.rerun()
  if q['cycle'] and q['status'] in ('REVISION_READY','REVIEW_REQUIRED','STOP'):
   if st.button('Rollback',key='rollback'+s):e.rollback_revision(r,s);st.rerun()
 if status['complete'] and st.button('Prepare approved ZIP'):
  with tempfile.TemporaryDirectory() as t:
   dest=Path(t)/'export';e.export(r,dest);b=io.BytesIO()
   with zipfile.ZipFile(b,'w',zipfile.ZIP_DEFLATED) as z:
    for p in dest.iterdir():z.write(p,p.name)
   st.session_state['export']=b.getvalue()
 if status['complete'] and 'export' in st.session_state:st.download_button('Download prepared ZIP',st.session_state['export'],'approved.zip')
except Stop as exc:st.error(str(exc))
finally:e.close()
