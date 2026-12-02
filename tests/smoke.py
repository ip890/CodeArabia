import json,sys,subprocess,time,urllib.request,urllib.error,os
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
assert len(json.loads((ROOT/"frontend/data/lessons.json").read_text(encoding="utf-8")))==180
assert len(json.loads((ROOT/"frontend/data/chapters.json").read_text(encoding="utf-8")))==9
assert len(list((ROOT/"pdfs").glob("*.pdf")))==9
print("STATIC curriculum/pdf checks: PASS")
