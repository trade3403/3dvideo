"""Bounded dialogue head gesture with attachment and oral-contact regression."""
import bpy,math,json
import numpy as np
from pathlib import Path
from mathutils import Quaternion,Vector,Matrix
from mathutils.bvhtree import BVHTree
s=bpy.context.scene;out=Path("output");out.mkdir(exist_ok=True)
assert json.loads(Path("previous/report.json").read_text())["diagnostic_pass"]
def update(f):
    s.frame_set(f);bpy.context.view_layer.update()
def geom(o):
    e=o.evaluated_get(bpy.context.evaluated_depsgraph_get());m=e.to_mesh()
    try:
        m.calc_loop_triangles()
        p=np.array([tuple(e.matrix_world@v.co) for v in m.vertices])
        t=[tuple(x.vertices) for x in m.loop_triangles]
        assert len(p) and t and np.isfinite(p).all()
        return p,t
    finally:e.to_mesh_clear()
def tree(g):
    p,t=g
    return BVHTree.FromPolygons([Vector(v) for v in p],t,all_triangles=True,epsilon=0)
def contacts(g):
    b,d,t=[tree(x) for x in g]
    return [len(b.overlap(d)),len(d.overlap(t)),len(b.overlap(t))]
def expr(body):
    keys=body.data.shape_keys.evaluated_get(bpy.context.evaluated_depsgraph_get()).key_blocks
    return {k.name:float(k.value) for k in keys if k.name.startswith("!ex-")}
def anchor(rig,bone):
    return rig.matrix_world@bone.matrix@Matrix.Translation((0,bone.length,0))
def pulse(f,a,b):
    return math.sin(math.pi*(f-a)/(b-a))**2 if a<f<b else 0.
report={"diagnostic_pass":False,"visual_acceptance":False,"collision_acceptance":False,"production_rig":False,"characters":{}}
items={}
for role in ("Alex","Emma"):
    body=bpy.data.objects[role];rig=next(m.object for m in body.modifiers if m.type=="ARMATURE")
    bone=rig.pose.bones["head"]
    assert not bone.constraints
    teeth=bpy.data.objects[role+(".teeth_rigid" if role=="Alex" else ".teeth_contact_baked")]
    tongue=bpy.data.objects[role+".tongue_clearance_baked"]
    items[role]=(body,rig,bone,teeth,tongue)
baseline={}
for f in range(1,186):
    update(f);baseline[f]={}
    for role,(body,rig,bone,teeth,tongue) in items.items():
        g=[geom(o) for o in (body,teeth,tongue)]
        baseline[f][role]=(g,contacts(g),expr(body),bone.matrix_basis.copy(),anchor(rig,bone))
# Alex's rigid teeth use a separate baked world-space armature.
# Preserve the 33 island bone actions and transform the entire dental
# rig AND mesh by the same head delta via a shared parent.
body,rig,bone,teeth,tongue=items["Alex"]
dental=next(m.object for m in teeth.modifiers if m.type=="ARMATURE")
assert dental!=rig and teeth.parent is None and dental.parent is None
assert len(dental.pose.bones)==33
assert not teeth.animation_data or not teeth.animation_data.action
# Original object transforms are expected to be constant; bone actions
# remain untouched. Compensate the original head motion at every frame
# using an animated intermediate object, not per-island shape baking.
update(1)
mesh_world=teeth.matrix_world.copy();rig_world=dental.matrix_world.copy()
for f in range(1,186):
    update(f)
    for obj,mat in ((teeth,mesh_world),(dental,rig_world)):
        assert max(abs(obj.matrix_world[i][j]-mat[i][j]) for i in range(4) for j in range(4))<1e-6
carrier=bpy.data.objects.new("Alex.TeethHeadCarrier",None);s.collection.objects.link(carrier)
carrier.parent=rig;carrier.parent_type="BONE";carrier.parent_bone=bone.name
carrier.matrix_parent_inverse=Matrix.Identity(4)
carrier.rotation_mode="QUATERNION"
for obj,mat in ((teeth,mesh_world),(dental,rig_world)):
    obj.parent=carrier;obj.matrix_parent_inverse=Matrix.Identity(4);obj.matrix_basis=mat
previous_q=None
for f in range(1,186):
    update(f)
    inv=baseline[f]["Alex"][4].inverted()
    carrier.matrix_basis=inv
    q=carrier.rotation_quaternion.copy()
    if previous_q is not None and q.dot(previous_q)<0:
        q.negate();carrier.rotation_quaternion=q
    previous_q=q.copy()
    for prop in ("location","rotation_quaternion","scale"):
        carrier.keyframe_insert(data_path=prop,frame=f)
migration_error=0.
for f in range(1,186):
    update(f);p,t=geom(teeth);old=baseline[f]["Alex"][0][1]
    assert t==old[1]
    migration_error=max(migration_error,float(np.linalg.norm(p-old[0],axis=1).max()))
print("ALEX_TEETH_CARRIER",json.dumps({"migration_error":migration_error,"island_bones":len(dental.pose.bones)}))
assert migration_error<1e-5
report["alex_teeth_carrier_migration_error"]=migration_error
for role,(body,rig,bone,teeth,tongue) in items.items():
    if rig.animation_data and rig.animation_data.action:
        rig.animation_data.action=rig.animation_data.action.copy()
    bone.rotation_mode="QUATERNION"
    for f in range(1,186):
        update(f);bone.matrix_basis=baseline[f][role][3]
        nod=pulse(f,15,38)+.65*pulse(f,110,142) if role=="Alex" else pulse(f,25,52)+.65*pulse(f,120,151)
        turn=pulse(f,55,85) if role=="Alex" else pulse(f,150,180)
        bone.rotation_quaternion=bone.rotation_quaternion@Quaternion((1,0,0),math.radians(4)*nod)@Quaternion((0,0,1),math.radians(3)*turn)
        bone.keyframe_insert(data_path="rotation_quaternion",frame=f,group=bone.name)
for role,(body,rig,bone,teeth,tongue) in items.items():
    rows=[];drift=0.;motion=0.;errors=[0.,0.];body_motion=0.
    for f in range(1,186):
        update(f);old,base,values,_,a=baseline[f][role]
        current=[geom(o) for o in (body,teeth,tongue)]
        transform=anchor(rig,bone)@a.inverted()
        for i in (1,2):
            assert current[i][1]==old[i][1]
            expected=np.array([tuple(transform@Vector(v)) for v in old[i][0]])
            errors[i-1]=max(errors[i-1],float(np.linalg.norm(current[i][0]-expected,axis=1).max()))
            motion=max(motion,float(np.linalg.norm(current[i][0]-old[i][0],axis=1).max()))
        body_motion=max(body_motion,float(np.linalg.norm(current[0][0]-old[0][0],axis=1).max()))
        now=expr(body);drift=max(drift,max(abs(now[k]-v) for k,v in values.items()))
        c=contacts(current)
        rows.append({"frame":f,"before":base,"after":c})
    b=np.array([r["before"] for r in rows]);c=np.array([r["after"] for r in rows])
    result={"attachment_follow_error":errors,"attachment_motion":motion,"body_motion":body_motion,"expression_drift":drift,"baseline_totals":b.sum(0).tolist(),"candidate_totals":c.sum(0).tolist(),"baseline_peaks":b.max(0).tolist(),"candidate_peaks":c.max(0).tolist(),"frames_with_increased_contacts":int(np.any(c>b,axis=1).sum()),"samples":rows}
    report["characters"][role]=result
    (out/"report.json").write_text(json.dumps(report,indent=2))
    print("HEAD_GESTURE_ROLE",role,json.dumps({k:v for k,v in result.items() if k!="samples"}))
    assert drift<1e-5 and max(errors)<1e-5 and motion>.0001 and body_motion>.0001
    # Existing contact counts are diagnostic, not penetration depths.
    # Require no new contact category and no aggregate/peak regression.
    assert np.all(c.sum(0)<=b.sum(0)) and np.all(c.max(0)<=b.max(0)),result
s.render.engine="CYCLES";s.cycles.device="CPU";s.cycles.samples=16;s.cycles.use_denoising=True
s.render.resolution_x=960;s.render.resolution_y=540;s.render.resolution_percentage=100
s.render.image_settings.file_format="PNG"
for f in (1,28,69,129,165,185):
    update(f);s.render.filepath=str(out/f"head-gesture-{f:03d}.png");bpy.ops.render.render(write_still=True)
report["diagnostic_pass"]=True
report["limitations"]="Manual bounded head gesture windows, integer frames only. BVH contact pairs not signed penetration; no garment collision, phoneme sync, visual or production rig acceptance."
(out/"report.json").write_text(json.dumps(report,indent=2))
update(13);bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str((out/"head-gesture.blend").resolve()))
