import bpy,json
from pathlib import Path
from mathutils.bvhtree import BVHTree
bpy.ops.wm.open_mainfile(filepath=str(Path("u11-armature/soma-u11-armature.blend").resolve()))
scene=bpy.context.scene
obj=bpy.data.objects["SOMA"]
rows=[]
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
        rows.append(dict(frame=t,vertices=len(verts),triangles=len(tris),nonadjacent_overlap_count=len(pairs),examples=pairs[:30]))
    finally:
        ev.to_mesh_clear()
assert len(rows)==61 and all(r["vertices"]==18056 and r["triangles"]==36108 for r in rows)
out=Path("u11-collision");out.mkdir(exist_ok=True)
(out/"audit.json").write_text(json.dumps(dict(frames=rows,method="BVH triangle overlap excluding shared vertices; diagnostic only",visual_acceptance=False,collision_acceptance=False),indent=2))
print("overlap counts", [r["nonadjacent_overlap_count"] for r in rows])

counts=[r["nonadjacent_overlap_count"] for r in rows]
assert max(counts)<=312 and sum(counts)/len(counts)<=304.7704918032787+1e-8, counts
