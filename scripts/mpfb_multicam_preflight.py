"""Read-only reload regression of the integrated dialogue before sharded rendering."""
import bpy,json,hashlib
import numpy as np
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
s=bpy.context.scene
out=Path("preflight");out.mkdir(exist_ok=True)
source=json.loads(Path("interaction/report.json").read_text())
assert source["diagnostic_pass"] and len(source["samples"])==369
assert source["selected_scales"]=={"Alex":.875,"Emma":1.0}
roles={"Alex":("Alex","Alex.short01","Alex.male_casualsuit01"),
       "Emma":("Emma","Emma.long01","Emma.female_casualsuit01")}
names=tuple(n for ns in roles.values() for n in ns)
objects={n:bpy.data.objects[n] for n in names}
oral={r:[bpy.data.objects[r+(".teeth_rigid" if r=="Alex" else ".teeth_contact_baked")],
         bpy.data.objects[r+".tongue_clearance_baked"]] for r in roles}
assert all(o.type=="MESH" and not o.hide_render for o in list(objects.values())+[o for obs in oral.values() for o in obs])
cross=[(a,b) for a in roles["Alex"] for b in roles["Emma"]]
own=[(ns[i],ns[0]) for ns in roles.values() for i in (1,2)]
pairs=cross+own
report={"diagnostic_pass":False,"visual_acceptance":False,"collision_acceptance":False,
        "samples":[],"selected_scales":source["selected_scales"]}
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


def update(tick):
    f,half=divmod(tick,2)
    s.frame_set(f,subframe=.5*half);bpy.context.view_layer.update()

# Independently verify the saved camera schedule at the final render aspect.
coverage=json.loads(Path("previous/report.json").read_text())
assert coverage["diagnostic_pass"] and coverage["reload_camera_checks"]==185
assert len(coverage["frames"])==185
assert all(x["possible_other_triangle_intrusions"]==0 for x in coverage["frames"] if x["view"]!="dual")
s.render.resolution_x=960;s.render.resolution_y=540;s.render.resolution_percentage=100
assert s.render.pixel_aspect_x==s.render.pixel_aspect_y
expected_views=[("dual" if f<=18 or 79<=f<=108 or f>=162 else "Alex" if f<=78 else "Emma") for f in range(1,186)]
assert [x["view"] for x in coverage["frames"]]==expected_views
camera_rows=[]
for row in coverage["frames"]:
    f=row["frame"];assert f==len(camera_rows)+1
    update(f*2)
    assert s.camera and s.camera.name==row["camera"],(f,s.camera.name,row["camera"])
    if row["view"]!="dual":
        camera=s.camera;choice=coverage["candidates"][row["view"]]["chosen"]
        B=np.array([tuple(camera.matrix_world.to_3x3().col[i].normalized()) for i in range(3)])
        assert np.max(np.abs(B@np.array(camera.matrix_world.translation)-choice["center"]))<1e-5
        assert abs(camera.data.ortho_scale-choice["scale"])<1e-5
    camera_rows.append({"frame":f,"view":row["view"],"camera":s.camera.name})
report["camera_frames"]=camera_rows
report["camera_checks"]=len(camera_rows)
save()
topology={}
totals={a+" vs "+b:0 for a,b in pairs}
oral_totals={r:np.zeros(3,dtype=np.int64) for r in roles}
oral_peaks={r:np.zeros(3,dtype=np.int64) for r in roles}
mismatches=[]
for tick in range(2,371):
    update(tick)
    gs={n:geometry(o) for n,o in objects.items()}
    og={r:[geometry(o) for o in oral[r]] for r in roles}
    all_geom={**gs,**{o.name:g for r in roles for o,g in zip(oral[r],og[r])}}
    for n,g in all_geom.items():
        if tick==2:topology[n]=g[3]
        assert topology[n]==g[3],(tick,n,"topology changed")
    cs={a+" vs "+b:contacts(gs[a],gs[b])[0] for a,b in pairs}
    oc={r:[contacts(gs[r],og[r][0])[0],contacts(og[r][0],og[r][1])[0],
           contacts(gs[r],og[r][1])[0]] for r in roles}
    expected=source["samples"][tick-2]
    assert expected["frame"]==tick/2
    row={"frame":tick/2,"contacts":cs,"oral":oc}
    report["samples"].append(row)
    if cs!=expected["after"] or oc!=expected["oral_after"]:
        mismatches.append({"frame":tick/2,"actual":row,"expected_contacts":expected["after"],
                           "expected_oral":expected["oral_after"]})
    for k,v in cs.items():totals[k]+=v
    for r in roles:
        oral_totals[r]+=oc[r];oral_peaks[r]=np.maximum(oral_peaks[r],oc[r])
    if tick%60==0:save()
report["contact_totals"]=totals
report["oral_totals"]={r:v.tolist() for r,v in oral_totals.items()}
report["oral_peaks"]={r:v.tolist() for r,v in oral_peaks.items()}
report["reload_mismatches"]=mismatches
report["limitations"]="Exact reload comparison of 369 sampled BVH contact counts and 185 camera selections; not continuous collision, signed penetration, visual acceptance or phoneme synchronization."
save()
print("INTEGRATED_PREFLIGHT",json.dumps({k:v for k,v in report.items() if k!="samples"}),flush=True)
assert len(report["samples"])==369
assert not mismatches,"Saved scene differs from in-memory accepted candidate"
assert all(totals[a+" vs "+b]==0 for a,b in cross)
assert totals==source["after_totals"]
for r in roles:
    assert oral_totals[r].tolist()==source["oral"][r]["after_total"]
    assert oral_peaks[r].tolist()==source["oral"][r]["after_peak"]
report["diagnostic_pass"]=True
save()
