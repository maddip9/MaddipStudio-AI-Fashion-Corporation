from pathlib import Path
import ctypes as C
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import map_coordinates, gaussian_filter, binary_dilation, convolve
root=Path('.')
src=np.asarray(Image.open(next(root.rglob('1000896565(1).webp'))).convert('RGB'),dtype=np.float32)
target=np.asarray(Image.open('generated_images/exec-a61a7403-ae3f-4ec8-982c-b9855439f75c.png').convert('RGB'))
prev=np.asarray(Image.open(next(root.rglob('MaddipStudio_PPCE_3_1.png'))).convert('RGB'))
# OpenCV native C API, via ctypes (Python cv2 wheel not installed).
core=C.CDLL('libopencv_core.so.410'); proc=C.CDLL('libopencv_imgproc.so.410')
core.cvCreateMatHeader.argtypes=[C.c_int,C.c_int,C.c_int]; core.cvCreateMatHeader.restype=C.c_void_p
core.cvSetData.argtypes=[C.c_void_p,C.c_void_p,C.c_int]; core.cvSetData.restype=None
core.cvReleaseMat.argtypes=[C.POINTER(C.c_void_p)]; core.cvReleaseMat.restype=None
proc.cvResize.argtypes=[C.c_void_p,C.c_void_p,C.c_int]; proc.cvResize.restype=None
def area_resize(a,h,w):
 a=np.ascontiguousarray(a,np.float32)
 channels=a.shape[2] if a.ndim==3 else 1
 b=np.zeros((h,w,channels) if a.ndim==3 else (h,w),np.float32)
 # CV_32F = 5; channels encoded at bit 3
 typ=5+((channels-1)<<3)
 m1=C.c_void_p(core.cvCreateMatHeader(a.shape[0],a.shape[1],typ)); m2=C.c_void_p(core.cvCreateMatHeader(h,w,typ))
 try:
  core.cvSetData(m1,C.c_void_p(a.ctypes.data),a.strides[0]);core.cvSetData(m2,C.c_void_p(b.ctypes.data),b.strides[0])
  proc.cvResize(m1,m2,3) # INTER_AREA
 finally:
  core.cvReleaseMat(C.byref(m1));core.cvReleaseMat(C.byref(m2))
 return b

# Fixed ROI contains old branding and new geometry only.
x0,y0,x1,y1=580,1439,654,1493
orig=target[y0:y1,x0:x1].astype(np.float32)
h,w=orig.shape[:2]
# Polygon covers old logo, not the stripe, seam, sole or laces.
pm=Image.new('L',(w,h)); d=ImageDraw.Draw(pm)
poly=[(587,1477),(613,1451),(615,1446),(630,1444),(633,1455),(629,1463),(606,1487),(597,1490),(587,1485)]
d.polygon([(x-x0,y-y0) for x,y in poly],fill=255)
# Delimit yellow chroma and nearby fringe, rather than smooth the entire polygon.
goldmask=(orig[:,:,0]>46)&(orig[:,:,0]>orig[:,:,2]+10)&(orig[:,:,1]>orig[:,:,2]+3)&(np.array(pm)>0)
erase=binary_dilation(goldmask,iterations=2)
gy,gx=np.mgrid[y0:y1,x0:x1]
# No mask contact with the magenta stripe.
erase &= gx < 604.+(1493.-gy)*(39./44.)-3

# Deterministic harmonic fill of the old lettering. Exact outside erase.
clean=orig.copy(); clean[erase]=np.median(orig[~erase],axis=0)
k=np.array([[0,1,0],[1,0,1],[0,1,0]],np.float32)/4
for i in range(500):
 for c in range(3):
  v=convolve(clean[:,:,c],k,mode='nearest');clean[:,:,c][erase]=v[erase]
# Transfer actual source glyph geometry directly to 8x target layer.
S=8
yy,xx=np.mgrid[0:h*S,0:w*S].astype(np.float32)
xx=(xx+.5)/S+x0-.5;yy=(yy+.5)/S+y0-.5
# Reference baseline approximately 45 degrees. Destination follows edge of first pink stripe.
# Stripe-relative registration: heel-side endpoint and upper endpoint.
sb=np.array([256.,790.]); st=np.array([342.,701.])
tb=np.array([604.,1493.]); tt=np.array([643.,1449.])
sd=st-sb; td=tt-tb
su=sd/np.linalg.norm(sd); sv=np.array([-su[1],su[0]])
tu=td/np.linalg.norm(td); tv=np.array([-tu[1],tu[0]])
scale_u=np.linalg.norm(td)/np.linalg.norm(sd)
# Left and right boundaries imply a different cross-stripe scale (perspective).
scale_v=.63
du=((xx-tb[0])*tu[0]+(yy-tb[1])*tu[1])/scale_u
dv=((xx-tb[0])*tv[0]+(yy-tb[1])*tv[1])/scale_v
sx=sb[0]+du*su[0]+dv*sv[0];sy=sb[1]+du*su[1]+dv*sv[1]
# Preserve same original glyph alpha bounds and extraction.
u=((sx-255.)-(sy-774.))/np.sqrt(2)
v=((sx-255.)+(sy-774.))/np.sqrt(2)
print('stripe scale',scale_u,scale_v,'angle',np.degrees(np.arctan2(tu[1],tu[0])))
rgb=np.stack([map_coordinates(src[:,:,c],[sy,sx],order=3,mode='nearest') for c in range(3)],axis=-1)
# Gold foreground matte: luminance + warm-vs-green contrast, not hard hue threshold.
r,g,b=rgb.transpose(2,0,1)
a=np.clip((r-48)/103,0,1)
warm=np.clip((r-g+25)/27,0,1)
a*=warm
# Restrict only to native glyph strip; no copied suede or pink stripe.
a*=np.clip((u+7)/2,0,1)*np.clip((77-u)/2,0,1)*np.clip((v+18)/2,0,1)*np.clip((4-v)/2,0,1)
a=np.clip((a-.045)/.82,0,1)
# Tone correction retains opacity contours; original glyph colors approximated by
# unmixing local background, then matched toward gold under target light.
bg=np.array([42,70,60],np.float32)
unmix=np.clip((rgb-(1-a[...,None])*bg)/np.maximum(a[...,None],.18),0,255)
gold=np.array([178,161,96],np.float32)
fg=.25*unmix+.75*gold
# Only one final OpenCV area downsample of premultiplied independent typography.
layer8=np.dstack([fg*a[...,None],a]).astype(np.float32)
layer=area_resize(layer8,h,w); alpha=layer[:,:,3]
out_roi=np.rint(clean*(1-alpha[...,None])+layer[:,:,:3]).clip(0,255).astype(np.uint8)
out=target.copy();out[y0:y1,x0:x1]=out_roi
allowed=np.zeros(target.shape[:2],bool);allowed[y0:y1,x0:x1]=erase|(alpha>0)
changed=np.any(out!=target,axis=2)
assert not np.any(changed&~allowed)
print('changed',changed.sum(),'outside mask',np.sum(changed&~allowed),'source dimensions',src.shape,'native alpha bounds',np.where(alpha>.1)[1].min()+x0,np.where(alpha>.1)[1].max()+x0,np.where(alpha>.1)[0].min()+y0,np.where(alpha>.1)[0].max()+y0)

# Transfer actual pink woven tongue label with a projective registration.
source_top=np.asarray(Image.open('image_refs/1000896561.png').convert('RGB'),dtype=np.float32)
def homography(src_pts,dst_pts):
 A=[];B=[]
 for (x,y),(u,v) in zip(src_pts,dst_pts):
  A.extend([[x,y,1,0,0,0,-u*x,-u*y],[0,0,0,x,y,1,-v*x,-v*y]])
  B.extend([u,v])
 return np.r_[np.linalg.solve(np.array(A,float),np.array(B,float)),1].reshape(3,3)
def label_patch(dst_pts,src_pts):
 global out,allowed
 p=np.array(dst_pts)
 lx,ly=np.floor(p.min(axis=0)-2).astype(int); rx,ry=np.ceil(p.max(axis=0)+3).astype(int)
 hh,ww=ry-ly,rx-lx
 # Work in 8x supersampled coordinates. Label orientation follows observed tongue.
 Y,X=np.mgrid[0:hh*S,0:ww*S].astype(float)
 X=(X+.5)/S+lx-.5;Y=(Y+.5)/S+ly-.5
 H=homography(dst_pts,[(0,0),(1,0),(1,1),(0,1)])
 den=H[2,0]*X+H[2,1]*Y+H[2,2]
 U=(H[0,0]*X+H[0,1]*Y+H[0,2])/den;V=(H[1,0]*X+H[1,1]*Y+H[1,2])/den
 H2=homography([(0,0),(1,0),(1,1),(0,1)],src_pts)
 den2=H2[2,0]*U+H2[2,1]*V+1
 Xs=(H2[0,0]*U+H2[0,1]*V+H2[0,2])/den2;Ys=(H2[1,0]*U+H2[1,1]*V+H2[1,2])/den2
 pix=np.stack([map_coordinates(source_top[:,:,c],[Ys,Xs],order=3,mode='nearest') for c in range(3)],axis=-1)
 # Feather inside existing label, without crossing tongue outline.
 a=np.clip(np.minimum.reduce([U,1-U,V,1-V])/.075,0,1)
 # Match exposure and color to ambient blue hour.
 pix=np.clip(pix*.92,0,255)
 patch=area_resize(np.dstack([pix*a[...,None],a]),hh,ww)
 a2=patch[:,:,3]
 patch0=out[ly:ry,lx:rx].astype(float)
 out[ly:ry,lx:rx]=np.rint(patch0*(1-a2[...,None])+patch[:,:,:3]).clip(0,255).astype(np.uint8)
 allowed[ly:ry,lx:rx]|=a2>0
# Source tag upside-down in overhead photo, so corner order rotated 180°.
label_patch([(634,1400),(650,1393),(665,1405),(647,1412)],[(401,432),(315,432),(319,400),(400,401)])
changed=np.any(out!=target,axis=2)
assert not np.any(changed & ~allowed)
print('total changed:',changed.sum(),'outside allowed:',(changed&~allowed).sum(),'total',changed.size)
Image.fromarray(out).save('MaddipStudio_Foto03_PPCE_4_1.png')
Image.fromarray(out).crop((535,1370,810,1540)).resize((1100,680),Image.Resampling.NEAREST).save('Foto03_PPCE_4_1_Detail.png')
