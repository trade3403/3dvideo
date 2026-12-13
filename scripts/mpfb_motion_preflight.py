"""Guard the repaired scene at integer and half frames before expensive preview."""
import bpy, json, hashlib
import numpy as np
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
s=bpy.context.scene
out=Path("preflight");out.mkdir(exist_ok=True)
source=json.loads(Path("previous/report.json").read_text())
assert source["diagnostic_pass"] and len(source["samples"])==185
assert source["selected_scale"]==.875
roles={"Alex":("Alex","Alex.short01","Alex.male_casualsuit01"),
       "Emma":("Emma","Emma.long01","Emma.female_casualsuit01")}
names=tuple(n for ns in roles.values() for n in ns)
objects={n:bpy.data.objects[n] for n in names}
assert all(o.type=="MESH" and not o.hide_render for o in objects.values())
cross=[(a,b) for a in roles["Alex"] for b in roles["Emma"]]
own=[(ns[i],ns[0]) for ns in roles.values() for i in (1,2)]
pairs=cross+own
assert all(source["after_totals"][a+" vs "+b]==0 for a,b in cross)
report={"diagnostic_pass":False,"visual_acceptance":False,"collision_acceptance":False,
        "samples":[],"integer_samples":185,"half_samples":184}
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

topology={}
cross_totals={a+" vs "+b:0 for a,b in cross}
integer_own={a+" vs "+b:0 for a,b in own}
half_own=integer_own.copy()
for tick in range(2,371):
    f,half=divmod(tick,2)
    s.frame_set(f,subframe=.5*half);bpy.context.view_layer.update()
    gs={n:geometry(o) for n,o in objects.items()}
    for n,g in gs.items():
        if tick==2:topology[n]=g[3]
        assert topology[n]==g[3],(f,half,n,"topology changed")
    cs={a+" vs "+b:contacts(gs[a],gs[b])[0] for a,b in pairs}
    for k in cross_totals:cross_totals[k]+=cs[k]
    target=half_own if half else integer_own
    for k in target:target[k]+=cs[k]
    if not half:
        expected=source["samples"][f-1]
        assert expected["frame"]==f
        assert cs==expected["after"],(f,cs,expected["after"])
    row={"frame":f+.5*half,"contacts":cs}
    report["samples"].append(row)
    if tick%60==0:save()
    if any(cs[k] for k in cross_totals):
        print("PREVIEW_CROSS_CONTACT",json.dumps(row),flush=True)
        save()
report["cross_totals"]=cross_totals
report["integer_own_totals"]=integer_own
report["half_own_totals"]=half_own
report["limitations"]="Integer and half-frame BVH surface overlap only. Does not rule out containment, between-sample collisions or self-intersections. No scene changes or visual acceptance."
save()
print("MOTION_PREFLIGHT",json.dumps({k:v for k,v in report.items() if k!="samples"}),flush=True)
assert len(report["samples"])==369
assert not any(cross_totals.values()),cross_totals
assert all(integer_own[k]==source["after_totals"][k] for k in integer_own)
report["diagnostic_pass"]=True
save()
