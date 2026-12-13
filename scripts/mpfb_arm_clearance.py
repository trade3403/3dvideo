"""Bounded first-pulse Alex arm amplitude repair; preserve all other motion."""
import bpy, math, json, hashlib
import numpy as np
from pathlib import Path
from mathutils import Vector, Quaternion
from mathutils.bvhtree import BVHTree
s=bpy.context.scene
out=Path("output");out.mkdir(exist_ok=True)
prior=json.loads(Path("matched/report.json").read_text())
assert prior["diagnostic_pass"] and len(prior["samples"])==185
assert json.loads(Path("candidate/report.json").read_text())["diagnostic_pass"]
roles={"Alex":("Alex","Alex.short01","Alex.male_casualsuit01"),
       "Emma":("Emma","Emma.long01","Emma.female_casualsuit01")}
names=tuple(n for ns in roles.values() for n in ns)
objects={n:bpy.data.objects[n] for n in names}
cross=[(a,b) for a in roles["Alex"] for b in roles["Emma"]]
own=[(ns[i],ns[0]) for ns in roles.values() for i in (1,2)]
pairs=cross+own
rigs={r:next(m.object for m in objects[r].modifiers if m.type=="ARMATURE") for r in roles}
bone=rigs["Alex"].pose.bones["upperarm01.L"]
assert bone.rotation_mode=="QUATERNION" and not bone.constraints
oral={r:[bpy.data.objects[r+(".teeth_rigid" if r=="Alex" else ".teeth_contact_baked")],
         bpy.data.objects[r+".tongue_clearance_baked"]] for r in roles}
report={"diagnostic_pass":False,"visual_acceptance":False,"collision_acceptance":False,
        "trials":[],"samples":[]}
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

def update(f):
    s.frame_set(f);bpy.context.view_layer.update()
def points(o):
    evaluated=o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh=evaluated.to_mesh()
    try:
        p=np.array([tuple(evaluated.matrix_world@v.co) for v in mesh.vertices])
        assert len(p) and np.isfinite(p).all()
        return p
    finally:
        evaluated.to_mesh_clear()
def pulse(f):
    return math.sin(math.pi*(f-7)/36)**2 if 7<f<43 else 0.
def snapshot():
    gs={n:geometry(o) for n,o in objects.items()}
    cs={a+" vs "+b:contacts(gs[a],gs[b])[0] for a,b in pairs}
    return gs,cs
def dist(a,b):
    assert a.shape==b.shape
    return float(np.linalg.norm(a-b,axis=1).max())
base={}
topology={}
for f in range(1,186):
    update(f)
    gs,cs=snapshot()
    for n,g in gs.items():
        if f==1:topology[n]=g[3]
        assert topology[n]==g[3],(f,n)
    old=prior["samples"][f-1]
    assert old["frame"]==f
    for k,v in cs.items():
        assert v==old["pairs"][k]["after_triangles"],(f,k,v,old["pairs"][k]["after_triangles"])
    if any(cs[a+" vs "+b] for a,b in cross):
        assert 7<f<43,(f,"cross contact outside target pulse")
    heads={r:(rigs[r].matrix_world@rigs[r].pose.bones["head"].matrix).copy() for r in roles}
    face=np.where(gs["Alex"][0][:,2]>=heads["Alex"].translation.z)[0]
    assert len(face)>100
    base[f]={"q":bone.rotation_quaternion.copy(),"points":{n:g[0] for n,g in gs.items()},
             "contacts":cs,"face":face,"head":heads,
             "oral":{r:[points(o) for o in oral[r]] for r in roles},
             "expr":{r:expr(objects[r]) for r in roles}}
assert sum(x["contacts"]["Alex vs Emma"] for x in base.values())==1260
assert sum(x["contacts"]["Alex.male_casualsuit01 vs Emma"] for x in base.values())==40
def corrected(f,scale):
    return base[f]["q"]@Quaternion((0,0,1),math.radians(9)*(scale-1)*pulse(f))
selected=None
# Search from largest retained amplitude downwards; only the first pulse changes.
for scale in (.875,.75,.625,.5,.375,.25,.125,0.):
    totals={a+" vs "+b:0 for a,b in cross}
    own_delta={a+" vs "+b:0 for a,b in own}
    face_drift=0.
    for f in range(8,43):
        update(f)
        bone.rotation_quaternion=corrected(f,scale)
        bpy.context.view_layer.update()
        gs,cs=snapshot()
        assert all(gs[n][3]==topology[n] for n in names)
        for k in totals:totals[k]+=cs[k]
        for k in own_delta:own_delta[k]+=cs[k]-base[f]["contacts"][k]
        face=base[f]["face"]
        face_drift=max(face_drift,dist(gs["Alex"][0][face],base[f]["points"]["Alex"][face]))
    trial={"scale":scale,"peak_degrees":9*scale,"cross_totals":totals,
           "own_contact_total_delta":own_delta,"face_drift":face_drift}
    report["trials"].append(trial);save()
    print("ARM_CLEARANCE_TRIAL",json.dumps(trial),flush=True)
    if not any(totals.values()) and face_drift<1e-5:
        selected=scale
        break
assert selected is not None,"No collision-free sampled first-pulse amplitude"
report["selected_scale"]=selected
report["selected_peak_degrees"]=9*selected
# Key only the affected bone and interval, preserving its copied action and all other channels.
update(1)
assert rigs["Alex"].animation_data and rigs["Alex"].animation_data.action
rigs["Alex"].animation_data.action=rigs["Alex"].animation_data.action.copy()
for f in range(8,43):
    update(f)
    bone.rotation_quaternion=corrected(f,selected)
    bone.keyframe_insert(data_path="rotation_quaternion",frame=f,group=bone.name)
maxima={"face_drift":0.,"expression_drift":0.,"oral_drift":0.,
        "head_matrix_drift":0.,"emma_geometry_drift":0.,"outside_geometry_drift":0.,
        "alex_body_change":0.}
before_totals={k:0 for k in base[1]["contacts"]}
after_totals=before_totals.copy()
for f in range(1,186):
    update(f)
    gs,cs=snapshot();old=base[f]
    assert all(gs[n][3]==topology[n] for n in names)
    changes={n:dist(gs[n][0],old["points"][n]) for n in names}
    face=old["face"]
    maxima["face_drift"]=max(maxima["face_drift"],dist(gs["Alex"][0][face],old["points"]["Alex"][face]))
    maxima["alex_body_change"]=max(maxima["alex_body_change"],changes["Alex"])
    maxima["emma_geometry_drift"]=max(maxima["emma_geometry_drift"],*(changes[n] for n in roles["Emma"]))
    if not 7<f<43:
        maxima["outside_geometry_drift"]=max(maxima["outside_geometry_drift"],*changes.values())
    for r in roles:
        values=expr(objects[r]);assert values.keys()==old["expr"][r].keys()
        maxima["expression_drift"]=max(maxima["expression_drift"],*(abs(v-old["expr"][r][k]) for k,v in values.items()))
        mat=rigs[r].matrix_world@rigs[r].pose.bones["head"].matrix
        maxima["head_matrix_drift"]=max(maxima["head_matrix_drift"],*(abs(mat[i][j]-old["head"][r][i][j]) for i in range(4) for j in range(4)))
        maxima["oral_drift"]=max(maxima["oral_drift"],*(dist(points(o),p) for o,p in zip(oral[r],old["oral"][r])))
    for k,v in cs.items():
        before_totals[k]+=old["contacts"][k];after_totals[k]+=v
    report["samples"].append({"frame":f,"before":old["contacts"],"after":cs,"geometry_change":changes})
    if f%30==0:save()
report["before_totals"]=before_totals
report["after_totals"]=after_totals
report["maxima"]=maxima
save()
print("ARM_CLEARANCE_RESULT",json.dumps({k:v for k,v in report.items() if k not in ("samples","trials")}),flush=True)
assert all(after_totals[a+" vs "+b]==0 for a,b in cross),after_totals
assert all(v<1e-5 for k,v in maxima.items() if k!="alex_body_change"),maxima
assert maxima["alex_body_change"]>.001
# Intrapersonal contact changes are explicitly reported, not passed as no penetration.
report["limitations"]="Integer-frame bounded first pulse amplitude search; zero BVH cross pairs does not rule out containment/subframe collisions. Own clothing/hair contacts remain diagnostic; no visual or naturalness acceptance. Scale zero if selected removes first pulse only. Second pulse and all other channels preserved."
s.render.engine="CYCLES";s.cycles.device="CPU";s.cycles.samples=16;s.cycles.use_denoising=True
s.render.resolution_x=1280;s.render.resolution_y=720;s.render.resolution_percentage=100
s.render.image_settings.file_format="PNG"
for f in (24,25,65):
    update(f);s.render.filepath=str(out/f"arm-clearance-{f:03d}.png");bpy.ops.render.render(write_still=True)
update(13);bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str((out/"arm-clearance.blend").resolve()))
report["diagnostic_pass"]=True
save()
