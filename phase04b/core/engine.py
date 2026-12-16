"""CPU-only four-frame production ledger. Explicit human QC; no visual inference."""
from __future__ import annotations
import hashlib, importlib.util, io, json, re, sqlite3, uuid, math
from contextlib import contextmanager
from pathlib import Path
from PIL import Image, ImageDraw

SHOTS=("hero","editorial","alternative","flatlay")
MAX_TRIES=2
MAX_REVISIONS=2
MAX_BYTES=24*1024*1024
MAX_PIXELS=12_000_000
FEATURES=("color","silhouette","construction","texture","branding","accessories")
ASPECTS=("product_fidelity","texture","branding","pose","expression","background","lighting","camera","composition","accessories")
COMMON=("single_frame","no_grid","no_watermark","product_fidelity","texture_fidelity","typography_fidelity","accessories_match","no_invented_details","composition")
MODEL=("adult","identity_consistent","anatomy","outfit_consistent","visual_contrast","expression_diversity")
FLAT=("no_human","top_down","whole_outfit")
class Stop(ValueError): pass
def need(ok,msg):
    if not ok: raise Stop(msg)
def sha(data):return hashlib.sha256(data).hexdigest()
def canon(obj):return json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)
def text(s):return isinstance(s,str) and bool(s.strip()) and len(s)<=2000
def slug(s):return isinstance(s,str) and re.fullmatch(r"[a-zA-Z0-9_-]{1,80}",s) is not None
def verify_baseline(root):
    b=Path(root)/"baseline"; expected=json.loads((Path(root)/"BASELINE_SHA256.json").read_text())
    actual={p.relative_to(b).as_posix():sha(p.read_bytes()) for p in b.rglob("*") if p.is_file()}
    need(actual==expected,"baseline lock mismatch")
    return len(actual)
def image_info(data,exact=False):
    need(isinstance(data,bytes) and 0<len(data)<=MAX_BYTES,"image byte limit")
    try:
        with Image.open(io.BytesIO(data)) as im:
            w,h=im.size
            need(w>0 and h>0 and w*h<=MAX_PIXELS,"image size limit")
            need(getattr(im,"n_frames",1)==1,"multi-frame file rejected")
            fmt=im.format; mode=im.mode
            if exact:
                need(fmt=="PNG" and mode=="RGB","candidate must be lossless RGB PNG")
                need(w*16==h*9 and w>=720,"candidate must be exact 9:16, width >=720")
            im.verify()
        with Image.open(io.BytesIO(data)) as im:
            if exact:need(im.getexif().get(274,1)==1,"noncanonical orientation")
            im.load()
    except Stop:raise
    except Exception as e:raise Stop("invalid or truncated image") from e
    return {"width":w,"height":h,"format":fmt,"sha256":sha(data)}
def validate_dna(dna, refs):
    need(isinstance(dna,dict) and set(dna)=={"product_id","brief","items"},"DNA fields")
    need(slug(dna["product_id"]) and text(dna["brief"]),"DNA identity")
    need(isinstance(refs,dict) and 1<=len(refs)<=20 and all(slug(k) for k in refs),"reference IDs")
    refhash={k:image_info(v)["sha256"] for k,v in refs.items()}
    need(len(set(refhash.values()))==len(refhash),"duplicate reference bytes")
    items=dna["items"];need(isinstance(items,list) and 1<=len(items)<=15,"DNA items")
    ids=[]; used=set()
    for item in items:
        need(isinstance(item,dict) and set(item)=={"id","name","references","features"},"item schema")
        need(slug(item["id"]) and text(item["name"]),"item identity")
        ids.append(item["id"]);ir=item["references"]
        need(isinstance(ir,list) and ir and all(isinstance(k,str) and k in refs for k in ir) and len(set(ir))==len(ir),"item references")
        used.update(ir)
        fs=item["features"];need(isinstance(fs,dict) and set(fs)==set(FEATURES),"all feature groups required")
        for k,f in fs.items():
            need(isinstance(f,dict) and set(f)=={"state","value","evidence","required_in"},"feature schema")
            need(f["state"] in ("visible","unknown","absent"),"feature state")
            need(isinstance(f["evidence"],list) and all(isinstance(x,str) and x in ir for x in f["evidence"]),"feature evidence")
            need(isinstance(f["required_in"],list) and all(x in SHOTS for x in f["required_in"]),"feature shot coverage")
            if f["state"]=="unknown":need(f["value"] is None and not f["evidence"] and not f["required_in"],"unknown must not invent details")
            else:need(text(f["value"]) and f["evidence"],"visible/absent must cite reference")
    need(len(set(ids))==len(ids) and used==set(refs),"duplicate item or unassigned reference")
    return refhash

class Production:
    """Trusted local operator API. SQLite serialization; no user auth or real visual AI."""
    def __init__(self,db,baseline_root):
        self.root=Path(baseline_root).resolve();verify_baseline(self.root)
        need(not Path(db).resolve().is_relative_to(self.root/"baseline"),"database cannot live inside baseline")
        self.db=sqlite3.connect(db,timeout=20,isolation_level=None)
        self.db.row_factory=sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON");self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY,mode TEXT NOT NULL,dna TEXT NOT NULL,dna_hash TEXT NOT NULL,plan TEXT NOT NULL,refhash TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS refs(run TEXT NOT NULL REFERENCES runs(id),id TEXT NOT NULL,bytes BLOB NOT NULL,PRIMARY KEY(run,id));
        CREATE TABLE IF NOT EXISTS shots(run TEXT REFERENCES runs(id),name TEXT,status TEXT NOT NULL,cycle INTEGER NOT NULL DEFAULT 0,tries INTEGER NOT NULL DEFAULT 0,current TEXT,approved TEXT,scope TEXT,PRIMARY KEY(run,name));
        CREATE TABLE IF NOT EXISTS candidates(id TEXT PRIMARY KEY,run TEXT NOT NULL,shot TEXT NOT NULL,cycle INTEGER NOT NULL,attempt INTEGER NOT NULL,sha TEXT NOT NULL,bytes BLOB NOT NULL,context TEXT NOT NULL,UNIQUE(run,shot,cycle,attempt),FOREIGN KEY(run,shot) REFERENCES shots(run,name));
        CREATE TABLE IF NOT EXISTS history(id TEXT PRIMARY KEY,run TEXT NOT NULL REFERENCES runs(id),category TEXT NOT NULL,base TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY AUTOINCREMENT,run TEXT NOT NULL,shot TEXT,action TEXT NOT NULL,detail TEXT NOT NULL);
        """)
        spec=importlib.util.spec_from_file_location("avl_baseline",self.root/"baseline/avl/select_visuals.py")
        self.selector=importlib.util.module_from_spec(spec)
        # Execute frozen source bytes, no __pycache__ added to baseline.
        exec(compile(Path(spec.origin).read_bytes(),spec.origin,"exec"),self.selector.__dict__)
        self.rows=json.loads((self.root/"baseline/avl/library.json").read_text());self.selector.validate(self.rows)
    @contextmanager
    def tx(self):
        self.db.execute("BEGIN IMMEDIATE")
        try:yield
        except BaseException:self.db.rollback();raise
        else:self.db.commit()
    def close(self):self.db.close()
    def event(self,run,shot,action,detail):
        self.db.execute("INSERT INTO events(run,shot,action,detail) VALUES(?,?,?,?)",(run,shot,action,canon(detail)))
    def getrun(self,r):
        row=self.db.execute("SELECT * FROM runs WHERE id=?",(r,)).fetchone();need(row is not None,"unknown run")
        need(sha(row["dna"].encode())==row["dna_hash"],"DNA integrity changed")
        return row
    def getshot(self,r,s):
        need(s in SHOTS,"only four shot types allowed")
        row=self.db.execute("SELECT * FROM shots WHERE run=? AND name=?",(r,s)).fetchone();need(row is not None,"unknown shot")
        return row
    def new_run(self,dna,refs,*,seed=42,mode="mock"):
        need(mode in ("mock","manual_import"),"only offline mock/manual import")
        hashes=validate_dna(dna,refs);rid=uuid.uuid4().hex
        with self.tx():
            used=[r[0] for r in self.db.execute("SELECT id FROM history")]
            last=self.db.execute("SELECT plan FROM runs ORDER BY rowid DESC LIMIT 1").fetchone()
            if last:
                recent={x["visuals"]["background"]["family"] for x in json.loads(last["plan"])[:3]}
                used.extend(x["id"] for x in self.rows if x["category"]=="background" and x["family"] in recent)
            try:plan=self.selector.select(self.rows,dna["brief"],used,seed)
            except ValueError as e:raise Stop(str(e)) from e
            need(len(plan)==4,"four-frame plan required")
            d=canon(dna)
            self.db.execute("INSERT INTO runs VALUES(?,?,?,?,?,?)",(rid,mode,d,sha(d.encode()),canon(plan),canon(hashes)))
            self.db.executemany("INSERT INTO refs VALUES(?,?,?)",[(rid,k,v) for k,v in refs.items()])
            self.db.executemany("INSERT INTO shots(run,name,status) VALUES(?,?,?)",[(rid,s,"READY" if i==0 else "BLOCKED") for i,s in enumerate(SHOTS)])
            seen={}
            for f in plan:
                for x in list(f.get("identity",{}).values())+list(f["visuals"].values()):seen[x["id"]]=x
            self.db.executemany("INSERT INTO history VALUES(?,?,?,?)",[(k,rid,x["category"],x["base"]) for k,x in seen.items()])
            self.event(rid,None,"RUN_CREATED",{"mode":mode,"reserved_visual_ids":sorted(seen),"dna_sha256":sha(d.encode())})
        return rid
    def context(self,r,s):
        run=self.getrun(r);shot=self.getshot(r,s);need(shot["status"] in ("READY","REVISION_READY"),"shot is not ready")
        refs={x["id"]:bytes(x["bytes"]) for x in self.db.execute("SELECT * FROM refs WHERE run=?",(r,))}
        hashes=json.loads(run["refhash"]);need({k:sha(v) for k,v in refs.items()}==hashes,"reference lock mismatch")
        hero=None
        if s!="hero":
            h=self.getshot(r,"hero");need(h["approved"] is not None,"approved hero required")
            hero=self.candidate(r,"hero",h["approved"])
        previous=self.candidate(r,s,shot["approved"]) if shot["cycle"] and shot["approved"] else None
        return {"run":r,"shot":s,"mode":run["mode"],"dna":json.loads(run["dna"]),"dna_hash":run["dna_hash"],"reference_hashes":hashes,"refs":refs,"previous_approved":previous,
                "visual_plan":json.loads(run["plan"])[SHOTS.index(s)],"approved_hero":hero,"revision_scope":json.loads(shot["scope"]) if shot["scope"] else None}
    def candidate(self,r,s,c):
        x=self.db.execute("SELECT * FROM candidates WHERE run=? AND shot=? AND id=?",(r,s,c)).fetchone();need(x is not None,"candidate does not belong to shot")
        data=bytes(x["bytes"]);need(sha(data)==x["sha"],"candidate hash mismatch")
        return {"id":c,"sha256":x["sha"],"bytes":data}
    def submit(self,r,s,data=None):
        with self.tx():
            ctx=self.context(r,s);shot=self.getshot(r,s);n=shot["tries"]+1
            need(n<=MAX_TRIES,"retry limit")
            if ctx["mode"]=="mock":
                need(data is None,"mock mode cannot import real photo")
                data=mock_image(s,shot["cycle"],n)
            else:need(data is not None,"manual import requires one image")
            try:
                info=image_info(data,exact=True)
                need(not self.db.execute("SELECT 1 FROM candidates WHERE run=? AND sha=? AND shot<>?",(r,info["sha256"],s)).fetchone(),"duplicate frame across shots")
            except Stop as e:
                status="STOP" if n==MAX_TRIES else shot["status"]
                self.db.execute("UPDATE shots SET tries=?,status=? WHERE run=? AND name=?",(n,status,r,s));self.event(r,s,"TECHNICAL_REJECT",{"reason":str(e),"attempt":n})
                return {"status":status,"reason":str(e)}
            cid=uuid.uuid4().hex
            meta={k:v for k,v in ctx.items() if k not in ("refs","approved_hero","previous_approved")}
            meta["previous_sha256"]=ctx["previous_approved"]["sha256"] if ctx["previous_approved"] else None
            meta["hero_sha256"]=ctx["approved_hero"]["sha256"] if ctx["approved_hero"] else None
            self.db.execute("INSERT INTO candidates VALUES(?,?,?,?,?,?,?,?)",(cid,r,s,shot["cycle"],n,info["sha256"],data,canon(meta)))
            self.db.execute("UPDATE shots SET status='REVIEW_REQUIRED',tries=?,current=? WHERE run=? AND name=?",(n,cid,r,s))
            self.event(r,s,"TECHNICAL_PASS",{"candidate":cid,**info})
            return {"status":"REVIEW_REQUIRED","candidate":cid,**info}
    def correct_ppce(self,r,s,cid,reference_id,calibration,workspace):
        """Guided correction of one pending original candidate. Never auto-approve."""
        from .ppce_safe import SafePPCE
        import tempfile
        with self.tx():
            run=self.getrun(r);q=self.getshot(r,s)
            need(run["mode"]=="manual_import" and q["status"]=="REVIEW_REQUIRED" and q["current"]==cid and q["tries"]<MAX_TRIES,"PPCE requires pending original manual candidate and retry room")
            original=self.candidate(r,s,cid)
            src=self.db.execute("SELECT bytes FROM refs WHERE run=? AND id=?",(r,reference_id)).fetchone()
            need(src is not None,"PPCE reference outside product")
            source=bytes(src["bytes"]);need(sha(source)==json.loads(run["refhash"])[reference_id],"PPCE source lock mismatch")
            need(isinstance(calibration,dict) and calibration.get("product_id")==json.loads(run["dna"])["product_id"] and calibration.get("source_sha256")==sha(source) and calibration.get("target_sha256")==original["sha256"],"PPCE calibration not bound to current source/original")
            case=dict(calibration);case.update(shot_id=f"{r}_{s}_{q['cycle']}",source="source.img",target="target.img")
            wrapper=SafePPCE(workspace,self.root)
            try:
                with tempfile.TemporaryDirectory() as t:
                    t=Path(t);(t/"source.img").write_bytes(source);(t/"target.img").write_bytes(original["bytes"])
                    result=wrapper.execute(canon(case),t,uuid.uuid4().hex)
            finally:wrapper.close()
            self.event(r,s,"PPCE_GATE",{"original":cid,"status":result["status"],"reason":result.get("reason"),"region":case.get("region_id")})
            if result["status"]!="REVIEW_REQUIRED":
                # Spend the remaining attempt but leave the original pending review.
                self.db.execute("UPDATE shots SET tries=tries+1 WHERE run=? AND name=?",(r,s))
                return result
            data=(Path(result["output"])/"candidate.png").read_bytes();info=image_info(data,exact=True)
            need(sha(data)==result["report"]["output_sha256"],"PPCE output provenance mismatch")
            row=self.db.execute("SELECT context FROM candidates WHERE id=?",(cid,)).fetchone()
            meta=json.loads(row["context"]);meta["ppce_original"]=cid;meta["ppce_source"]=reference_id;meta["ppce_output_sha256"]=info["sha256"]
            new=uuid.uuid4().hex
            self.db.execute("INSERT INTO candidates VALUES(?,?,?,?,?,?,?,?)",(new,r,s,q["cycle"],q["tries"]+1,info["sha256"],data,canon(meta)))
            self.db.execute("UPDATE shots SET current=?,tries=tries+1 WHERE run=? AND name=?",(new,r,s))
            self.event(r,s,"PPCE_CANDIDATE",{"new":new,"original":cid,"sha256":info["sha256"]})
            return {"status":"REVIEW_REQUIRED","candidate":new,"report":result["report"]}
    def review(self,r,s,cid,reviewer,checks,feature_checks,*,mock=False):
        with self.tx():
            run=self.getrun(r);shot=self.getshot(r,s)
            need(shot["status"]=="REVIEW_REQUIRED" and shot["current"]==cid,"stale or invalid review")
            need(text(reviewer) and type(mock) is bool and mock==(run["mode"]=="mock"),"review mode / reviewer mismatch")
            self.candidate(r,s,cid)
            required=set(COMMON+(FLAT if s=="flatlay" else MODEL))
            if shot["cycle"]:required.add("unchanged_outside_revision_scope")
            need(isinstance(checks,dict) and set(checks)==required and all(type(v) is bool for v in checks.values()),"complete explicit visual checklist required")
            dna=json.loads(run["dna"]);expected={f"{i['id']}.{k}":f for i in dna["items"] for k,f in i["features"].items()}
            need(isinstance(feature_checks,dict) and set(feature_checks)==set(expected),"complete DNA review required")
            allowed={"match","not_visible","mismatch","unknown_not_invented"}
            need(all(isinstance(v,str) and v in allowed for v in feature_checks.values()),"bad feature review")
            def accept(key,f):
                v=feature_checks[key]
                if f["state"]=="unknown": return v=="unknown_not_invented"
                return v=="match" or (v=="not_visible" and s not in f["required_in"])
            passed=all(checks.values()) and all(accept(k,f) for k,f in expected.items())
            self.event(r,s,"MOCK_REVIEW" if mock else "OPERATOR_REVIEW",{"candidate":cid,"reviewer":reviewer,"checks":checks,"features":feature_checks,"accepted":passed})
            if passed:
                self.db.execute("UPDATE shots SET status='APPROVED',approved=?,scope=NULL WHERE run=? AND name=?",(cid,r,s))
                i=SHOTS.index(s)
                if shot["cycle"]==0 and i<3:self.db.execute("UPDATE shots SET status='READY' WHERE run=? AND name=? AND status='BLOCKED'",(r,SHOTS[i+1]))
                return "APPROVED"
            status="STOP" if shot["tries"]>=MAX_TRIES else ("REVISION_READY" if shot["cycle"] else "READY")
            self.db.execute("UPDATE shots SET status=?,current=NULL WHERE run=? AND name=?",(status,r,s))
            return status
    def revise(self,r,s,aspects,reason):
        need(isinstance(aspects,list) and aspects and all(a in ASPECTS for a in aspects) and len(set(aspects))==len(aspects) and text(reason),"revision scope")
        if s=="flatlay":need(not set(aspects)&{"pose","expression"},"flat lay cannot revise human pose/expression")
        with self.tx():
            rows=[self.getshot(r,x) for x in SHOTS];need(all(x["status"]=="APPROVED" for x in rows),"finish current series before selective revision")
            shot=self.getshot(r,s);need(shot["cycle"]<MAX_REVISIONS,"revision limit")
            self.db.execute("UPDATE shots SET status='REVISION_READY',cycle=cycle+1,tries=0,current=NULL,scope=? WHERE run=? AND name=?",(canon({"aspects":aspects,"reason":reason,"previous_approved":shot["approved"]}),r,s))
            self.event(r,s,"REVISION_REQUEST",{"aspects":aspects,"reason":reason})
    def rollback_revision(self,r,s):
        with self.tx():
            q=self.getshot(r,s);need(q["cycle"]>0 and q["approved"] and q["status"] in ("REVISION_READY","REVIEW_REQUIRED","STOP"),"no pending revision")
            self.db.execute("UPDATE shots SET status='APPROVED',current=approved,scope=NULL WHERE run=? AND name=?",(r,s));self.event(r,s,"REVISION_ROLLBACK",{"approved":q["approved"]})
    def status(self,r):
        run=self.getrun(r);rows=[dict(self.getshot(r,s)) for s in SHOTS]
        return {"run":r,"mode":run["mode"],"complete":all(x["status"]=="APPROVED" for x in rows),"shots":rows}
    def export(self,r,destination):
        with self.tx():
            status=self.status(r);need(status["complete"],"all four require approval")
            dest=Path(destination)
            need(not dest.resolve().is_relative_to(self.root/"baseline"),"export cannot live inside baseline")
            try:dest.mkdir(parents=True,exist_ok=False)
            except OSError as e:raise Stop("export directory exists or unavailable") from e
            try:
                for s in SHOTS:
                    q=self.getshot(r,s);data=self.candidate(r,s,q["approved"])["bytes"]
                    with (dest/f"{s}.png").open("xb") as f:f.write(data)
                (dest/"manifest.json").write_text(canon({"mode":status["mode"],"mock_only":status["mode"]=="mock","shots":{s:self.candidate(r,s,self.getshot(r,s)["approved"])["sha256"] for s in SHOTS}}))
            except BaseException:
                # Incomplete directory never called complete: manifest is written last.
                raise
            self.event(r,None,"EXPORT",{"mode":status["mode"],"frames":4})
def mock_image(shot,cycle,attempt):
    # Synthetic geometry ONLY, not fashion; never used as evidence of visual quality.
    colors={"hero":(40,70,90),"editorial":(90,50,40),"alternative":(40,85,65),"flatlay":(85,70,40)}
    im=Image.new("RGB",(720,1280),colors[shot]);d=ImageDraw.Draw(im)
    d.rectangle((50,50,670,1230),outline="white",width=3)
    d.text((80,100),f"MOCK ONLY | {shot} | {cycle}:{attempt}",fill="white")
    b=io.BytesIO();im.save(b,format="PNG");return b.getvalue()
def mock_review(dna,shot,revision=False):
    return ({k:True for k in COMMON+(FLAT if shot=="flatlay" else MODEL)+(("unchanged_outside_revision_scope",) if revision else ())},
            {f"{i['id']}.{k}":"unknown_not_invented" if f["state"]=="unknown" else "match" for i in dna["items"] for k,f in i["features"].items()})
