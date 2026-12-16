"""Run an offline four-shot workflow using synthetic placeholders only."""
from pathlib import Path
import argparse, io, json
from PIL import Image
from core.engine import Production, SHOTS, FEATURES, mock_review
p=argparse.ArgumentParser();p.add_argument("--workspace",type=Path,required=True);a=p.parse_args()
a.workspace.mkdir(parents=True,exist_ok=False)
b=io.BytesIO();Image.new("RGB",(64,64),"teal").save(b,format="PNG")
dna={"product_id":"mock_product","brief":"urban workwear editorial","items":[{"id":"jacket","name":"Synthetic reference, not a real product","references":["ref1"],"features":{k:{"state":"unknown","value":None,"evidence":[],"required_in":[]} for k in FEATURES}}]}
engine=Production(a.workspace/"production.sqlite",Path(__file__).resolve().parent)
try:
    run=engine.new_run(dna,{"ref1":b.getvalue()},mode="mock");print("MOCK ONLY:",run)
    for shot in SHOTS:
        candidate=engine.submit(run,shot);assert candidate["status"]=="REVIEW_REQUIRED"
        checks,features=mock_review(dna,shot)
        # Simulate the human click. No real photo is ever approved by this demo.
        assert engine.review(run,shot,candidate["candidate"],"synthetic test harness",checks,features,mock=True)=="APPROVED"
        print(shot,"MOCK APPROVED")
    engine.export(run,a.workspace/"export");print(json.dumps(engine.status(run),indent=2))
finally:engine.close()
