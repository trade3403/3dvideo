"""Bounded dialogue gesture candidate: arms only, protect world-baked oral geometry."""
import bpy, math, json
import numpy as np
from pathlib import Path
from mathutils import Quaternion
s=bpy.context.scene;out=Path("output");out.mkdir(exist_ok=True)
source=json.loads(Path("previous/report.json").read_text())
assert source["diagnostic_pass"] and source["frames_worse"]==0
def update(f):
    s.frame_set(f);bpy.context.view_layer.update()
def points(o):
    e=o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return np.array([tuple(e.matrix_world@v.co) for v in e.data.vertices])
def expressions(o):
    k=o.data.shape_keys.evaluated_get(bpy.context.evaluated_depsgraph_get()).key_blocks
    return {x.name:float(x.value) for x in k if x.name.startswith("!ex-")}
def pulse(f,lo,hi):
    if not lo<f<hi:return 0.
    return math.sin(math.pi*(f-lo)/(hi-lo))**2
roles=("Alex","Emma")
items={}
for role in roles:
    body=bpy.data.objects[role]
    rig=next(m.object for m in body.modifiers if m.type=="ARMATURE")
    bone=rig.pose.bones["upperarm01.L"]
    assert not bone.constraints
    items[role]=(body,rig,bone)
# Record evaluated baseline before modifying any actions. World-baked mouth
# attachments cannot follow head motion, so do not animate spine or head.
baseline={}
for f in range(1,186):
    update(f);baseline[f]={}
    for role,(body,rig,bone) in items.items():
        p=points(body);top=p[:,2].max();height=top-p[:,2].min()
        head=np.where(p[:,2]>top-.145*height)[0]
        baseline[f][role]=(p,head,expressions(body),bone.matrix_basis.copy(),tuple(bone.tail))
for role,(body,rig,bone) in items.items():
    if rig.animation_data and rig.animation_data.action:
        rig.animation_data.action=rig.animation_data.action.copy()
    # Preserve the baseline local transform every frame, adding a modest
    # rotation about the same local axis as the prior 15-degree stress test.
    bone.rotation_mode="QUATERNION"
    for f in range(1,186):
        update(f);bone.matrix_basis=baseline[f][role][3]
        env=(pulse(f,7,43)+.65*pulse(f,48,82)) if role=="Alex" else (pulse(f,100,146)+.6*pulse(f,149,180))
        bone.rotation_quaternion=bone.rotation_quaternion@Quaternion((0,0,1),math.radians(9)*env)
        bone.keyframe_insert(data_path="rotation_quaternion",frame=f,group=bone.name)
# Identify leakage on the original source mesh using the armature's actual
# deform weights. Remove only the animated arm subtree weights above a
# conservative head boundary; transfer removed weights to the existing
# strongest non-arm deform group so total weight is preserved.
weight_report={}
for role,(body,rig,bone) in items.items():
    update(1)
    assert body.data.users==1
    arm_names={bone.name}|{b.name for b in bone.children_recursive}
    arm_names={n for n in arm_names if rig.data.bones[n].use_deform}
    deform_names={b.name for b in rig.data.bones if b.use_deform}
    vg={g.index:g for g in body.vertex_groups}
    # Use source rest coordinates, not evaluated vertex indices: topology
    # may differ after the mask/subdivision modifiers.
    coords=np.array([tuple(body.matrix_world@v.co) for v in body.data.vertices])
    top=coords[:,2].max();height=top-coords[:,2].min()
    boundary=top-.17*height
    changed=[]
    for v in body.data.vertices:
        if coords[v.index,2]<=boundary:continue
        weights=[(vg[g.group],float(g.weight)) for g in v.groups if g.group in vg]
        removed=[(g,w) for g,w in weights if g.name in arm_names and w>0]
        if not removed:continue
        remaining=[(g,w) for g,w in weights if g.name in deform_names and g.name not in arm_names and w>0]
        assert remaining,(role,v.index)
        # Preserve the baseline blend rather than arbitrarily choosing a head bone.
        total=sum(w for g,w in remaining);lost=sum(w for g,w in removed)
        for g,w in remaining:g.add([v.index],w*(1+lost/total),"REPLACE")
        for g,w in removed:g.remove([v.index])
        changed.append({"vertex":v.index,"removed_weight":lost})
    weight_report[role]={"head_boundary_world_z":float(boundary),"changed_vertices":len(changed),"max_removed_weight":max((x["removed_weight"] for x in changed),default=0.),"vertices":changed}
    bpy.context.view_layer.update()
# Baseline was recorded before weight edits. Strict original head drift
# remains the acceptance criterion; if redistribution changes the neutral
# geometry or a different leakage mechanism exists, fail with diagnostics.
(out/"weight-diagnostic.json").write_text(json.dumps(weight_report,indent=2))
print("GESTURE_WEIGHT_DIAGNOSTIC",json.dumps({r:{k:v for k,v in x.items() if k!="vertices"} for r,x in weight_report.items()}))
report={"diagnostic_pass":False,"visual_acceptance":False,"collision_acceptance":False,"production_rig":False,"characters":{}}
for role,(body,rig,bone) in items.items():
    max_head=drift=motion=0.;samples=[]
    for f in range(1,186):
        update(f);p=points(body);before,head,expr,_,tail=baseline[f][role]
        assert p.shape==before.shape and np.isfinite(p).all()
        delta=np.linalg.norm(p-before,axis=1)
        max_head=max(max_head,float(delta[head].max()))
        motion=max(motion,float(delta.max()))
        now=expressions(body);drift=max(drift,max(abs(now[k]-v) for k,v in expr.items()))
        samples.append({"frame":f,"max_body_delta":float(delta.max()),"head_delta":float(delta[head].max()),"arm_tail_delta":float(np.linalg.norm(np.array(bone.tail)-np.array(tail)))})
    (out/f"gesture-{role}-metrics.json").write_text(json.dumps({"head_geometry_drift":max_head,"source_expression_drift":drift,"max_body_displacement":motion,"samples":samples},indent=2))
    assert max_head<1e-5 and drift<1e-5 and motion>.001,(role,max_head,drift,motion)
    report["characters"][role]={"head_geometry_drift":max_head,"source_expression_drift":drift,"max_body_displacement":motion,"samples":samples}
s.render.engine="CYCLES";s.cycles.device="CPU";s.cycles.samples=16;s.cycles.use_denoising=True
s.render.resolution_x=960;s.render.resolution_y=540;s.render.resolution_percentage=100
s.render.image_settings.file_format="PNG"
for f in (1,25,65,123,164,185):
    update(f);s.render.filepath=str(out/f"gesture-{f:03d}.png");bpy.ops.render.render(write_still=True)
report["diagnostic_pass"]=True
report["limitations"]="Single upper arm per character, fixed dialogue timing, no head/spine movement, no garment collision or naturalness acceptance. World-baked oral assets need head-local attachment before head motion."
(out/"report.json").write_text(json.dumps(report,indent=2))
print("GESTURE_SUMMARY",json.dumps({r:{k:v for k,v in x.items() if k!="samples"} for r,x in report["characters"].items()}))
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str((out/"gesture-candidate.blend").resolve()))
