import json,numpy as np
from pathlib import Path
from mathutils.bvhtree import BVHTree
p=Path("u14-variants")
faces=np.load(p/"faces.npy").tolist()
sets=[set(t) for t in faces]
report={}
for name in sorted(x.stem for x in p.glob("*.npy") if x.stem!="faces"):
    frames=np.load(p/(name+".npy"))
    assert frames.shape==(61,18056,3)
    counts=[]
    for v in frames:
        tree=BVHTree.FromPolygons(v.tolist(),faces,all_triangles=True,epsilon=0)
        counts.append(sum(1 for a,b in tree.overlap(tree) if a<b and not sets[a]&sets[b]))
    report[name]=dict(counts=counts,mean=float(np.mean(counts)),peak=max(counts))
assert len(report)==4
assert report["arm"]["peak"]==276
assert report["original"]["peak"]==312 and report["original"]["counts"][0]==306
print("ranking",sorted(report,key=lambda n:(report[n]["mean"],report[n]["peak"])))
Path("u14-audit.json").write_text(json.dumps(dict(variants=report,motion=json.loads((p/'motion.json').read_text()),collision_acceptance=False),indent=2))
print(json.dumps(report))
