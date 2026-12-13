"""Cross-check actual render metadata against the saved-scene preflight schedule."""
import json
from pathlib import Path
out=Path("output")
p=json.loads((out/"preflight/report.json").read_text())
rows=json.loads((out/"frame-expressions.json").read_text())
assert p["diagnostic_pass"] and len(p["samples"])==369 and p["camera_checks"]==185
assert len(rows)==185
actual=[{k:r[k] for k in ("frame","view","camera")} for r in rows]
assert actual==p["camera_frames"],"Render camera selection differs from preflight"
cuts=[{"start_frame":r["frame"],"view":r["view"],"camera":r["camera"]} for i,r in enumerate(actual) if i==0 or r["camera"]!=actual[i-1]["camera"]]
assert [x["start_frame"] for x in cuts]==[1,19,79,109,162]
assert [x["view"] for x in cuts]==["dual","Alex","dual","Emma","dual"]
report={"diagnostic_pass":True,"frames":len(actual),"cuts":cuts,"camera_frames":actual,"visual_acceptance":False,
        "limitations":"Verifies camera metadata for every rendered frame, not pixel-level occlusion, audio listening or artistic quality."}
(out/"camera-report.json").write_text(json.dumps(report,indent=2))
print("MULTICAM_RESULT",json.dumps({k:v for k,v in report.items() if k!="camera_frames"}))
