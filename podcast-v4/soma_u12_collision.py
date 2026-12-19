import bpy,json
from pathlib import Path
from mathutils.bvhtree import BVHTree
bpy.ops.wm.open_mainfile(filepath=str(Path("u11-input/u11-armature/soma-u11-armature.blend").resolve()))
scene=bpy.context.scene
obj=bpy.data.objects["SOMA"]
from collections import Counter
rows=[]
baseline=None
persistent=None
all_pairs=set()
def region(tri):
    weights=Counter()
    for i in tri:
        for g in obj.data.vertices[i].groups:
            weights[obj.vertex_groups[g.group].name]+=g.weight
    return weights.most_common(1)[0][0] if weights else "unweighted"

# Compare against the saved pre-armature Basis (not an anatomical neutral pose).
obj.data.calc_loop_triangles()
base_tris=[tuple(p.vertices) for p in obj.data.loop_triangles]
base_verts=[v.co.copy() for v in obj.data.shape_keys.key_blocks["Basis"].data]
tree=BVHTree.FromPolygons(base_verts,base_tris,all_triangles=True,epsilon=0)
basis_pairs={(a,b) for a,b in tree.overlap(tree) if a<b and not set(base_tris[a])&set(base_tris[b])}
for t in range(1,62):
    scene.frame_set(t)
    bpy.context.view_layer.update()
    ev=obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    m=ev.to_mesh()
    try:
        m.calc_loop_triangles()
        verts=[v.co.copy() for v in m.vertices]
        tris=[tuple(p.vertices) for p in m.loop_triangles]
        tree=BVHTree.FromPolygons(verts,tris,all_triangles=True,epsilon=0)
        pairs=sorted({(a,b) for a,b in tree.overlap(tree) if a<b and not set(tris[a]).intersection(tris[b])})
        assert tris==base_tris
        pairs=set(pairs)
        if baseline is None: baseline=pairs.copy()
        persistent=pairs.copy() if persistent is None else persistent & pairs
        all_pairs.update(pairs)
        new=pairs-baseline
        def classify(items):
            return dict(Counter(" / ".join(sorted((region(tris[a]),region(tris[b])))) for a,b in items))
        rows.append(dict(frame=t,new_count=len(new),resolved_count=len(baseline-pairs),regions=classify(pairs),new_regions=classify(new)))
        rows[-1].update(dict(basis_shared=len(pairs & basis_pairs),basis_new=len(pairs-basis_pairs),basis_new_regions=classify(pairs-basis_pairs),frame=t,vertices=len(verts),triangles=len(tris),nonadjacent_overlap_count=len(pairs),examples=sorted(pairs)[:30]))
    finally:
        ev.to_mesh_clear()
assert len(rows)==61 and all(r["vertices"]==18056 and r["triangles"]==36108 for r in rows)
out=Path("u12-collision");out.mkdir(exist_ok=True)
(out/"audit.json").write_text(json.dumps(dict(frames=rows,basis_count=len(basis_pairs),persistent_basis_count=len(persistent & basis_pairs),persistent_count=len(persistent),union_count=len(all_pairs),baseline_count=len(baseline),method="BVH triangle overlap excluding shared vertices; diagnostic only",visual_acceptance=False,collision_acceptance=False),indent=2))
assert all(sum(r["regions"].values())==r["nonadjacent_overlap_count"] and sum(r["new_regions"].values())==r["new_count"] for r in rows)
assert all(r["basis_shared"]+r["basis_new"]==r["nonadjacent_overlap_count"] for r in rows)
assert max(r["nonadjacent_overlap_count"] for r in rows)==312
print("basis",len(basis_pairs),"persistent basis",len(persistent & basis_pairs))
print("baseline",len(baseline),"persistent",len(persistent),"union",len(all_pairs))
