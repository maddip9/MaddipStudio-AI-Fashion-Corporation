"""Conservative offline PPCE wrapper; frozen engine unchanged."""
import json, math, sqlite3, subprocess, sys, tempfile, shutil, os
from pathlib import Path
from PIL import Image
import numpy as np
from .engine import Stop,need,sha,slug,text,canon,image_info,verify_baseline

KEYS=set("product_id shot_id region_id source target source_sha256 target_sha256 source_side target_side structure_reviewed side_reviewed visibility_reviewed source_quality_reviewed anchor_reviewed review_provenance surface occluded attempt source_glyph_polygon target_roi old_brand_polygon protected_polygons max_mask_pixels check_tolerance_px detail_crop proposal_roi anchors matte".split())
def num(x):return type(x) in (int,float) and math.isfinite(x)
def nums(x,n):return isinstance(x,list) and len(x)==n and all(num(z) for z in x)
def point(x,w,h):return nums(x,2) and 0<=x[0]<w and 0<=x[1]<h
def poly(x,w,h):return isinstance(x,list) and 3<=len(x)<=64 and all(point(z,w,h) for z in x)
def rect(x,w,h,area):
    return isinstance(x,list) and len(x)==4 and all(type(z) is int for z in x) and 0<=x[0]<x[2]<=w and 0<=x[1]<x[3]<=h and (x[2]-x[0])*(x[3]-x[1])<=area
def safe_input(root,p):
    need(isinstance(p,str) and p and not Path(p).is_absolute() and ".." not in Path(p).parts,"unsafe relative path")
    path=root
    for part in Path(p).parts:
        path=path/part;need(not path.is_symlink(),"symlink input forbidden")
    need(path.is_file() and path.resolve().is_relative_to(root),"input outside case root or missing")
    need(path.stat().st_size<=24*1024*1024,"input too large");return path.read_bytes()
def validate(raw,root):
    try:c=json.loads(raw,parse_constant=lambda v: (_ for _ in ()).throw(ValueError("nonfinite")))
    except Exception as e:raise Stop("invalid JSON") from e
    need(isinstance(c,dict) and set(c)==KEYS,"invalid manifest fields")
    need(all(slug(c[k]) for k in ("product_id","shot_id","region_id")),"identity fields")
    need(all(text(c[k]) for k in ("source_side","target_side","review_provenance","surface")),"review provenance fields")
    need(all(type(c[k]) is bool for k in ("structure_reviewed","side_reviewed","visibility_reviewed","source_quality_reviewed","anchor_reviewed","occluded")),"review flags must be boolean")
    need(type(c["attempt"]) is int and 1<=c["attempt"]<=2,"invalid declared attempt")
    source=safe_input(root,c["source"]);target=safe_input(root,c["target"]);si=image_info(source);ti=image_info(target)
    need(sha(source)==c["source_sha256"] and sha(target)==c["target_sha256"],"input provenance mismatch")
    sw,sh=si["width"],si["height"];tw,th=ti["width"],ti["height"]
    need(sw*sh<=4_000_000 and tw*th<=4_000_000,"PPCE decoded pixel budget")
    need(poly(c["source_glyph_polygon"],sw,sh) and poly(c["old_brand_polygon"],tw,th),"polygon bounds")
    sp=np.array(c["source_glyph_polygon"]);need(np.prod(np.ptp(sp,axis=0))<=100_000,"source ROI budget")
    need(isinstance(c["protected_polygons"],list) and 1<=len(c["protected_polygons"])<=32 and all(poly(x,tw,th) for x in c["protected_polygons"]),"protected polygon bounds")
    for k,area in (("target_roi",16000),("detail_crop",120000),("proposal_roi",120000)):
        need(rect(c[k],tw,th,area),"bad "+k)
    need(type(c["max_mask_pixels"]) is int and 0<c["max_mask_pixels"]<=8000,"mask budget")
    need(num(c["check_tolerance_px"]) and 0<c["check_tolerance_px"]<=3,"check tolerance budget")
    a=c["anchors"];need(isinstance(a,list) and 4<=len(a)<=32,"anchor count")
    for x in a:
        need(isinstance(x,dict) and set(x)=={"id","source","target","role","source_semantic","target_semantic","visible"},"anchor schema")
        need(all(slug(x[k]) for k in ("id","source_semantic","target_semantic")) and x["role"] in ("fit","check") and type(x["visible"]) is bool and point(x["source"],sw,sh) and point(x["target"],tw,th),"invalid anchor")
    m=c["matte"];need(isinstance(m,dict) and set(m)==set("kind origin angle_deg bounds red_floor red_range warm_offset warm_range background_rgb target_gold_rgb".split()),"matte schema")
    need(m["kind"]=="gold_warm_guided" and point(m["origin"],sw,sh) and num(m["angle_deg"]) and abs(m["angle_deg"])<=360,"unsupported matte")
    need(nums(m["bounds"],4) and all(abs(x)<=2000 for x in m["bounds"]) and m["bounds"][0]<m["bounds"][1] and m["bounds"][2]<m["bounds"][3],"bad matte bounds")
    need(all(nums(m[k],3) and all(0<=v<=255 for v in m[k]) for k in ("background_rgb","target_gold_rgb")),"matte RGB")
    need(all(num(m[k]) and abs(m[k])<=255 for k in ("red_floor","red_range","warm_offset","warm_range")) and m["red_range"]>0 and m["warm_range"]>0,"matte numeric range")
    return c,source,target

class SafePPCE:
    def __init__(self,workspace,baseline_root):
        self.root=Path(baseline_root).resolve();verify_baseline(self.root)
        self.work=Path(workspace).resolve();need(not self.work.is_relative_to(self.root/"baseline"),"workspace cannot live inside baseline");self.work.mkdir(parents=True,exist_ok=True)
        self.out=self.work/"ppce_runs";self.out.mkdir(exist_ok=True);need(not self.out.is_symlink(),"output symlink")
        self.db=sqlite3.connect(self.work/"ppce_ledger.sqlite",timeout=20,isolation_level=None)
        self.db.execute("CREATE TABLE IF NOT EXISTS ledger(product TEXT,shot TEXT,region TEXT,target TEXT,source TEXT,attempts INTEGER,PRIMARY KEY(product,shot,region))")
    def close(self):self.db.close()
    def execute(self,raw,case_root,label):
        # No output path from manifest. Only a local safe slug is accepted.
        if not slug(label):return {"status":"STOP","reason":"unsafe output label"}
        dest=self.out/label
        try:dest.mkdir(exist_ok=False)
        except OSError:return {"status":"STOP","reason":"output exists or unavailable"}
        attempt=None
        try:
            c,src,tgt=validate(raw,Path(case_root).resolve())
            key=(c["product_id"],c["shot_id"],c["region_id"]);self.db.execute("BEGIN IMMEDIATE")
            try:
                prev=self.db.execute("SELECT target,source,attempts FROM ledger WHERE product=? AND shot=? AND region=?",key).fetchone()
                if prev:
                    need(prev[:2]==(c["target_sha256"],c["source_sha256"]),"original source or target changed")
                    need(prev[2]<2,"persistent retry limit");attempt=prev[2]+1
                    self.db.execute("UPDATE ledger SET attempts=? WHERE product=? AND shot=? AND region=?",(attempt,*key))
                else:
                    attempt=1;self.db.execute("INSERT INTO ledger VALUES(?,?,?,?,?,?)",(*key,c["target_sha256"],c["source_sha256"],attempt))
                self.db.commit()
            except BaseException:self.db.rollback();raise
            c["attempt"]=attempt # manifest cannot reset retry count
            with tempfile.TemporaryDirectory(prefix=".work-",dir=dest) as td:
                t=Path(td);(t/"cases").mkdir();(t/"fixtures").mkdir()
                (t/"fixtures/source.img").write_bytes(src);(t/"fixtures/target.img").write_bytes(tgt)
                c["source"]="fixtures/source.img";c["target"]="fixtures/target.img"
                case=t/"cases/case.json";case.write_text(canon(c));result=t/"result"
                proc=subprocess.run([sys.executable,str(self.root/"baseline/ppce50g/engine.py"),str(case),"--out",str(result)],capture_output=True,text=True,timeout=90,env={**os.environ,"PYTHONDONTWRITEBYTECODE":"1"})
                need(proc.returncode==0,proc.stdout.strip()[:300] if proc.returncode==2 else "PPCE engine failed")
                report=json.loads((result/"report.json").read_text());out=(result/"candidate.png").read_bytes()
                need(report["technical_gate"]=="PASS" and report["visual_user_approval"] is False and report["output_sha256"]==sha(out),"invalid engine report")
                # Independent pixel guard and prelocked mask hashes.
                import io
                def rgb(x):return np.array(Image.open(io.BytesIO(x)).convert("RGB"))
                a,b=rgb(tgt),rgb(out);need(a.shape==b.shape,"output resized")
                m=np.array(Image.open(result/"locked_mask.png"))>0;p=np.array(Image.open(result/"protected_mask.png"))>0
                need(m.shape==p.shape==a.shape[:2] and sha(np.ascontiguousarray(m).tobytes())==report["frozen_mask_sha256"] and sha(np.ascontiguousarray(p).tobytes())==report["protected_mask_sha256"],"mask integrity")
                diff=np.any(a!=b,axis=2)
                need(0<int(diff.sum())==report["changed_pixels"] and not (diff&~m).any() and not (diff&p).any(),"independent pixel gate")
                report["wrapper_attempt"]=attempt;report["original_locked"]=True
                report["exact_9_16"]=a.shape[1]*16==a.shape[0]*9
                (result/"report.json").write_text(canon(report))
                result.rename(dest/"result") # atomic directory publication inside reserved output
            return {"status":"REVIEW_REQUIRED","attempt":attempt,"output":str(dest/"result"),"report":report}
        except (Stop,ValueError,KeyError,TypeError,OSError,subprocess.TimeoutExpired,sqlite3.Error) as e:
            reason=str(e) if isinstance(e,Stop) else "invalid input or execution failure"
            ret={"status":"STOP","reason":reason,"attempt":attempt}
            (dest/"stop.json").write_text(canon(ret));return ret
