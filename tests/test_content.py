import json
from pathlib import Path
D=json.loads((Path(__file__).parents[1]/"frontend/data/lessons.json").read_text(encoding="utf8"))
assert len(D)==180
assert len(set(x["deep"]["مثال"] for x in D))>=170
assert len(set(x["deep"]["تحدي"] for x in D))>=170
print("content uniqueness: PASS")
