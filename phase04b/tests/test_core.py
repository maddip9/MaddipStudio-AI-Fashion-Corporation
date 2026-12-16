from pathlib import Path
import unittest,tempfile,json,copy,io,sys
from PIL import Image
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from core.engine import *
from core.ppce_safe import SafePPCE
def png(w=720,h=1280,color="teal"):
    p=io.BytesIO();Image.new("RGB",(w,h),color).save(p,format="PNG");return p.getvalue()
def manifest(product="demo"):
    f={k:{"state":"visible","value":"reference feature "+k,"evidence":["ref1"],"required_in":["hero"]} for k in FEATURES}
    f["branding"]={"state":"unknown","value":None,"evidence":[],"required_in":[]}
    return {"product_id":product,"brief":"urban workwear editorial","items":[{"id":"jacket","name":"synthetic jacket record","references":["ref1"],"features":f}]}
class Core(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.p=Path(self.t.name);self.db=self.p/"test.sqlite";self.e=Production(self.db,ROOT);self.d=manifest();self.refs={"ref1":png(64,64)}
    def tearDown(self):self.e.close();self.t.cleanup()
    def runnew(self,mode="mock"):return self.e.new_run(self.d,self.refs,mode=mode)
    def accept(self,r,s,revision=False):
        q=self.e.submit(r,s);a,b=mock_review(self.d,s,revision);return self.e.review(r,s,q["candidate"],"test operator",a,b,mock=True)
    def complete(self,r):
        for s in SHOTS:self.assertEqual(self.accept(r,s),"APPROVED")
    def test_01_baseline_lock(self):self.assertEqual(verify_baseline(ROOT),107)
    def test_02_schema_unknown(self):
        d=copy.deepcopy(self.d);d["items"][0]["features"]["branding"]["value"]="invented"
        with self.assertRaises(Stop):self.e.new_run(d,self.refs)
    def test_03_schema_missing(self):
        d=copy.deepcopy(self.d);del d["items"][0]["features"]["texture"]
        with self.assertRaises(Stop):self.e.new_run(d,self.refs)
    def test_04_reference_cross_binding(self):
        d=copy.deepcopy(self.d);d["items"][0]["features"]["color"]["evidence"]=["other"]
        with self.assertRaises(Stop):self.e.new_run(d,self.refs)
    def test_05_no_fifth(self):
        r=self.runnew()
        with self.assertRaises(Stop):self.e.submit(r,"detail")
    def test_06_order(self):
        r=self.runnew()
        with self.assertRaises(Stop):self.e.submit(r,"editorial")
    def test_07_review_required(self):
        r=self.runnew();self.assertEqual(self.e.submit(r,"hero")["status"],"REVIEW_REQUIRED")
        with self.assertRaises(Stop):self.e.submit(r,"editorial")
        with self.assertRaises(Stop):self.e.export(r,self.p/"early")
    def test_08_full_workflow(self):
        r=self.runnew();self.complete(r);self.assertTrue(self.e.status(r)["complete"])
        self.e.export(r,self.p/"export");m=json.loads((self.p/"export/manifest.json").read_text());self.assertTrue(m["mock_only"]);self.assertEqual(set(m["shots"]),set(SHOTS))
    def test_09_missing_check(self):
        r=self.runnew();q=self.e.submit(r,"hero");a,b=mock_review(self.d,"hero");del a["no_grid"]
        with self.assertRaises(Stop):self.e.review(r,"hero",q["candidate"],"reviewer",a,b,mock=True)
    def test_10_reject_visual_then_stop(self):
        r=self.runnew();a,b=mock_review(self.d,"hero");a["single_frame"]=False
        for state in ("READY","STOP"):
            q=self.e.submit(r,"hero");self.assertEqual(self.e.review(r,"hero",q["candidate"],"reviewer",a,b,mock=True),state)
        with self.assertRaises(Stop):self.e.submit(r,"hero")
    def test_11_required_feature_hidden(self):
        r=self.runnew();q=self.e.submit(r,"hero");a,b=mock_review(self.d,"hero");b["jacket.construction"]="not_visible"
        self.assertEqual(self.e.review(r,"hero",q["candidate"],"reviewer",a,b,mock=True),"READY")
    def test_12_unknown_invention_rejected(self):
        r=self.runnew();q=self.e.submit(r,"hero");a,b=mock_review(self.d,"hero");b["jacket.branding"]="match"
        self.assertEqual(self.e.review(r,"hero",q["candidate"],"reviewer",a,b,mock=True),"READY")
    def test_13_stale_review(self):
        r=self.runnew();q=self.e.submit(r,"hero");a,b=mock_review(self.d,"hero")
        with self.assertRaises(Stop):self.e.review(r,"hero","bad", "reviewer",a,b,mock=True)
    def test_14_mock_not_real(self):
        r=self.runnew();q=self.e.submit(r,"hero");a,b=mock_review(self.d,"hero")
        with self.assertRaises(Stop):self.e.review(r,"hero",q["candidate"],"reviewer",a,b,mock=False)
    def test_15_manual_exact_ratio(self):
        r=self.runnew("manual_import")
        self.assertEqual(self.e.submit(r,"hero",png(941,1672))["status"],"READY")
        self.assertEqual(self.e.submit(r,"hero",png(720,1280))["status"],"REVIEW_REQUIRED")
    def test_16_reject_corruption(self):
        r=self.runnew("manual_import");self.assertEqual(self.e.submit(r,"hero",b"not png")["status"],"READY")
        self.assertEqual(self.e.submit(r,"hero",b"not png")["status"],"STOP")
    def test_17_context_reset(self):
        r=self.runnew();self.accept(r,"hero");c=self.e.context(r,"editorial");self.assertIsNotNone(c["approved_hero"]);self.assertEqual(c["refs"],self.refs)
        d=manifest("new_product");r2=self.e.new_run(d,{"ref1":png(64,64,"red")});c2=self.e.context(r2,"hero")
        self.assertIsNone(c2["approved_hero"]);self.assertNotEqual(c2["reference_hashes"],c["reference_hashes"]);self.assertNotEqual(c2["dna_hash"],c["dna_hash"])
    def test_18_history_persistence(self):
        r=self.runnew();a={x[0] for x in self.e.db.execute("SELECT id FROM history WHERE run=?",(r,))}
        self.e.close();self.e=Production(self.db,ROOT);r2=self.runnew();b={x[0] for x in self.e.db.execute("SELECT id FROM history WHERE run=?",(r2,))}
        self.assertEqual(len(a),23);self.assertFalse(a&b)
    def test_19_revision_preserve(self):
        r=self.runnew();self.complete(r);before={x["name"]:x["approved"] for x in self.e.status(r)["shots"]}
        self.e.revise(r,"alternative",["branding"],"selective correction");c=self.e.context(r,"alternative")
        self.assertEqual(c["previous_approved"]["id"],before["alternative"]);self.assertEqual(c["revision_scope"]["aspects"],["branding"])
        self.accept(r,"alternative",True);after={x["name"]:x["approved"] for x in self.e.status(r)["shots"]}
        self.assertEqual({k for k in before if before[k]!=after[k]},{"alternative"})
    def test_20_rollback(self):
        r=self.runnew();self.complete(r);old=self.e.getshot(r,"flatlay")["approved"]
        self.e.revise(r,"flatlay",["composition"],"revision");self.e.rollback_revision(r,"flatlay");self.assertEqual(self.e.getshot(r,"flatlay")["approved"],old);self.assertTrue(self.e.status(r)["complete"])
    def test_21_flatlay_no_pose(self):
        r=self.runnew();self.complete(r)
        with self.assertRaises(Stop):self.e.revise(r,"flatlay",["pose"],"unsupported")
    def test_22_reference_tamper(self):
        r=self.runnew();self.e.db.execute("UPDATE refs SET bytes=? WHERE run=?",(png(64,64,"red"),r))
        with self.assertRaises(Stop):self.e.context(r,"hero")
    def test_23_export_no_clobber(self):
        r=self.runnew();self.complete(r);p=self.p/"export";self.e.export(r,p);before=(p/"manifest.json").read_bytes()
        with self.assertRaises(Stop):self.e.export(r,p)
        self.assertEqual((p/"manifest.json").read_bytes(),before)
    def test_24_duplicate_frame(self):
        r=self.runnew("manual_import");data=png();q=self.e.submit(r,"hero",data);a,b=mock_review(self.d,"hero")
        self.e.review(r,"hero",q["candidate"],"simulated human",a,b)
        self.assertEqual(self.e.submit(r,"editorial",data)["reason"],"duplicate frame across shots")
    def test_25_revision_scope_qc(self):
        r=self.runnew();self.complete(r);self.e.revise(r,"editorial",["branding"],"revision");q=self.e.submit(r,"editorial");a,b=mock_review(self.d,"editorial")
        with self.assertRaises(Stop):self.e.review(r,"editorial",q["candidate"],"reviewer",a,b,mock=True)
    def test_26_distinct_visuals(self):
        r=self.runnew();p=json.loads(self.e.getrun(r)["plan"])
        self.assertEqual(len(p),4);self.assertEqual(p[0]["identity"],p[1]["identity"]);self.assertEqual(p[1]["identity"],p[2]["identity"])
        self.assertEqual(len({f["visuals"]["background"]["family"] for f in p[:3]}),3);self.assertNotIn("identity",p[3])
    def test_27_revision_limit(self):
        r=self.runnew();self.complete(r)
        for _ in range(2):self.e.revise(r,"hero",["branding"],"revision");self.e.rollback_revision(r,"hero")
        with self.assertRaises(Stop):self.e.revise(r,"hero",["branding"],"third")
    def test_39_ppce_bound_to_production(self):
        # Test-only padded canvas to satisfy exact ratio; not a new fashion photo or visual approval.
        b=ROOT/"baseline/ppce50g";source=(b/"fixtures/reference.webp").read_bytes()
        original=Image.open(b/"fixtures/hero_original.webp").convert("RGB")
        padded=Image.new("RGB",(873,1552));padded.paste(original,(0,0));buf=io.BytesIO();padded.save(buf,format="PNG");target=buf.getvalue()
        d=manifest("urban_olive_streetwear");r=self.e.new_run(d,{"ref1":source},mode="manual_import")
        q=self.e.submit(r,"hero",target);self.assertEqual(q["status"],"REVIEW_REQUIRED")
        c=json.loads((b/"cases/hero.json").read_text());c["target_sha256"]=sha(target)
        bad=copy.deepcopy(c);bad["source_sha256"]="wrong"
        with self.assertRaises(Stop):self.e.correct_ppce(r,"hero",q["candidate"],"ref1",bad,self.p/"ppce")
        result=self.e.correct_ppce(r,"hero",q["candidate"],"ref1",c,self.p/"ppce")
        self.assertEqual(result["status"],"REVIEW_REQUIRED",result);self.assertEqual(result["report"]["changed_pixels"],719)
        self.assertEqual(self.e.candidate(r,"hero",q["candidate"])["sha256"],sha(target))
        self.assertIsNone(self.e.getshot(r,"hero")["approved"])
        self.assertEqual(self.e.getshot(r,"editorial")["status"],"BLOCKED")
        with self.assertRaises(Stop):self.e.correct_ppce(r,"hero",result["candidate"],"ref1",c,self.p/"ppce")
    def test_40_multiframe_rejected(self):
        r=self.runnew("manual_import");b=io.BytesIO();Image.new("RGB",(720,1280),"red").save(b,format="PNG",save_all=True,append_images=[Image.new("RGB",(720,1280),"blue")],duration=100)
        self.assertEqual(self.e.submit(r,"hero",b.getvalue())["reason"],"multi-frame file rejected")
    def test_41_recent_background_families(self):
        r1=self.runnew();r2=self.runnew()
        def families(r):return {z["visuals"]["background"]["family"] for z in json.loads(self.e.getrun(r)["plan"])[:3]}
        self.assertFalse(families(r1)&families(r2))
    def test_42_ppce_failure_consumes_attempt(self):
        b=ROOT/"baseline/ppce50g";source=(b/"fixtures/reference.webp").read_bytes()
        original=Image.open(b/"fixtures/hero_original.webp").convert("RGB")
        padded=Image.new("RGB",(873,1552));padded.paste(original);buf=io.BytesIO();padded.save(buf,format="PNG");target=buf.getvalue()
        r=self.e.new_run(manifest("urban_olive_streetwear"),{"ref1":source},mode="manual_import");q=self.e.submit(r,"hero",target)
        c=json.loads((b/"cases/hero.json").read_text());c["target_sha256"]=sha(target);c["occluded"]=True
        result=self.e.correct_ppce(r,"hero",q["candidate"],"ref1",c,self.p/"ppce")
        self.assertEqual(result["status"],"STOP");self.assertEqual(self.e.getshot(r,"hero")["current"],q["candidate"])
        self.assertEqual(self.e.getshot(r,"hero")["tries"],2)
        with self.assertRaises(Stop):self.e.correct_ppce(r,"hero",q["candidate"],"ref1",c,self.p/"another_workspace")
class PPCE(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.work=Path(self.t.name);self.e=SafePPCE(self.work,ROOT);self.b=ROOT/"baseline/ppce50g";self.c=json.loads((self.b/"cases/hero.json").read_text())
    def tearDown(self):self.e.close();self.t.cleanup()
    def run_case(self,c=None,label="run",root=None):return self.e.execute(json.dumps(self.c if c is None else c),root or self.b,label)
    def test_28_malformed(self):self.assertEqual(self.e.execute("{",self.b,"bad")["status"],"STOP")
    def test_29_empty(self):self.assertEqual(self.run_case({})["status"],"STOP")
    def test_30_traversal(self):
        self.c["source"]="../reference.webp";self.assertEqual(self.run_case()["reason"],"unsafe relative path")
    def test_31_symlink(self):
        p=self.work/"case";p.mkdir();(p/"symlink").symlink_to(self.b/"fixtures/reference.webp");self.c["source"]="symlink"
        self.assertEqual(self.run_case(root=p)["reason"],"symlink input forbidden")
    def test_32_wrong_hash(self):
        self.c["source_sha256"]="bad";self.assertEqual(self.run_case()["reason"],"input provenance mismatch")
    def test_33_bad_roi(self):
        self.c["target_roi"]=[0,0,800,1200];self.assertEqual(self.run_case()["reason"],"bad target_roi")
    def test_34_real_replay_no_clobber_retry(self):
        result=self.run_case();self.assertEqual(result["status"],"REVIEW_REQUIRED",result);self.assertEqual(result["report"]["changed_pixels"],719)
        self.assertEqual(result["report"]["changed_outside_mask"],0);self.assertFalse(result["report"]["visual_user_approval"])
        p=Path(result["output"])/"candidate.png";h=sha(p.read_bytes())
        self.assertEqual(self.run_case()["status"],"STOP");self.assertEqual(sha(p.read_bytes()),h)
        self.e.close();self.e=SafePPCE(self.work,ROOT);r=self.run_case(label="retry");self.assertEqual(r["attempt"],2)
        self.assertEqual(self.run_case(label="third")["reason"],"persistent retry limit")
    def test_35_reg03_hero_stop(self):
        b=ROOT/"baseline/ppce50g_reg03";c=json.loads((b/"cases/hero.json").read_text());r=self.run_case(c,root=b)
        self.assertEqual(r["status"],"STOP");self.assertIn("no transform",r["reason"]);self.assertFalse((self.work/"ppce_runs/run/result").exists())
    def test_36_reg03_editorial_replay(self):
        b=ROOT/"baseline/ppce50g_reg03";c=json.loads((b/"cases/editorial.json").read_text());r=self.run_case(c,root=b)
        self.assertEqual(r["status"],"REVIEW_REQUIRED",r);self.assertEqual(r["report"]["changed_pixels"],650)
    def test_37_nonfinite(self):
        self.c["check_tolerance_px"]=float("nan");self.assertEqual(self.run_case()["reason"],"invalid JSON")
    def test_38_label(self):self.assertEqual(self.run_case(label="../escape")["reason"],"unsafe output label")
if __name__=="__main__":unittest.main(verbosity=2)
