"""Baseline pose and motion-quality audit on the accepted grounded stage candidate.
Read-only with respect to the scene: no keyframes or transforms are authored.
Seven diagnostic stills are rendered; no full animation or audio is approved.
"""
import bpy,json,hashlib,math
from pathlib import Path
import numpy as np

out=Path("output").resolve();out.mkdir(exist_ok=True)
def sha(p):
    with open(p,"rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def read(p):return json.loads(Path(p).read_text())
placement=read("placement/report.json")
timeline=read("story/timeline.json")
source=Path("placement/trio-stage-grounded-diagnostic.blend")
assert placement["diagnostic_pass"] and placement["candidate_saved"]
assert placement["sample_count"]==placement["exact_baseline_matches"]==placement["exact_reloaded_state_matches"]==placement["dental_regression_samples"]==1439
assert sha(source)==placement["blend_sha256"]==sha(bpy.data.filepath)
assert sha("story/timeline.json")==placement["timeline_sha256"]
assert sha("story/dialogue.wav")==placement["audio_sha256"]
assert not any(placement[k] for k in ("ready_for_render","visual_acceptance","new_asset_accepted","original_rigidity_gate_pass","original_zero_overlap_gate_waived"))
s=bpy.context.scene
assert s.frame_end==720 and s.render.fps==24
roles=("Alex","Emma")
bodies={r:bpy.data.objects[r] for r in roles}
rigs={r:next(m.object for m in bodies[r].modifiers if m.type=="ARMATURE") for r in roles}
assert len([o for o in s.objects if o.type=="MESH" and o.name.startswith("Robot.")])==27
assert len(timeline["cues"])==720 and len(timeline["lines"])==6

def action_info(owner):
    ad=getattr(owner,"animation_data",None)
    action=getattr(ad,"action",None) if ad else None
    if action is None:return {"action":None,"legacy_fcurves":[]}
    curves=[]
    try:
        for fc in action.fcurves:
            pts=list(fc.keyframe_points)
            curves.append({"path":fc.data_path,"index":fc.array_index,"keys":len(pts),
                "frame_min":min((float(x.co.x) for x in pts),default=None),
                "frame_max":max((float(x.co.x) for x in pts),default=None),
                "interpolation":sorted({x.interpolation for x in pts})})
    except Exception:
        pass
    return {"action":action.name,"legacy_fcurves":curves,
            "layers":len(getattr(action,"layers",[])),"slots":len(getattr(action,"slots",[]))}

def bone_category(name):
    n=name.lower()
    for key,terms in (
        ("shoulder",("clavicle","shoulder")),
        ("upper_arm",("upperarm","upper_arm")),
        ("forearm",("lowerarm","forearm","lower_arm")),
        ("hand",("hand","wrist","finger")),
        ("spine",("spine","chest","torso")),
        ("neck",("neck",)),("head",("head",)),
        ("leg",("thigh","upleg","lowerleg","calf","foot","toe","ankle"))):
        if any(x in n for x in terms):return key
    return "other"

report={"diagnostic_pass":False,"candidate_saved":False,"ready_for_render":False,
 "visual_acceptance":False,"motion_naturalness_approved":False,"phoneme_sync_verified":False,
 "human_inter_island_gate_pass":False,"original_rigidity_gate_pass":False,
 "source_blend_sha256":sha(source),"placement_report_sha256":sha("placement/report.json"),
 "timeline_sha256":sha("story/timeline.json"),"audio_sha256":sha("story/dialogue.wav"),
 "sample_count":0,"bones":{},"actions":{},"shape_keys":{},"pose_motion_summary":{},
 "samples":[],"images":[],"limitations":"Read-only baseline audit of the persisted grounded stage. Bone transforms and shape-key values are measurements, not an artistic naturalness score. No pose or animation edits, no full video render, no audio/phoneme acceptance, no continuous collision proof, and no change to the unresolved original dental rigidity/inter-island gates."}
def save():(out/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False))
save()

base={}
stats={}
shape_stats={}
for r,rig in rigs.items():
    bones=sorted(rig.pose.bones,key=lambda x:x.name)
    assert len(bones)>10
    report["bones"][r]=[{"name":p.name,"parent":p.parent.name if p.parent else None,
       "category":bone_category(p.name),"deform":bool(p.bone.use_deform),
       "constraints":[c.type for c in p.constraints],
       "rest_head":list(p.bone.head_local),"rest_tail":list(p.bone.tail_local),
       "rest_length":float((p.bone.tail_local-p.bone.head_local).length)} for p in bones]
    report["actions"][r]={"armature":action_info(rig),"body_object":action_info(bodies[r])}
    keys=bodies[r].data.shape_keys
    report["actions"][r]["shape_keys"]=action_info(keys) if keys else None
    report["shape_keys"][r]=[]
    if keys:
        for k in keys.key_blocks:
            if k.name=="Basis":continue
            report["shape_keys"][r].append({"name":k.name,"min":float(k.value),"max":float(k.value),
                "slider_min":float(k.slider_min),"slider_max":float(k.slider_max)})
    base[r]={}
    stats[r]={p.name:{"max_rotation_deg":0.,"max_basis_translation":0.,
       "max_basis_scale_delta":0.,"max_head_displacement":0.,"max_tail_displacement":0.} for p in bones}
    shape_stats[r]={k.name:{"min":1e9,"max":-1e9,"active_samples":0} for k in keys.key_blocks if k.name!="Basis"} if keys else {}
s.frame_set(1);bpy.context.view_layer.update()
for r,rig in rigs.items():
    for p in rig.pose.bones:
        base[r][p.name]={"basis":p.matrix_basis.copy(),"head":(rig.matrix_world@p.head).copy(),
                         "tail":(rig.matrix_world@p.tail).copy()}
def capture(tick):
    f,h=divmod(tick,2);s.frame_set(f,subframe=.5*h);bpy.context.view_layer.update()
    row={"frame":tick/2,"camera":s.camera.name,"roles":{}}
    for r,rig in rigs.items():
        max_angle=max_trans=max_scale=max_head=max_tail=0.
        moving=[];category={}
        for p in rig.pose.bones:
            b=base[r][p.name];q=p.matrix_basis.to_quaternion();q0=b["basis"].to_quaternion()
            dot=min(1.,max(0.,abs(float(q.dot(q0)))))
            angle=math.degrees(2*math.acos(dot))
            trans=float((p.matrix_basis.to_translation()-b["basis"].to_translation()).length)
            scale=float((p.matrix_basis.to_scale()-b["basis"].to_scale()).length)
            head=float(((rig.matrix_world@p.head)-b["head"]).length)
            tail=float(((rig.matrix_world@p.tail)-b["tail"]).length)
            st=stats[r][p.name]
            st["max_rotation_deg"]=max(st["max_rotation_deg"],angle)
            st["max_basis_translation"]=max(st["max_basis_translation"],trans)
            st["max_basis_scale_delta"]=max(st["max_basis_scale_delta"],scale)
            st["max_head_displacement"]=max(st["max_head_displacement"],head)
            st["max_tail_displacement"]=max(st["max_tail_displacement"],tail)
            max_angle=max(max_angle,angle);max_trans=max(max_trans,trans);max_scale=max(max_scale,scale)
            max_head=max(max_head,head);max_tail=max(max_tail,tail)
            if angle>1e-4 or trans>1e-6 or scale>1e-6 or max(head,tail)>1e-5:
                moving.append(p.name)
            cat=bone_category(p.name)
            if cat not in category:category[cat]={"max_rotation_deg":0.,"moving_bones":0}
            category[cat]["max_rotation_deg"]=max(category[cat]["max_rotation_deg"],angle)
            category[cat]["moving_bones"]+=int(angle>1e-4 or trans>1e-6 or scale>1e-6)
        keys=bodies[r].data.shape_keys
        facial={}
        if keys:
            for k in keys.key_blocks:
                if k.name=="Basis":continue
                v=float(k.value);z=shape_stats[r][k.name]
                z["min"]=min(z["min"],v);z["max"]=max(z["max"],v)
                if abs(v)>1e-5:z["active_samples"]+=1
                if any(t in k.name.lower() for t in ("jaw","mouth","smile","ex-")):
                    facial[k.name]=v
        row["roles"][r]={"max_bone_rotation_deg":max_angle,"max_basis_translation":max_trans,
            "max_basis_scale_delta":max_scale,"max_world_head_displacement":max_head,
            "max_world_tail_displacement":max_tail,"moving_bones":moving,
            "moving_bone_count":len(moving),"categories":category,"facial_shape_keys":facial}
    assert row["camera"]==timeline["cues"][f-1]["camera"]
    return row
for tick in range(2,1441):
    row=capture(tick);report["samples"].append(row)
    if tick%240==0:save();print("TRIO_POSE_AUDIT",tick/2,flush=True)

for r in roles:
    report["pose_motion_summary"][r]={}
    for name,v in stats[r].items():
        if max(v.values())>1e-6:
            report["pose_motion_summary"][r][name]=v
    for name,v in shape_stats[r].items():
        if v["min"]==1e9:v["min"]=v["max"]=0.
        v["range"]=v["max"]-v["min"]
    report["shape_keys"][r]=shape_stats[r]
report["sample_count"]=len(report["samples"])
report["pose_static"]={r:not any(x["roles"][r]["moving_bone_count"] for x in report["samples"]) for r in roles}
report["shape_key_active_sample_counts"]={r:{n:v["active_samples"] for n,v in shape_stats[r].items() if v["active_samples"]} for r in roles}
report["diagnostic_frames"]=[1,35,149,247,281,622,720]
# Fixed diagnostic render settings; no scene file is saved.
s.render.engine="CYCLES";s.cycles.device="CPU";s.cycles.samples=32
s.cycles.use_denoising=True;s.cycles.seed=173;s.cycles.use_animated_seed=False
s.render.resolution_x=960;s.render.resolution_y=540;s.render.resolution_percentage=100
s.render.image_settings.file_format="PNG";s.render.image_settings.color_mode="RGB";s.render.image_settings.color_depth="8"
s.render.film_transparent=False
for frame in report["diagnostic_frames"]:
    s.frame_set(frame);bpy.context.view_layer.update()
    p=out/f"pose-baseline-{frame:03d}.png";s.render.filepath=str(p);bpy.ops.render.render(write_still=True)
    report["images"].append({"frame":frame,"camera":s.camera.name,"file":p.name,
       "bytes":p.stat().st_size,"sha256":sha(p)})
    save()
report.update({"diagnostic_pass":True,"candidate_saved":False,
 "limitations":report["limitations"]+" Seven 960x540 baseline stills are diagnostic only. Bone motion and expression-key activity do not establish lifelike acting; human review remains mandatory."})
save()
print("TRIO_POSE_AUDIT_RESULT",json.dumps({k:v for k,v in report.items() if k not in ("samples","bones","pose_motion_summary","shape_keys")}),flush=True)
