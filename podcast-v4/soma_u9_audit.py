import json,numpy as np
from pathlib import Path
from mathutils.bvhtree import BVHTree
p=Path("u9-variants")
faces=np.load(p/"faces.npy").tolist()
sets=[set(t) for t in faces]
report={}
for name in ("original","finger_neutral","arm_open","combined"):
    frames=np.load(p/(name+".npy"))
    assert frames.shape==(61,18056,3)
    counts=[]
    for v in frames:
        tree=BVHTree.FromPolygons(v.tolist(),faces,all_triangles=True,epsilon=0)
        counts.append(sum(1 for a,b in tree.overlap(tree) if a<b and not sets[a]&sets[b]))
    report[name]=dict(counts=counts,mean=float(np.mean(counts)),peak=max(counts))
assert report["original"]["peak"]==439 and report["original"]["counts"][0]==407
Path("u9-audit.json").write_text(json.dumps(dict(variants=report,collision_acceptance=False),indent=2))
print(json.dumps(report))
