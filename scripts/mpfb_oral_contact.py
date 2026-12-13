"""Surface intersection diagnostics for the verified 185-frame oral candidate."""
import bpy
import numpy as np
import json
from pathlib import Path
from mathutils.bvhtree import BVHTree
out=Path("output");out.mkdir(exist_ok=True)
s=bpy.context.scene
def geometry(obj,dg):
    e=obj.evaluated_get(dg);m=e.to_mesh()
    try:
        v=[e.matrix_world@p.co for p in m.vertices]
        m.calc_loop_triangles()
        tri=[tuple(t.vertices) for t in m.loop_triangles]
        assert v and tri and np.isfinite(np.asarray(v)).all(),obj.name
        return BVHTree.FromPolygons(v,tri,all_triangles=True,epsilon=0),len(v),len(tri)
    finally:e.to_mesh_clear()
report={"frames":185,"surface_intersection_diagnostic":True,"collision_acceptance":False,"visual_acceptance":False,"characters":{}}
for role in ("Alex","Emma"):
    objs={k:bpy.data.objects[n] for k,n in {"body":role,"teeth":role+".teeth_rigid","tongue":role+".tongue01"}.items()}
    assert all(not o.hide_render for o in objs.values())
    rows=[]
    for f in range(1,186):
        s.frame_set(f);bpy.context.view_layer.update()
        dg=bpy.context.evaluated_depsgraph_get()
        meshes={k:geometry(o,dg) for k,o in objs.items()}
        keys=objs["body"].data.shape_keys.evaluated_get(dg).key_blocks
        counts={}
        for a,b in (("teeth","tongue"),("body","teeth"),("body","tongue")):
            pairs=meshes[a][0].overlap(meshes[b][0])
            counts[a+"_"+b]={"triangle_pairs":len(pairs),"unique_a":len({p[0] for p in pairs}),"unique_b":len({p[1] for p in pairs})}
        rows.append({"frame":f,"jawOpen":float(keys["!ex-jawOpen"].value),"mouthClose":float(keys["!ex-mouthClose"].value),"counts":counts,"topology":{k:list(v[1:]) for k,v in meshes.items()}})
    assert len(rows)==185
    summary={}
    for k in rows[0]["counts"]:
        worst=max(rows,key=lambda r:r["counts"][k]["triangle_pairs"])
        summary[k]={"worst_frame":worst["frame"],"max_pairs":worst["counts"][k]["triangle_pairs"],"frames_with_overlap":sum(r["counts"][k]["triangle_pairs"]>0 for r in rows)}
    report["characters"][role]={"summary":summary,"samples":rows}
report["diagnostic_pass"]=True
report["limitations"]="BVH triangle surface overlap, not signed penetration depth; body includes internal oral surfaces; contact may be intentional. No collision-free assertion."
(out/"report.json").write_text(json.dumps(report,indent=2))
print("ORAL_CONTACT_SUMMARY",json.dumps({r:v["summary"] for r,v in report["characters"].items()}))
