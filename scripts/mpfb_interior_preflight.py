"""Read-only reload regression of the integrated dialogue before sharded rendering."""
import bpy,json,hashlib
import numpy as np
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
s=bpy.context.scene
out=Path("preflight");out.mkdir(exist_ok=True)
source=json.loads(Path("hands/report.json").read_text())
assert source["diagnostic_pass"] and len(source["samples"])==369
assert source["closeup_checks"]==113
interior=json.loads(Path("previous/report.json").read_text())
assert interior["diagnostic_pass"] and len(interior["depth_checks"])==369
assert len(interior["camera_checks"])==185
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
        "samples":[],"digit_checks":0,"closeup_checks":0,"min_depth_gap":None}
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
coverage=json.loads(Path("coverage/report.json").read_text())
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
# Recheck all four hands using the same dominant-weight digit subsets.
# Verify room separation and close-up intrusion after reloading the actual candidate.
import re
from bpy_extras.object_utils import world_to_camera_view
update(2)
visible={r:[o for o in s.objects if o.type=="MESH" and not o.hide_render and o.name.startswith(r)] for r in roles}
assert sum(map(len,visible.values()))==16
basis=np.array([tuple(s.camera.matrix_world.to_3x3().col[i].normalized()) for i in range(3)])
room=bpy.data.collections["Original Dialogue Interior"]
assert len(room.objects)==len(interior["set_objects"])
assert {o.name for o in room.objects}=={x["name"] for x in interior["set_objects"]}
def surface(o,with_groups=False):
    e=o.evaluated_get(bpy.context.evaluated_depsgraph_get());m=e.to_mesh()
    try:
        p=np.array([tuple(e.matrix_world@v.co) for v in m.vertices])
        assert len(p) and np.isfinite(p).all()
        m.calc_loop_triangles()
        tri=np.array([tuple(t.vertices) for t in m.loop_triangles],dtype=np.int64)
        if with_groups:
            lookup={g.index:g.name for g in o.vertex_groups}
            dominant=[max(((float(g.weight),lookup.get(g.group,"")) for g in v.groups),default=(0.,""))[1] for v in m.vertices]
            return p,tri,dominant
        return p,tri
    finally:e.to_mesh_clear()
depth_max=max(float((surface(o)[0]@basis[2]).max()) for o in room.objects)
assert abs(depth_max-interior["set_depth_max"])<1e-5
wall=surface(bpy.data.objects["Interior Back Wall"])[0]
for row in camera_rows:
    update(row["frame"]*2)
    ndc=np.array([tuple(world_to_camera_view(s,s.camera,Vector(tuple(v)))) for v in wall])
    lo,hi=ndc.min(0),ndc.max(0)
    assert lo[0]<0 and lo[1]<0 and hi[0]>1 and hi[1]>1 and lo[2]>0 and hi[2]<s.camera.data.clip_end
report["wall_checks"]=185
def digits(p,tri,dominant,side):
    labels=[]
    for name in dominant:
        m=re.fullmatch(r"finger([1-5])[-_]?([123])\."+side,name,re.I)
        labels.append(int(m[1]) if m else 0)
    labels=np.array(labels)
    verts=[Vector(v) for v in p]
    trees={}
    for i in range(1,6):
        ts=tri[np.all(labels[tri]==i,axis=1)]
        assert len(ts)>0,(side,i)
        trees[i]=BVHTree.FromPolygons(verts,ts.tolist(),all_triangles=True,epsilon=0)
    return {f"{i}-{j}":len(trees[i].overlap(trees[j])) for i in range(1,6) for j in range(i+1,6)}
outer=json.loads(Path("outer/report.json").read_text())
assert outer["diagnostic_pass"] and len(outer["samples"])==369
def extra_checks(tick,expected):
    actor_min=float("inf")
    f=tick//2;view=coverage["frames"][f-1]["view"] if tick%2==0 else None
    camera=s.camera
    B=np.array([tuple(camera.matrix_world.to_3x3().col[i].normalized()) for i in range(3)])
    center=B@np.array(camera.matrix_world.translation);w=float(camera.data.ortho_scale)
    counts={}
    for r,obs in visible.items():
        inner_side="L" if r=="Alex" else "R"
        outer_side="R" if r=="Alex" else "L"
        for o in obs:
            if o.name==r:
                p,tri,dom=surface(o,True)
                a=digits(p,tri,dom,inner_side);b=digits(p,tri,dom,outer_side)
                assert a==expected["digit_after"][r],(tick,r,"inner digit mismatch",a)
                assert b==outer["samples"][tick-2]["digit_after"][r],(tick,r,"outer digit mismatch",b)
                counts[r]={"inner":a,"outer":b}
            else:p,tri=surface(o)
            actor_min=min(actor_min,float((p@basis[2]).min()))
            if view in roles and view!=r:
                t=(p@B.T)[tri];lo=t.min(1);hi=t.max(1)
                hh=w*9/16/2;cx,cy,_=center
                hits=(lo[:,0]<=cx+w/2)&(hi[:,0]>=cx-w/2)&(lo[:,1]<=cy+hh)&(hi[:,1]>=cy-hh)
                assert not hits.any(),(tick,o.name,"possible close-up intrusion")
    assert abs(actor_min-interior["depth_checks"][tick-2]["actor_min"])<1e-5,(tick,actor_min)
    gap=actor_min-depth_max
    assert gap>=interior["min_actor_set_depth_gap"]-1e-5
    report["min_depth_gap"]=gap if report["min_depth_gap"] is None else min(gap,report["min_depth_gap"])
    report["digit_checks"]+=4
    if view in roles:report["closeup_checks"]+=1
    return counts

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
    row={"frame":tick/2,"contacts":cs,"oral":oc,"digits":extra_checks(tick,expected)}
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
report["limitations"]="Exact reload comparison of 369 sampled BVH contact counts, all four digit subsets, background depth, 185 camera/wall selections and 113 close-up intrusion checks; not continuous collision, signed penetration, visual acceptance or phoneme synchronization."
save()
print("INTEGRATED_PREFLIGHT",json.dumps({k:v for k,v in report.items() if k!="samples"}),flush=True)
assert len(report["samples"])==369
assert not mismatches,"Saved scene differs from in-memory accepted candidate"
assert all(totals[a+" vs "+b]==0 for a,b in cross)
assert totals==source["after_totals"]
for r in roles:
    assert oral_totals[r].tolist()==np.sum([x["oral_after"][r] for x in source["samples"]],axis=0).tolist()
    assert oral_peaks[r].tolist()==np.max([x["oral_after"][r] for x in source["samples"]],axis=0).tolist()
assert report["digit_checks"]==1476 and report["closeup_checks"]==113
assert report["wall_checks"]==185
report["diagnostic_pass"]=True
save()
