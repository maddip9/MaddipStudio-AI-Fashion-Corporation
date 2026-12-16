"""PPCE 5.0-G: guided local branding transfer, CPU prototype; no generative AI."""
from pathlib import Path
import argparse, ctypes as C, hashlib, json, time
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import map_coordinates, convolve, binary_dilation, label, gaussian_filter

class GateError(ValueError): pass
def gate(ok, message):
    if not ok: raise GateError(message)
def sha_bytes(b): return hashlib.sha256(b).hexdigest()
def sha_file(p): return sha_bytes(Path(p).read_bytes())
def sha_array(a): return sha_bytes(np.ascontiguousarray(a).tobytes())
def read_rgb(p): return np.array(Image.open(p).convert('RGB'))
try:
    import cv2
except ImportError:
    cv2=None
def area_resize(a,h,w):
    a=np.ascontiguousarray(a,np.float32)
    if cv2 is not None: return cv2.resize(a,(w,h),interpolation=cv2.INTER_AREA)
    core=C.CDLL('libopencv_core.so.410');proc=C.CDLL('libopencv_imgproc.so.410')
    core.cvCreateMatHeader.argtypes=[C.c_int,C.c_int,C.c_int];core.cvCreateMatHeader.restype=C.c_void_p
    core.cvSetData.argtypes=[C.c_void_p,C.c_void_p,C.c_int];core.cvSetData.restype=None
    core.cvReleaseMat.argtypes=[C.POINTER(C.c_void_p)];core.cvReleaseMat.restype=None
    proc.cvResize.argtypes=[C.c_void_p,C.c_void_p,C.c_int];proc.cvResize.restype=None
    b=np.zeros((h,w,a.shape[2]),np.float32);typ=5+((a.shape[2]-1)<<3)
    m1=C.c_void_p(core.cvCreateMatHeader(a.shape[0],a.shape[1],typ));m2=C.c_void_p(core.cvCreateMatHeader(h,w,typ))
    try:
        core.cvSetData(m1,C.c_void_p(a.ctypes.data),a.strides[0]);core.cvSetData(m2,C.c_void_p(b.ctypes.data),b.strides[0]);proc.cvResize(m1,m2,3)
    finally: core.cvReleaseMat(C.byref(m1));core.cvReleaseMat(C.byref(m2))
    return b
def polygon(shape,pts):
    m=Image.new('L',(shape[1],shape[0]));ImageDraw.Draw(m).polygon([tuple(p) for p in pts],fill=255);return np.array(m)>0
def project(M,p):
    p=np.asarray(p,float);a=np.c_[p,np.ones(len(p))]@M.T
    gate(np.all(np.abs(a[:,2])>1e-8),'geometry singular at point')
    return a[:,:2]/a[:,2:]
def similarity(s,t):
    X=[];y=[]
    for (x,z),(u,v) in zip(s,t):
        X.extend([[x,-z,1,0],[z,x,0,1]]);y.extend([u,v])
    a,b,c,d=np.linalg.lstsq(X,y,rcond=None)[0]
    return np.array([[a,-b,c],[b,a,d],[0,0,1.]])
def affine(s,t):
    P=np.c_[s,np.ones(len(s))];gate(np.linalg.matrix_rank(P)==3,'collinear fit anchors')
    return np.vstack([np.linalg.lstsq(P,t,rcond=None)[0].T,[0,0,1]])
def homography(s,t):
    # normalized DLT; only considered after redundant correspondences.
    def norm(p):
        c=p.mean(axis=0);scale=np.sqrt(2)/np.sqrt(((p-c)**2).sum(axis=1)).mean()
        M=np.array([[scale,0,-scale*c[0]],[0,scale,-scale*c[1]],[0,0,1.]])
        return project(M,p),M
    s1,S=norm(s);t1,T=norm(t);A=[]
    for (x,y),(u,v) in zip(s1,t1):
        A.extend([[-x,-y,-1,0,0,0,u*x,u*y,u],[0,0,0,-x,-y,-1,v*x,v*y,v]])
    A=np.array(A);gate(np.linalg.matrix_rank(A)>=8,'degenerate perspective anchors')
    _,_,vh=np.linalg.svd(A);M=np.linalg.inv(T)@vh[-1].reshape(3,3)@S
    gate(abs(M[2,2])>1e-12,'invalid perspective');return M/M[2,2]
def choose_geometry(fit,check,limit,region):
    s,t=fit;cs,ct=check
    gate(len(s)>=3 and len(cs)>=1,'insufficient fit or independent check anchors')
    centered=s-s.mean(0); sv=np.linalg.svd(centered,compute_uv=False)
    gate(sv[0]>5 and sv[1]/sv[0]>.08,'poor anchor coverage / collinear')
    # Avoid far extrapolation from the fit landmark envelope.
    ctr=s.mean(0); span=max(np.ptp(s,axis=0))
    gate(np.max(np.linalg.norm(region-ctr,axis=1))<1.35*span,'brand too far outside landmark coverage')
    candidates=[];accepted=[]
    for name,fun in [('similarity',similarity),('affine',affine),('homography',homography)]:
        if name=='homography' and len(s)<6: continue
        try:
            M=fun(s,t)
            p=project(M,region);center=region.mean(0)
            jac=(project(M,[center+[1,0],center+[0,1]])-project(M,[center])[0]).T
            d=np.linalg.det(jac);ss=np.linalg.svd(jac,compute_uv=False)
            gate(d>0 and .03<=ss[-1]<=ss[0]<=5 and ss[0]/ss[-1]<4,'reflected/implausible geometry')
            # Require stable local orientation throughout branding region.
            for q in region:
                j=(project(M,[q+[1,0],q+[0,1]])-project(M,[q])[0]).T
                gate(np.linalg.det(j)>0,'local fold/flip')
            fe=np.linalg.norm(project(M,s)-t,axis=1);ce=np.linalg.norm(project(M,cs)-ct,axis=1)
            ok=float(np.max(fe))<=limit and float(np.max(ce))<=limit and float(np.median(ce))<=limit*.75
            candidates.append(dict(model=name,fit_max_px=float(fe.max()),check_median_px=float(np.median(ce)),check_max_px=float(ce.max()),accepted=bool(ok)))
            if ok:accepted.append((name,M))
        except (GateError,np.linalg.LinAlgError) as e:candidates.append(dict(model=name,accepted=False,reason=str(e)))
    gate(bool(accepted),'no transform satisfies independent check tolerance')
    return *accepted[0],candidates
def proposals(im,roi):
    # Optional local color-region candidates; not semantic identification.
    x0,y0,x1,y1=roi; a=im[y0:y1,x0:x1].astype(float)
    m=(a[:,:,0]-a[:,:,1]>50)&(a[:,:,2]-a[:,:,1]>25)&(a[:,:,0]>90)
    lab,n=label(m); result=[]
    for i in range(1,n+1):
        yy,xx=np.where(lab==i)
        if len(xx)>=10:
            result.append(dict(id=f'color-{i}',bbox=[int(xx.min()+x0),int(yy.min()+y0),int(xx.max()+x0+1),int(yy.max()+y0+1)],pixel_count=len(xx),semantic='unverified'))
    return sorted(result,key=lambda r:-r['pixel_count'])[:12]
def harmonic_fill(a,m):
    x=a.astype(np.float32).copy()
    if not m.any():return x
    x[m]=np.median(x[~m],axis=0)
    k=np.array([[0,1,0],[1,0,1],[0,1,0]],np.float32)/4
    for _ in range(500):
        for c in range(3):
            v=convolve(x[:,:,c],k,mode='nearest');x[:,:,c][m]=v[m]
    return x
def validate_manifest(c,src,tgt):
    gate(c.get('product_id') and c.get('shot_id') and c.get('region_id'),'missing identity')
    gate(c['source_sha256']==sha_file(src) and c['target_sha256']==sha_file(tgt),'provenance mismatch')
    for k in ('structure_reviewed','side_reviewed','source_quality_reviewed','visibility_reviewed','anchor_reviewed'):
        gate(c.get(k) is True,'guided review missing: '+k)
    gate(c['source_side']==c['target_side'],'different product side')
    gate(c['surface']=='local_planar','nonplanar surface: guided review / stop')
    gate(not c.get('occluded',False),'occluded branding')
    gate(1<=c.get('attempt',1)<=2,'retry limit; return to original')
    pairs=c['anchors'];ids=[p['id'] for p in pairs]
    gate(len(set(ids))==len(ids),'duplicate anchor IDs')
    gate(all(p['source_semantic']==p['target_semantic']==p['id'] for p in pairs),'semantic mismatch')
    gate(all(p['visible'] for p in pairs),'anchor hidden')
    gate(all(p['role'] in ('fit','check') for p in pairs),'bad role')
    gate(len({tuple(p['source']) for p in pairs})==len(pairs) and len({tuple(p['target']) for p in pairs})==len(pairs),'duplicate coordinates')
def golden_matte(rgb,c,sx,sy):
    # Source-only matte with editable guided color profile; no text re-render.
    r,g,b=rgb.transpose(2,0,1);p=c['matte']
    a=np.clip((r-p['red_floor'])/p['red_range'],0,1)*np.clip((r-g+p['warm_offset'])/p['warm_range'],0,1)
    dx=sx-p['origin'][0]; dy=sy-p['origin'][1]
    theta=np.deg2rad(p['angle_deg']);u=dx*np.cos(theta)+dy*np.sin(theta);v=-dx*np.sin(theta)+dy*np.cos(theta)
    u0,u1,v0,v1=p['bounds'];a*=np.clip((u-u0)/2,0,1)*np.clip((u1-u)/2,0,1)*np.clip((v-v0)/2,0,1)*np.clip((v1-v)/2,0,1)
    return np.clip((a-.045)/.82,0,1)
def pixel_guard(original,out,frozen,protected):
    diff=np.any(original!=out,axis=2)
    gate(not np.any(diff&~frozen),'PIXEL LOCK: changed outside prelocked mask')
    gate(not np.any(diff&protected),'PROTECTED FEATURE changed')
    return int(diff.sum())
def run(c,root,outdir):
    start=time.perf_counter();srcp=root/c['source'];tgtp=root/c['target']
    validate_manifest(c,srcp,tgtp)
    src=read_rgb(srcp).astype(np.float32);tgt=read_rgb(tgtp);shape=tgt.shape[:2]
    for p in c['anchors']:
        for key,shape0 in [('source',src.shape),('target',tgt.shape)]:
            x,y=p[key];gate(0<=x<shape0[1] and 0<=y<shape0[0],'anchor out of bounds')
    r=np.array(c['source_glyph_polygon'],float)
    gate(c['matte']['kind']=='gold_warm_guided','unimplemented matte; guided extraction required')
    gate(np.ptp(r,axis=0).min()>=8,'source glyph region too small')
    x0s,y0s=np.floor(r.min(0)).astype(int);x1s,y1s=np.ceil(r.max(0)).astype(int)
    gate(0<=x0s<x1s<src.shape[1] and 0<=y0s<y1s<src.shape[0],'source ROI invalid')
    Y0,X0=np.mgrid[y0s:y1s+1,x0s:x1s+1]
    sa=golden_matte(src[y0s:y1s+1,x0s:x1s+1],c,X0,Y0)
    gate(np.count_nonzero(sa>.15)>=25,'insufficient source glyph signal')
    def points(role): return tuple(np.array([a[key] for a in c['anchors'] if a['role']==role],float) for key in ('source','target'))
    model,M,candidates=choose_geometry(points('fit'),points('check'),c['check_tolerance_px'],r)
    dest_poly=project(M,r);x0,y0,x1,y1=c['target_roi']
    gate(0<=x0<x1<=shape[1] and 0<=y0<y1<=shape[0],'target ROI invalid')
    gate(np.all(dest_poly>=[x0+1,y0+1]) and np.all(dest_poly<=[x1-2,y1-2]),'mapped glyph outside ROI')
    oldpoly=polygon(shape,c['old_brand_polygon']);protected=np.zeros(shape,bool)
    for p in c['protected_polygons']:protected|=polygon(shape,p)
    # Old mask is derived only from ORIGINAL target, before composing.
    orig=tgt.astype(float);gold=(orig[:,:,0]>46)&(orig[:,:,0]>orig[:,:,2]+10)&(orig[:,:,1]>orig[:,:,2]+3)
    old=binary_dilation(gold&oldpoly,iterations=2)&oldpoly
    # destination mask derived geometrically before compositing; 2-pixel allowance for antialias.
    dest=binary_dilation(polygon(shape,dest_poly),iterations=2)
    roi=np.zeros(shape,bool);roi[y0:y1,x0:x1]=True
    gate(not np.any((old|dest)&~roi),'mask extends outside ROI')
    gate(not np.any((old|dest)&protected),'mask overlaps protected feature')
    frozen=(old|dest).copy();gate(0<frozen.sum()<=c['max_mask_pixels'],'mask area exceeds budget')
    mask_hash=sha_array(frozen);protected_hash=sha_array(protected);old_hash=sha_array(old);dest_hash=sha_array(dest)
    for m in (frozen,protected,old,dest):m.setflags(write=False)
    # render from original target, never previous retouch
    h,w=y1-y0,x1-x0;S=8
    clean=harmonic_fill(tgt[y0:y1,x0:x1],old[y0:y1,x0:x1])
    yy,xx=np.mgrid[0:h*S,0:w*S].astype(float);xx=(xx+.5)/S+x0-.5;yy=(yy+.5)/S+y0-.5
    inv=np.linalg.inv(M);den=inv[2,0]*xx+inv[2,1]*yy+inv[2,2]
    sx=(inv[0,0]*xx+inv[0,1]*yy+inv[0,2])/den;sy=(inv[1,0]*xx+inv[1,1]*yy+inv[1,2])/den
    rgb=np.stack([map_coordinates(src[:,:,k],[sy,sx],order=3,mode='nearest') for k in range(3)],axis=-1)
    alpha=golden_matte(rgb,c,sx,sy)
    p=c['matte'];bg=np.array(p['background_rgb']);fg0=np.array(p['target_gold_rgb'])
    unmix=np.clip((rgb-(1-alpha[...,None])*bg)/np.maximum(alpha[...,None],.18),0,255)
    fg=.25*unmix+.75*fg0
    layer=area_resize(np.dstack([fg*alpha[...,None],alpha]),h,w);aa=layer[:,:,3]
    gate(not np.any((aa>1e-6)&~dest[y0:y1,x0:x1]),'render spills outside prelocked destination')
    merged=np.rint(clean*(1-aa[...,None])+layer[:,:,:3]).clip(0,255).astype(np.uint8)
    out=tgt.copy();out[y0:y1,x0:x1]=merged
    gate(mask_hash==sha_array(frozen) and protected_hash==sha_array(protected) and old_hash==sha_array(old) and dest_hash==sha_array(dest),'mask mutated')
    delta=pixel_guard(tgt,out,frozen,protected)
    gate(delta>0,'no pixel correction')
    outdir.mkdir(parents=True,exist_ok=True)
    Image.fromarray(out).save(outdir/'candidate.png')
    Image.fromarray((frozen*255).astype(np.uint8)).save(outdir/'locked_mask.png')
    Image.fromarray((protected*255).astype(np.uint8)).save(outdir/'protected_mask.png')
    Image.fromarray((old*255).astype(np.uint8)).save(outdir/'old_brand_mask.png')
    Image.fromarray((dest*255).astype(np.uint8)).save(outdir/'destination_mask.png')
    Image.fromarray(np.rint(sa*255).astype(np.uint8)).save(outdir/'source_matte.png')
    rgba=np.dstack([layer[:,:,:3]/np.maximum(aa[...,None],1e-7),aa*255]).clip(0,255).astype(np.uint8)
    Image.fromarray(rgba).save(outdir/'typography_layer.png')
    detail=Image.fromarray(out).crop(tuple(c['detail_crop']));detail.resize((detail.width*4,detail.height*4),Image.Resampling.NEAREST).save(outdir/'detail.png')
    gate(np.array_equal(read_rgb(outdir/'candidate.png'),out),'PNG verification failed')
    report=dict(status='REVIEW_REQUIRED',technical_gate='PASS',visual_user_approval=False,product_id=c['product_id'],shot_id=c['shot_id'],source_sha256=sha_file(srcp),target_sha256=sha_file(tgtp),output_sha256=sha_file(outdir/'candidate.png'),frozen_mask_sha256=mask_hash,protected_mask_sha256=protected_hash,old_mask_sha256=old_hash,destination_mask_sha256=dest_hash,geometry_model=model,matrix=M.tolist(),candidate_checks=candidates,proposals=proposals(tgt,c['proposal_roi']),anchor_provenance='manual guided visual measurements; no automated semantic verification',mask_pixels=int(frozen.sum()),changed_pixels=delta,changed_outside_mask=0,changed_protected=0,total_pixels=int(frozen.size),native_source_glyph_signal=int(np.count_nonzero(sa>.15)),supersampling=8,downsampler='OpenCV INTER_AREA via '+('cv2' if cv2 is not None else 'native C API'),cpu_runtime_seconds=round(time.perf_counter()-start,3),limitations=['guided warm gold matte only','local planar case','no auto approval','readability, texture and exact logo shape require visual QC'])
    (outdir/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    return report
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('case',type=Path);p.add_argument('--out',type=Path,required=True);args=p.parse_args()
    try:
        r=run(json.loads(args.case.read_text()),args.case.resolve().parent.parent,args.out)
        print(json.dumps(r,indent=2))
    except GateError as e: print('STOP:',e);raise SystemExit(2)
