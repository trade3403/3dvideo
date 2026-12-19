import json
from pathlib import Path
import numpy as np
root=Path("soma-continuous-motion")
d=json.loads((root/"continuous-motion-data.json").read_text())
frames=d["frames"]
neutral=frames[len(frames)//2]
base=np.asarray(neutral["vertices"],dtype=np.float64)
rest=np.asarray(neutral["transforms"],dtype=np.float64)
weights=np.asarray(d["weights"],dtype=np.float64)
mapping=np.asarray(d["target_to_public"],dtype=int).reshape(-1)
assert weights.shape==(len(base),len(mapping)),(weights.shape,mapping.shape)
assert np.all(mapping>=0) and np.all(mapping<len(rest))
assert np.allclose(weights.sum(axis=1),1,atol=1e-4)
hom=np.column_stack([base,np.ones(len(base))])
inverse=np.linalg.inv(rest)
metrics=[]
for f in frames:
 current=np.asarray(f["transforms"],dtype=np.float64)
 delta=(current@inverse)[mapping]
 predicted=np.einsum("vb,bij,vj->vi",weights,delta,hom,optimize=True)[:,:3]
 err=np.linalg.norm(predicted-np.asarray(f["vertices"]),axis=1)
 metrics.append(dict(frame=f["frame"],rms=float(np.sqrt(np.mean(err**2))),p99=float(np.quantile(err,.99)),maximum=float(err.max())))
report=dict(representation="public joint transform weighted skinning, no Blender armature yet",frames=metrics,visual_acceptance=False)
(root/"bone-drive-audit.json").write_text(json.dumps(report,indent=2))
print(json.dumps(report,indent=2))
assert all(m["rms"]<=.001 and m["p99"]<=.005 and m["maximum"]<=.02 for m in metrics)
