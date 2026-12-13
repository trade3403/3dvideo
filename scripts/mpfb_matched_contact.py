"""Matched-frame garment/head and interpersonal contact diagnostics. Read only."""
import bpy, json, hashlib
import numpy as np
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

root=Path.cwd()
out=root/"output";out.mkdir(exist_ok=True)
previous=json.loads((root/"review/report.json").read_text())
assert previous["diagnostic_pass"]
assert json.loads((root/"baseline/report.json").read_text())["diagnostic_pass"]
assert json.loads((root/"candidate/report.json").read_text())["diagnostic_pass"]
roles={"Alex":("Alex","Alex.short01","Alex.male_casualsuit01"),
       "Emma":("Emma","Emma.long01","Emma.female_casualsuit01")}
names=tuple(n for ns in roles.values() for n in ns)
own=[(ns[i],ns[0]) for ns in roles.values() for i in (1,2)]
cross=[(a,b) for a in roles["Alex"] for b in roles["Emma"]]
pairs=own+cross
report={"diagnostic_pass":False,"visual_acceptance":False,"collision_acceptance":False,
        "samples":[],"summary":{}}
def save():
    (out/"report.json").write_text(json.dumps(report,indent=2))
save()
def geometry(o):
    evaluated=o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh=evaluated.to_mesh()
    try:
        mesh.calc_loop_triangles()
        p=np.array([tuple(evaluated.matrix_world@v.co) for v in mesh.vertices])
        t=[tuple(x.vertices) for x in mesh.loop_triangles]
        ids=np.array([x.polygon_index for x in mesh.loop_triangles],dtype=np.int64)
        polygons=tuple(tuple(x.vertices) for x in mesh.polygons)
        assert len(p) and t and np.isfinite(p).all()
        key=(len(p),hashlib.sha256(repr(polygons).encode()).hexdigest())
        b=BVHTree.FromPolygons([Vector(v) for v in p],t,all_triangles=True,epsilon=0)
        return p,ids,polygons,key,b,p.min(0),p.max(0)
    finally:
        evaluated.to_mesh_clear()
def contacts(a,b):
    if np.any(a[6]<b[5]) or np.any(b[6]<a[5]):
        return 0,set()
    hits=a[4].overlap(b[4])
    return len(hits),{(int(a[1][i]),int(b[1][j])) for i,j in hits}
def expr(o):
    keys=o.data.shape_keys.evaluated_get(bpy.context.evaluated_depsgraph_get()).key_blocks
    return {k.name:float(k.value) for k in keys if k.name.startswith("!ex-")}
def closest_vertices(a,b):
    # Upper bound on minimum surface distance, not signed distance.
    kd=KDTree(len(b))
    for i,p in enumerate(b):kd.insert(Vector(p),i)
    kd.balance()
    best=(float("inf"),0,0)
    for i,p in enumerate(a):
        _,j,d=kd.find(Vector(p))
        if d<best[0]:best=(float(d),i,j)
    return {"distance":best[0],"alex_vertex":best[1],"emma_vertex":best[2],
            "alex_world":a[best[1]].tolist(),"emma_world":b[best[2]].tolist()}
def region(g,indices):
    if not indices:return None
    points=g[0][sorted({v for i in indices for v in g[2][i]})]
    return {"min_world":points.min(0).tolist(),"max_world":points.max(0).tolist()}
baseline={}
topology={}
first={}
for mode in ("baseline","candidate"):
    if mode=="candidate":
        bpy.ops.wm.open_mainfile(filepath=str(root/"candidate/head-gesture.blend"))
    scene=bpy.context.scene
    objects={n:bpy.data.objects[n] for n in names}
    assert all(not o.hide_render and o.type=="MESH" for o in objects.values())
    for f in range(1,186):
        scene.frame_set(f);bpy.context.view_layer.update()
        gs={n:geometry(o) for n,o in objects.items()}
        ex={role:expr(objects[role]) for role in roles}
        for n,g in gs.items():
            if mode=="baseline" and f==1:
                topology[n]=g[3];first[n]=g[0].copy()
            assert topology[n]==g[3],(mode,f,n,"topology changed")
            if mode=="candidate" and f==1:
                delta=float(np.linalg.norm(g[0]-first[n],axis=1).max())
                report.setdefault("frame1_geometry_delta",{})[n]=delta
                save()
                assert delta<1e-5,(n,delta)
        hits={pair:contacts(gs[pair[0]],gs[pair[1]]) for pair in pairs}
        near=closest_vertices(gs["Alex"][0],gs["Emma"][0])
        if mode=="baseline":
            baseline[f]=(hits,ex,near)
            continue
        old,old_ex,old_near=baseline[f]
        drift=max(abs(ex[role][k]-v) for role in roles for k,v in old_ex[role].items())
        assert all(ex[role].keys()==old_ex[role].keys() for role in roles)
        assert drift<1e-5,(f,drift)
        row={"frame":f,"expression_drift":drift,"before_nearest_body_vertices":old_near,
             "after_nearest_body_vertices":near,"pairs":{}}
        for a,b in pairs:
            old_count,old_ids=old[(a,b)];count,ids=hits[(a,b)]
            added=ids-old_ids;removed=old_ids-ids
            key=a+" vs "+b
            row["pairs"][key]={"before_triangles":old_count,"after_triangles":count,
                "before_polygon_pairs":len(old_ids),"after_polygon_pairs":len(ids),
                "added_polygon_pairs":len(added),"removed_polygon_pairs":len(removed),
                "added_asset_region":region(gs[a],{i for i,j in added}),
                "added_other_region":region(gs[b],{j for i,j in added})}
        report["samples"].append(row)
        if f%30==0:save()
        if f%30==0 or f==185:print("MATCHED_CONTACT_PROGRESS",f,flush=True)
assert len(report["samples"])==185
review_frames={23}
for a,b in pairs:
    key=a+" vs "+b
    rows=[(x["frame"],x["pairs"][key]) for x in report["samples"]]
    best=max(rows,key=lambda x:x[1]["added_polygon_pairs"])
    totals={k:sum(x[1][k] for x in rows) for k in
        ("before_triangles","after_triangles","before_polygon_pairs","after_polygon_pairs",
         "added_polygon_pairs","removed_polygon_pairs")}
    result={**totals,"peak_added_frame":best[0],"peak_added":best[1]["added_polygon_pairs"],
            "frames_with_new_pairs":sum(x[1]["added_polygon_pairs"]>0 for x in rows)}
    if (a,b) in own:
        expected=previous["characters"][b][a]["total_pairs"]
        result["prior_triangle_total"]=expected
        result["prior_total_delta"]=totals["after_triangles"]-expected
    report["summary"][key]=result
    print("MATCHED_CONTACT_PAIR",key,json.dumps(result),flush=True)
near=min(report["samples"],key=lambda x:x["after_nearest_body_vertices"]["distance"])
report["closest_candidate_body_vertices"]={"frame":near["frame"],**near["after_nearest_body_vertices"]}
review_frames.add(near["frame"])
worst=max(report["samples"],key=lambda x:sum(x["pairs"][a+" vs "+b]["added_polygon_pairs"] for a,b in own))
review_frames.add(worst["frame"])
worst_cross=max(report["samples"],key=lambda x:sum(x["pairs"][a+" vs "+b]["after_polygon_pairs"] for a,b in cross))
review_frames.add(worst_cross["frame"])
report["diagnostic_pass"]=True
report["limitations"]="Matched speech frames before arm/head gestures versus after; no mesh edits. Polygon-pair identities stable by topology check but intersection counts depend on tessellation and are not penetration depths. Nearest vertices are an upper bound on surface distance, not proof of separation. Cross-role scope body/hair/clothes only. No visual or collision acceptance."
save()
print("MATCHED_CONTACT_NEAREST",json.dumps(report["closest_candidate_body_vertices"]),flush=True)
scene=bpy.context.scene
scene.render.engine="CYCLES";scene.cycles.device="CPU";scene.cycles.samples=16;scene.cycles.use_denoising=True
scene.render.resolution_x=1280;scene.render.resolution_y=720;scene.render.resolution_percentage=100
scene.render.image_settings.file_format="PNG"
for f in sorted(review_frames):
    scene.frame_set(f);bpy.context.view_layer.update()
    scene.render.filepath=str(out/f"matched-review-{f:03d}.png")
    bpy.ops.render.render(write_still=True)
