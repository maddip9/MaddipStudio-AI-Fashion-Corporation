from pathlib import Path
import ctypes as C
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import map_coordinates, gaussian_filter, binary_dilation, convolve
import argparse, hashlib
root=Path(__file__).resolve().parent
parser=argparse.ArgumentParser(description='PPCE 4.1 approved experimental regression case only.')
parser.add_argument('--reference',type=Path,default=root/'fixtures/reference.webp')
parser.add_argument('--hero',type=Path,default=root/'fixtures/hero_original.webp')
parser.add_argument('--output',type=Path,default=root/'output')
args=parser.parse_args()
for path,expected in [(args.reference,'903c027e8477b5874b27f76b977b1411bef31fbb95bebb7f2c431d1fa7638168'),(args.hero,'477bcf912373226d3519716f0b425e5574d8266e08e76bf84c4fbd76c3f27371')]:
 if hashlib.sha256(path.read_bytes()).hexdigest()!=expected:
  raise SystemExit('Input differs from approved fixtures; geometry must be calibrated before using this module on a new product.')
args.output.mkdir(parents=True,exist_ok=True)
src=np.asarray(Image.open(args.reference).convert('RGB'),dtype=np.float32)
target=np.asarray(Image.open(args.hero).convert('RGB'))
# OpenCV native C API, via ctypes (Python cv2 wheel not installed).
try:
 import cv2
except ImportError:
 cv2=None
if cv2 is not None:
 def area_resize(a,h,w):
  return cv2.resize(np.ascontiguousarray(a,np.float32),(w,h),interpolation=cv2.INTER_AREA)
else:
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
x0,y0,x1,y1=498,1355,568,1409
orig=target[y0:y1,x0:x1].astype(np.float32)
h,w=orig.shape[:2]
# Polygon covers old logo, not the stripe, seam, sole or laces.
pm=Image.new('L',(w,h)); d=ImageDraw.Draw(pm)
poly=[(506,1389),(541,1374),(543,1371),(553,1370),(555,1375),(555,1382),(549,1387),(516,1400),(509,1400),(506,1397)]
d.polygon([(x-x0,y-y0) for x,y in poly],fill=255)
erase=np.array(pm)>0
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
tb=np.array([534.,1408.]); tt=np.array([563.,1374.])
sd=st-sb; td=tt-tb
su=sd/np.linalg.norm(sd); sv=np.array([-su[1],su[0]])
tu=td/np.linalg.norm(td); tv=np.array([-tu[1],tu[0]])
scale_u=np.linalg.norm(td)/np.linalg.norm(sd)
# Left and right boundaries imply a different cross-stripe scale (perspective).
scale_v=.50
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
Image.fromarray(out).save(args.output/'MaddipStudio_PPCE_4_1.png')
# Independent native RGBA layer can be inspected.
rgba=np.dstack([layer[:,:,:3]/np.maximum(alpha[...,None],1e-7),alpha*255]).clip(0,255).astype(np.uint8)
Image.fromarray(rgba).save(args.output/'Typography_Layer.png')
pic=Image.fromarray(out).crop((475,1325,695,1465))
pic.resize((1100,700),Image.Resampling.NEAREST).save(args.output/'PPCE_4_1_Detail.png')
