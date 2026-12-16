"""Preview-only shoulder regression using frozen 12s PCM and independently verified scene schedule. Not full-audio restoration."""
import bpy,json,hashlib,math,itertools,wave,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from trio_body_response import shoulder_response
from pathlib import Path
from mathutils import Vector,Quaternion,Matrix
from mathutils.bvhtree import BVHTree
from bpy_extras.object_utils import world_to_camera_view
import numpy as np
out=Path("output").resolve();out.mkdir(exist_ok=True)
def sha(p):
    with open(p,"rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def read(p):return json.loads(Path(p).read_text())
source=Path("gaze/output/trio-chapter02-gaze.blend")
grounded=read("gaze/output/report.json")
flags=("ready_for_render","visual_acceptance","motion_naturalness_approved","new_asset_accepted","original_rigidity_gate_pass","original_zero_overlap_gate_waived","original_raw_oral_zero_pass","phoneme_sync_verified","continuous_collision_verified")
assert grounded["diagnostic_pass"] and grounded["candidate_saved"] and grounded["sample_count"]==grounded["exact_reloaded_state_matches"]==grounded["exact_trial_matches"]==grounded["exact_keyed_matches"]==len(grounded["samples"])==1439
assert grounded["story_id"]=="small_steps_trio_060_part2"
assert sha(source)==sha(bpy.data.filepath)==grounded["blend_sha256"]
assert grounded["timeline_sha256"]=="c166409f0566b2f340591d52f006a2fc5f7ac712ba898f49c53da5ec0402b6b3"
assert grounded["audio_sha256"]=="59b03802866726abfb5412bfec52d727e6b0a94c3a79bff36bc008829dbc9d25"
subtitle=Path("story/dialogue.srt")
assert sha(subtitle)=="db850e76e6236a8a7810986b43a8dd065761de465aedbbfcf444a61bcc107f7e"
preview_source=Path("gaze/output")/grounded["exact_pcm"]["file"]
assert sha(preview_source)==grounded["exact_pcm"]["sha256"]=="b304c235d36c97c8dcdd606e4804f2d5638f3143eeb68503e1c1011f8fee4814"
assert not any(grounded[k] for k in flags)
assert grounded["frame_count"]==288 and grounded["duration_seconds"]==12
for k in ("video","exact_pcm"):
    row=grounded[k];assert sha(Path("gaze/output")/row["file"])==row["sha256"]
assert [x["frame"] for x in grounded["samples"]]==[1+i*.5 for i in range(1439)]
assert all(x["cross_pair_checks"]==464 and x["cross_triangle_pairs"]==x["environment_triangle_pairs"]==0 and all(v==[0,0,0] for v in x["raw_oral"].values()) and x["dental_exact"] and x["body_non_eye_drift"]==0 and all(v["max_m"]==0 for v in x["facial_attachment_motion"].values()) and all(e["mesh_follow_max_m"]<.0001 for q in x["gaze"].values() for e in q["eyes"].values()) and x["pass"] and x["own_contact_pass"] and x["protected_mesh_pass"] for x in grounded["samples"])
s=bpy.context.scene;roles=("Alex","Emma");labels=roles+("Pip",)
# Reconstruct ONLY the director/motion schedule. The subtitle bytes are
# independently pinned to the original accepted SHA. No regenerated PCM or
# RMS values are used. This is not the missing original timeline.
def frame_boundary(stamp):
    h,m,rest=stamp.split(":");sec,ms=rest.split(",")
    value=((int(h)*60+int(m))*60+int(sec))*1000+int(ms)
    f=round(value*24/1000)
    assert abs(value-f*1000/24)<=.51
    return f
lines=[]
for i,block in enumerate(subtitle.read_text(encoding="utf-8").strip().split("\n\n")):
    number,interval,speech=block.splitlines()
    assert int(number)==i+1
    a,b=interval.split(" --> ");role,text=speech.split(": ",1)
    lines.append({"role":role,"text":text,"start":frame_boundary(a)+1,"end":frame_boundary(b),"slot_start":120*i+1,"slot_end":120*(i+1)})
assert [(l["role"],l["start"],l["end"]) for l in lines]==[("Alex",13,67),("Emma",133,186),("Pip",253,305),("Alex",373,423),("Emma",493,543),("Pip",613,684)]
t={"story_id":grounded["story_id"],"frames":720,"fps":24,"lines":lines,"cues":[],"source":"original-subtitle-and-frozen-scene-motion-schedule-not-original-timeline"}
for f in range(1,721):
    s.frame_set(f);bpy.context.view_layer.update()
    idx=next((i for i,l in enumerate(lines) if l["start"]<=f<=l["end"]),None)
    speaker=lines[idx]["role"] if idx is not None else None
    camera="Layout.TrioWide" if idx is None or f<lines[idx]["start"]+6 else "Layout."+speaker+"Solo"
    assert s.camera.name==camera,(f,"original director camera mismatch")
    visible=[o.name.removeprefix("Robot.Mouth.") for o in s.objects if o.type=="MESH" and not o.hide_render and o.name.startswith("Robot.Mouth.")]
    assert len(visible)==1 and visible[0] in ("neutral","open","smile"),(f,visible)
    assert visible[0]!="open" or speaker=="Pip"
    assert (visible[0]=="smile")== (685<=f<=716)
    t["cues"].append({"frame":f,"line":idx,"speaker":speaker,"camera":camera,"robot_state":visible[0]})
assert sum(c["robot_state"]=="open" for c in t["cues"])==66
assert sum(c["robot_state"]=="smile" for c in t["cues"])==32
assert len(grounded["preview_frames"])==288
for row,c in zip(grounded["preview_frames"],t["cues"][:288]):
    assert (row["frame"],row["speaker"],row["camera"],row["actual_render_camera"])==(c["frame"],c["speaker"],c["camera"],c["camera"])
    assert row["scene_hash"]==grounded["samples"][2*c["frame"]-2]["candidate_hash"]
schedule=out/"motion-schedule.json"
schedule.write_text(json.dumps(t,indent=2,ensure_ascii=False,allow_nan=False)+"\n",encoding="utf-8")
schedule_sha=sha(schedule)
s.frame_set(1);bpy.context.view_layer.update()
old={r:bpy.data.objects[r+".story_teeth_rigid"] for r in roles}
new={r:bpy.data.objects[r+".independent_dental_diagnostic"] for r in roles}
assert all(o.hide_render for o in old.values()) and all(not o.hide_render for o in new.values())
bounds_cache={};vertices_cache={};triangles_cache={};polygon_cache={}
# Capture actual evaluated local coordinates and actual evaluated affine
# matrices, not an idealized head transform or source mesh coordinates.
oral_names={r+suffix for r in roles for suffix in (".independent_dental_diagnostic",".story_tongue")}
oral_local_cache={};oral_matrix_cache={};oral_precise_cache={}
attachment_names={"Alex.male_casualsuit01","Emma.female_casualsuit01","Alex.short01","Emma.long01"}
def geom(o):
    ev=o.evaluated_get(bpy.context.evaluated_depsgraph_get());m=ev.to_mesh()
    try:
        m.calc_loop_triangles()
        p=np.array([tuple(ev.matrix_world@v.co) for v in m.vertices],dtype=np.float64)
        f=np.array([tuple(x.vertices) for x in m.loop_triangles],dtype=np.int64)
        if o.name in oral_names:
            local=np.array([tuple(v.co) for v in m.vertices],dtype=np.float64)
            mat=np.array(ev.matrix_world,dtype=np.float64)
            precise=local@mat[:3,:3].T+mat[:3,3]
            assert float(np.abs(precise-p).max())<2e-6,(o.name,"world reconstruction mismatch")
            oral_local_cache[o.name]=local;oral_matrix_cache[o.name]=mat;oral_precise_cache[o.name]=precise
        bounds_cache[o.name]=(p.min(0),p.max(0))
        vertices_cache[o.name]=p;triangles_cache[o.name]=f
        if o.name in attachment_names:
            polygon_cache[o.name]=state_hash([list(poly.vertices) for poly in m.polygons])
        return hashlib.sha256(p.tobytes()+f.tobytes()).hexdigest()
    finally:ev.to_mesh_clear()

camera_names=("Layout.TrioWide","Layout.AlexSolo","Layout.EmmaSolo","Layout.PipSolo")
mesh_names=sorted(o.name for o in s.objects if o.type=="MESH" and (not o.hide_render or o.name.startswith("Robot.") or o in old.values()))
assert len(mesh_names)==47,(len(mesh_names),mesh_names)
light_names=sorted(o.name for o in s.objects if o.type=="LIGHT")
assert light_names
def mat_slots(o):
    return [m.name if m else None for m in o.data.materials]
def matrix(o):
    return np.array(o.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world).tolist()
def full_state(tick,advance=True):
    f,h=divmod(tick,2)
    if advance:s.frame_set(f,subframe=.5*h)
    bpy.context.view_layer.update()
    expected=grounded["samples"][tick-2]
    assert expected["frame"]==tick/2 and s.camera.name==t["cues"][f-1]["camera"]
    meshes={}
    for n in mesh_names:
        o=bpy.data.objects[n]
        # Source teeth are hidden backups. Their unchanged data and transform
        # are checked; render-visible geometry and all robot meshes use the
        # actual evaluated coordinates. Hidden backups remain render-hidden.
        if n in {x.name for x in old.values()}:
            assert o.hide_render
        row={"hash":geom(o),"matrix":matrix(o),"hide_render":bool(o.hide_render),"hide_view":bool(o.hide_get())}
        if n not in {x.name for x in new.values()}:
            row["materials"]=mat_slots(o)
            row["face_material_hash"]=hashlib.sha256(np.array([p.material_index for p in o.data.polygons],dtype=np.int32).tobytes()).hexdigest()
        meshes[n]=row
    cameras={n:{"matrix":matrix(bpy.data.objects[n]),"type":bpy.data.objects[n].data.type,
        "ortho_scale":float(bpy.data.objects[n].data.ortho_scale),"shift":[float(bpy.data.objects[n].data.shift_x),float(bpy.data.objects[n].data.shift_y)],
        "clip":[float(bpy.data.objects[n].data.clip_start),float(bpy.data.objects[n].data.clip_end)]} for n in camera_names}
    lights={n:{"matrix":matrix(bpy.data.objects[n]),"energy":float(bpy.data.objects[n].data.energy),"color":list(bpy.data.objects[n].data.color),
        "type":bpy.data.objects[n].data.type,"hide_render":bool(bpy.data.objects[n].hide_render)} for n in light_names}
    visible_names=sorted(o.name for o in s.objects if o.type=="MESH" and not o.hide_render)
    assert len(visible_names)==43 and [n for n in visible_names if n.startswith("Robot.Mouth.")]==["Robot.Mouth."+t["cues"][f-1]["robot_state"]]
    return {"meshes":meshes,"cameras":cameras,"lights":lights,"visible":visible_names,"camera":s.camera.name}
def state_hash(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()


def group(n):
    return "Pip" if n.startswith("Robot.") else next((r for r in roles if n.startswith(r)),None)
def floor_bvh():
    o=bpy.data.objects["Trio.StudioFloor"].evaluated_get(bpy.context.evaluated_depsgraph_get());m=o.to_mesh()
    try:
        m.calc_loop_triangles()
        p=[o.matrix_world@v.co for v in m.vertices]
        return BVHTree.FromPolygons(p,[tuple(f.vertices) for f in m.loop_triangles],all_triangles=True,epsilon=0),max(v.z for v in p)
    finally:o.to_mesh_clear()
def floor_height(tree,x,y,top):
    p,n,i,d=tree.ray_cast(Vector((float(x),float(y),top+1)),Vector((0,0,-1)),2)
    assert i is not None and n.z>.99 and abs(p.z-top)<1e-5,(x,y,top,"no planar support")
    return float(p.z)
def bounds(p):
    return {"min":p.min(0).tolist(),"max":p.max(0).tolist()}
def contacts(p,tree,top):
    # Geometry proxy: lowest actual visible vertex per lateral half, not
    # a labeled foot bone or an anatomical contact/pressure measurement.
    mid=float((p[:,0].min()+p[:,0].max())/2)
    result={}
    for name,mask in (("low_x",p[:,0]<mid),("high_x",p[:,0]>=mid)):
        q=p[mask];assert len(q)
        v=q[np.argmin(q[:,2])]
        floor=floor_height(tree,v[0],v[1],top)
        result[name]={"vertex":v.tolist(),"floor_z":floor,"clearance":float(v[2]-floor)}
    return result

cams={n:bpy.data.objects[n] for n in camera_names}
def config(o):return {"matrix":np.array(o.matrix_world).tolist(),"ortho_scale":float(o.data.ortho_scale)}
def project(p,c):
    M=np.array(c["matrix"]);q=(p-M[:3,3])@M[:3,:3];w=c["ortho_scale"]
    return np.column_stack((.5+q[:,0]/w,.5+q[:,1]/(w*9/16),-q[:,2]))
def clip(q,n):return bool((q[:,2]>cams[n].data.clip_start).all() and (q[:,2]<cams[n].data.clip_end).all())
def lazy(p,t):return [p,t,p.min(0),p.max(0),None]
def hits(a,b):
    if np.any(a[3]<b[2]) or np.any(b[3]<a[2]):return 0
    for x in (a,b):
        if x[4] is None:x[4]=BVHTree.FromPolygons([Vector(v) for v in x[0]],x[1].tolist(),all_triangles=True,epsilon=0)
    return len(a[4].overlap(b[4]))
def ndc(p,o):
    if o.data.type=="ORTHO" and abs(o.data.shift_x)<1e-12 and abs(o.data.shift_y)<1e-12:
        q=project(p,config(o));ref=world_to_camera_view(s,o,Vector(p[0]))
        if abs(ref.x-q[0,0])<1e-5 and abs(ref.y-q[0,1])<1e-5:
            assert clip(q,o.name);return q[:,:2]
    q=np.array([tuple(world_to_camera_view(s,o,Vector(v))) for v in p])
    assert (q[:,2]>o.data.clip_start).all() and (q[:,2]<o.data.clip_end).all()
    return q[:,:2]
def xy_margin(q):return float(min(q.min(),1-q.max()))
# All original hashes are verified before moving actors/cameras. To avoid
# matrix round trips, validate original cameras only once, then compare
# exact original mesh/light states per sample via the frozen report.

# Stable material signature: vector defaults must not include memory addresses.
def material_signature():
    result={}
    for r,o in new.items():
        assert [m.name for m in o.data.materials]==["Diagnostic.ivory","Diagnostic.support"]
        assert sum(p.material_index==0 for p in o.data.polygons)==3224 and sum(p.material_index==1 for p in o.data.polygons)==768
        mats=[]
        for m in o.data.materials:
            n=next(n for n in m.node_tree.nodes if n.type=="BSDF_PRINCIPLED")
            vals=[]
            for i in n.inputs:
                if not hasattr(i,"default_value"):continue
                v=i.default_value
                if not isinstance(v,(float,int,bool,str)):v=list(v)
                vals.append((i.name,v,bool(i.is_linked)))
            mats.append((m.name,vals))
        result[r]=(hashlib.sha256(np.array([p.material_index for p in o.data.polygons],dtype=np.int32).tobytes()).hexdigest(),mats)
    return result
material_before=material_signature()
bodies={r:bpy.data.objects[r] for r in roles}
rigs={r:next(m.object for m in bodies[r].modifiers if m.type=="ARMATURE") for r in roles}
clothes={"Alex":"Alex.male_casualsuit01","Emma":"Emma.female_casualsuit01"}
hair={"Alex":"Alex.short01","Emma":"Emma.long01"}
report={k:False for k in flags}
report.update(diagnostic_pass=False,candidate_saved=False,story_id=t["story_id"],source_blend_sha256=sha(source),source_gaze_report_sha256=sha("gaze/output/report.json"),motion_schedule_sha256=schedule_sha,preview_audio_sha256=sha(preview_source),original_missing_timeline_sha256=grounded["timeline_sha256"],original_missing_audio_sha256=grounded["audio_sha256"],original_full_audio_restored=False,original_full_timeline_restored=False,preview_only=True,source_subtitle_sha256=sha(subtitle),source_schedule_frames=720,source_robot_open_frames=66,source_preview_cues_verified=288,samples=[],images=[],exact_trial_matches=0,exact_keyed_matches=0,exact_reloaded_state_matches=0)
def save():(out/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False))
save()
sides=("L","R")
def bind():
    return {r:{side:rigs[r].pose.bones["clavicle."+side] for side in sides} for r in roles}
shoulders=bind()
eye_rigs={r:bpy.data.objects[grounded["isolated_eye_rigs"][r]["clone"]] for r in roles}
def channel_name(p):
    return "rotation_quaternion" if p.rotation_mode=="QUATERNION" else "rotation_axis_angle" if p.rotation_mode=="AXIS_ANGLE" else "rotation_euler"
def get_rotation(p):
    return list(getattr(p,channel_name(p)))
def set_rotation(p,values):
    setattr(p,channel_name(p),values)
def compose(p,original,q):
    if p.rotation_mode=="QUATERNION":
        p.rotation_quaternion=Quaternion(original)@q
    elif p.rotation_mode=="AXIS_ANGLE":
        angle0,*axis0=original
        base=Quaternion(Vector(axis0),angle0) if Vector(axis0).length>1e-12 else Quaternion()
        axis,angle1=(base@q).to_axis_angle()
        p.rotation_axis_angle=(angle1,*axis)
    else:
        from mathutils import Euler
        base=Euler(original,p.rotation_mode)
        p.rotation_euler=(base.to_quaternion()@q).to_euler(p.rotation_mode,base)

def action_curves(ob):
    if ob is None:return []
    ad=ob.animation_data
    if ad is None or ad.action is None:return []
    assert ad.action_slot
    return [fc for layer in ad.action.layers for strip in layer.strips if strip.type=="KEYFRAME" for bag in strip.channelbags if bag.slot_handle==ad.action_slot.handle for fc in bag.fcurves]
def curve_digest(ob,exclude=()):
    rows=[]
    for fc in action_curves(ob):
        if fc.data_path in exclude:continue
        rows.append((fc.data_path,fc.array_index,fc.extrapolation,fc.mute,[(list(k.co),list(k.handle_left),list(k.handle_right),k.interpolation,k.handle_left_type,k.handle_right_type) for k in fc.keyframe_points],[m.type for m in fc.modifiers]))
    return state_hash(rows)

def channels():
    return {r:{side:get_rotation(p) for side,p in shoulders[r].items()} for r in roles}
def target_paths(r):
    return {p.path_from_id(channel_name(p)):side for side,p in shoulders[r].items()}
def descendants(p):
    return {p.name}|{q.name for q in p.children_recursive}
s.frame_set(1);bpy.context.view_layer.update()
assert state_hash(full_state(2))==grounded["samples"][0]["candidate_hash"]
# Isolate hair from shoulder motion; the frozen original pose must
# be reproduced exactly before each candidate and during replay.
hair_rigs={};hair_bindings={}
for r in roles:
    src=rigs[r];ob=bpy.data.objects[hair[r]]
    mods=[m for m in ob.modifiers if m.type=="ARMATURE"]
    assert len(mods)==1 and mods[0].object==src
    ad=src.animation_data
    assert ad and ad.action and ad.action_slot and not ad.drivers and not ad.nla_tracks
    clone=src.copy();clone.data=src.data.copy();clone.name=r+".ShoulderProtectedHairRig"
    src.users_collection[0].objects.link(clone);clone.hide_render=True
    ca=clone.animation_data
    assert ca and ca.action==ad.action and not ca.drivers and not ca.nla_tracks
    slot_id=ad.action_slot.identifier
    ca.action=ad.action.copy()
    ca.action_slot=next(slot for slot in ca.action.slots if slot.identifier==slot_id)
    assert ca.action!=ad.action and curve_digest(clone)==curve_digest(src)
    assert all(np.array_equal(np.array(p.bone.matrix_local),np.array(src.pose.bones[p.name].bone.matrix_local)) for p in clone.pose.bones)
    mods[0].object=clone
    hair_rigs[r]=clone
    hair_bindings[r]={"clone":clone.name,"source":src.name,"mesh":ob.name,"modifier":mods[0].name,"action":ca.action.name_full,"slot":slot_id,"base_curves":curve_digest(clone)}
report["hair_isolation"]=hair_bindings;save()
assert state_hash(full_state(2))==grounded["samples"][0]["candidate_hash"],"hair isolation changed frozen initial scene"
def verify_hair_binding(at_baseline=False):
    for r in roles:
        src=rigs[r];clone=hair_rigs[r];meta=hair_bindings[r]
        assert clone.hide_render and clone.name==meta["clone"] and src.name==meta["source"]
        assert bpy.data.objects[hair[r]].modifiers[meta["modifier"]].object==clone
        assert clone.animation_data.action.name_full==meta["action"] and clone.animation_data.action_slot.identifier==meta["slot"]
        assert clone.animation_data.action!=src.animation_data.action
        assert np.array_equal(np.array(src.matrix_world),np.array(clone.matrix_world))
        for p in clone.pose.bones:
            if at_baseline or p.name not in affected[r]:
                assert np.array_equal(np.array(p.matrix),np.array(src.pose.bones[p.name].matrix)),(r,p.name,"hair rig source pose drift")
        for n in mesh_names:
            if n!=hair[r]:assert all(m.type!="ARMATURE" or m.object!=clone for m in bpy.data.objects[n].modifiers)
modes={r:{side:p.rotation_mode for side,p in shoulders[r].items()} for r in roles}
affected={r:set().union(*(descendants(p) for p in shoulders[r].values())) for r in roles}
report["shoulder_binding"]={}
masks={}
def weight_mask(n,r):
    o=bpy.data.objects[n]
    ids={g.index for g in o.vertex_groups if g.name in affected[r]}
    ev=o.evaluated_get(bpy.context.evaluated_depsgraph_get());m=ev.to_mesh()
    try:return np.array([any(g.group in ids and g.weight>1e-8 for g in v.groups) for v in m.vertices],dtype=bool)
    finally:ev.to_mesh_clear()
for r in roles:
    assert "head" not in affected[r] and not any(n.startswith("eye.") for n in affected[r])
    assert all(p.bone.use_deform and not p.constraints for p in shoulders[r].values())
    ad=rigs[r].animation_data;assert ad and ad.action and ad.action_slot and not any(not n.mute for n in ad.nla_tracks)
    forbidden={p.path_from_id(x) for p in shoulders[r].values() for x in ("rotation_euler","rotation_quaternion","rotation_axis_angle")}
    assert not any(c.data_path in forbidden for c in action_curves(rigs[r]))
    assert not any(c.data_path in forbidden for c in ad.drivers)
    for n in (r,clothes[r]):
        assert any(m.type=="ARMATURE" and m.object==rigs[r] for m in bpy.data.objects[n].modifiers)
        masks[n]=weight_mask(n,r)
        assert len(masks[n])==len(vertices_cache[n]) and masks[n].any()
    report["shoulder_binding"][r]={"bones":{side:p.name for side,p in shoulders[r].items()},"rotation_modes":modes[r],"descendants":sorted(affected[r]),"mask_counts":{n:int(masks[n].sum()) for n in (r,clothes[r])},"mask_sha256":{n:hashlib.sha256(masks[n].tobytes()).hexdigest() for n in (r,clothes[r])}}
save()
def expr():
    dg=bpy.context.evaluated_depsgraph_get()
    return {r:{k.name:float(k.value) for k in bodies[r].data.shape_keys.evaluated_get(dg).key_blocks} for r in roles}
def protected_pose():
    return {r:{"source":{p.name:np.array(p.matrix).tolist() for p in rigs[r].pose.bones if p.name not in affected[r]},"eye":{p.name:np.array(p.matrix).tolist() for p in eye_rigs[r].pose.bones},"rig_world":np.array(rigs[r].matrix_world).tolist(),"eye_world":np.array(eye_rigs[r].matrix_world).tolist(),"hair_pose":{p.name:np.array(p.matrix).tolist() for p in hair_rigs[r].pose.bones},"hair_world":np.array(hair_rigs[r].matrix_world).tolist()} for r in roles}
def snapshot_actions():
    result={}
    for r in roles:
        rig=rigs[r];ad=rig.animation_data
        result[r]={"action":ad.action.name_full,"slot":ad.action_slot.identifier,"source":curve_digest(rig,target_paths(r)),"eyes":curve_digest(eye_rigs[r]),"eye_action":eye_rigs[r].animation_data.action.name_full,
            "drivers":state_hash([(c.data_path,c.array_index,c.driver.expression) for c in ad.drivers]),"nla":state_hash([(n.name,n.mute) for n in ad.nla_tracks]),
            "face":curve_digest(bodies[r].data.shape_keys),"clothes":curve_digest(bpy.data.objects[clothes[r]]),"hair":curve_digest(bpy.data.objects[hair[r]]),"hair_rig":curve_digest(hair_rigs[r]),"hair_rig_action":hair_rigs[r].animation_data.action.name_full,"dental":curve_digest(new[r].data.shape_keys),"tongue":curve_digest(bpy.data.objects[r+".story_tongue"].data.shape_keys)}
    return result
original_actions=snapshot_actions();report["protected_action_hashes"]=original_actions
def own_counts():
    return {r:{n:hits(lazy(vertices_cache[r],triangles_cache[r]),lazy(vertices_cache[n],triangles_cache[n])) for n in (clothes[r],hair[r])} for r in roles}
def face_contacts():
    return {n:{"body":hits(lazy(vertices_cache[r],triangles_cache[r]),lazy(vertices_cache[n],triangles_cache[n])),"eye":hits(lazy(vertices_cache[r+".high-poly"],triangles_cache[r+".high-poly"]),lazy(vertices_cache[n],triangles_cache[n]))} for n,meta in grounded["facial_attachment_binding"].items() for r in (meta["role"],)}
# Each character can use a different physically meaningful shoulder axis,
# side pattern and amplitude. Zero is used only to isolate the other actor
# during screening, never as an accepted character profile.
ZERO={"degrees":0.,"direction":"raise","sides":"both"}
DIRECTIONS=("raise","lower","forward","backward","raise_forward","raise_backward","lower_forward","lower_backward")
def assess(tick,profiles):
    st=full_state(tick);f=tick/2;prior=grounded["samples"][tick-2]
    assert state_hash(st)==prior["candidate_hash"],(f,"source state mismatch")
    verify_hair_binding(at_baseline=True)
    verts={n:vertices_cache[n] for n in mesh_names};tris={n:triangles_cache[n] for n in mesh_names};poly=dict(polygon_cache)
    face=expr();pose=protected_pose();own0=own_counts();face0=face_contacts()
    assert own0==prior["own_contacts_after"] and face0==prior["facial_attachment_contacts_after"]
    original=channels();requested={}
    local_channels={r:{p.name:get_rotation(p) for p in rigs[r].pose.bones if p.name not in {x.name for x in shoulders[r].values()}} for r in roles}
    oral_hash0=state_hash({n:(oral_local_cache[n].tolist(),oral_matrix_cache[n].tolist()) for n in oral_names})
    try:
        for r in roles:
            requested[r]={}
            for side,p in shoulders[r].items():
                world=rigs[r].matrix_world@p.matrix
                v=rigs[r].matrix_world.to_3x3()@(p.tail-p.head)
                lateral=Vector((v.x,v.y,0.))
                assert lateral.length>.01,(r,side,"clavicle has no horizontal direction")
                lateral=lateral.normalized()
                vertical=Vector((0,0,1))
                front=cams["Layout."+r+"Solo"].matrix_world.to_3x3().col[2]
                front=Vector((front.x,front.y,0.)).normalized()
                lift=lateral.cross(vertical).normalized()
                # Orthogonalize the forward vector against the actual
                # clavicle direction; positive rotation moves it forward.
                reach=lateral.cross(front)
                assert reach.length>1e-5,(r,side,"forward axis degenerate")
                reach.normalize()
                axes={"raise":lift,"lower":-lift,"forward":reach,"backward":-reach,
                      "raise_forward":(lift+reach).normalized(),"raise_backward":(lift-reach).normalized(),
                      "lower_forward":(-lift+reach).normalized(),"lower_backward":(-lift-reach).normalized()}
                profile=profiles[r]
                axis=(world.to_quaternion().inverted()@axes[profile["direction"]]).normalized()
                window=profile.get("window")
                gain=0.
                if window and window[0]<tick<window[1]:
                    gain=math.sin(math.pi*(tick-window[0])/(window[1]-window[0]))**2
                degrees=profile["degrees"]*shoulder_response(t["lines"],r,f)*gain if profile["sides"] in ("both",side) else 0.
                requested[r][side]=degrees
                if degrees>0:compose(p,original[r][side],Quaternion(axis,math.radians(degrees)))
        after=full_state(tick,advance=False)
        assert expr()==face and protected_pose()==pose and material_signature()==material_before
        verify_hair_binding()
        assert local_channels=={r:{p.name:get_rotation(p) for p in rigs[r].pose.bones if p.name not in {x.name for x in shoulders[r].values()}} for r in roles}
        assert all(st[k]==after[k] for k in ("cameras","lights","visible","camera"))
        motion={};outside={}
        for n in mesh_names:
            a=dict(st["meshes"][n]);b=dict(after["meshes"][n])
            if n in masks:
                if not np.array_equal(tris[n],triangles_cache[n]):
                    before=tris[n];after_tri=triangles_cache[n]
                    assert len(before)==len(after_tri)
                    # Report whether this is a real changed unordered triangle
                    # set, or only ordering; retain the strict exact gate.
                    a_set={tuple(sorted(map(int,tri))) for tri in before}
                    b_set={tuple(sorted(map(int,tri))) for tri in after_tri}
                    different=np.flatnonzero(np.any(before!=after_tri,axis=1))
                    delta=np.linalg.norm(vertices_cache[n]-verts[n],axis=1)
                    detail={"frame":f,"object":n,"profiles":profiles,"triangle_rows_changed":int(len(different)),
                            "removed_triangles":len(a_set-b_set),"added_triangles":len(b_set-a_set),
                            "examples_before":before[different[:8]].tolist(),"examples_after":after_tri[different[:8]].tolist(),
                            "max_displacement_m":float(delta.max()),"polygon_hash_unchanged":poly.get(n)==polygon_cache.get(n) if n in poly else None}
                    report["last_triangle_failure"]=detail
                    raise AssertionError((f,n,"shoulder triangle topology changed",detail))
                if n in poly:assert poly[n]==polygon_cache[n]
                a.pop("hash");b.pop("hash")
                r=group(n);assert np.array_equal(weight_mask(n,r),masks[n])
                delta=np.linalg.norm(vertices_cache[n]-verts[n],axis=1)
                motion[n]=float(delta.max());outside[n]=float(delta[~masks[n]].max()) if (~masks[n]).any() else 0.
                assert outside[n]<1e-6 and motion[n]<.025,(f,n,"shoulder displacement bounds",motion[n],outside[n])
            assert a==b,(f,n,"protected mesh changed")
        oral_exact=all(st["meshes"][n]==after["meshes"][n] for n in oral_names) and oral_hash0==state_hash({n:(oral_local_cache[n].tolist(),oral_matrix_cache[n].tolist()) for n in oral_names})
        groups={r:{n:lazy(vertices_cache[n],triangles_cache[n]) for n in after["visible"] if group(n)==r} for r in labels}
        assert [len(groups[r]) for r in labels]==[8,8,25]
        cross=checks=0
        for a,b in itertools.combinations(groups,2):
            for x,y in itertools.product(groups[a].values(),groups[b].values()):checks+=1;cross+=hits(x,y)
        env=sum(hits(g,lazy(vertices_cache[n],triangles_cache[n])) for q in groups.values() for g in q.values() for n in ("Trio.StudioFloor","Trio.StudioBackdrop"))
        oral={r:[hits(groups[r][r],groups[r][new[r].name]),hits(groups[r][new[r].name],groups[r][r+".story_tongue"]),hits(groups[r][r],groups[r][r+".story_tongue"])] for r in roles}
        own=own_counts();face1=face_contacts()
        points={r:np.concatenate([g[0] for g in groups[r].values()]) for r in labels}
        tree,top=floor_bvh();contact={r:contacts(p,tree,top) for r,p in points.items()}
        gaps={"Alex_Emma":float(points["Emma"][:,0].min()-points["Alex"][:,0].max()),"Emma_Pip":float(points["Pip"][:,0].min()-points["Emma"][:,0].max()),"Alex_Pip":float(points["Pip"][:,0].min()-points["Alex"][:,0].max())}
        hp=np.concatenate([points[r] for r in roles]);rp=points["Pip"]
        wm=xy_margin(ndc(np.concatenate([hp,rp]),cams["Layout.TrioWide"]));pm=xy_margin(ndc(rp,cams["Layout.PipSolo"]));intr=float(ndc(hp,cams["Layout.PipSolo"])[:,0].max())
        close_ok=True
        if s.camera.name in ("Layout.AlexSolo","Layout.EmmaSolo"):
            r="Alex" if s.camera.name=="Layout.AlexSolo" else "Emma"
            close=xy_margin(ndc(np.concatenate([groups[r][new[r].name][0],groups[r][r+".story_tongue"][0],vertices_cache[r+".high-poly"]]),s.camera))
            q=ndc(rp,s.camera);close_ok=bool(close>.035 and (q[:,0].min()>1 or q[:,0].max()<0 or q[:,1].min()>1 or q[:,1].max()<0))
        own_ok=all(own[r][n]<=own0[r][n] for r in roles for n in own[r])
        gate=bool(oral_exact and checks==464 and cross==env==0 and all(v==[0,0,0] for v in oral.values()) and own_ok and face1==face0 and min(gaps.values())>=.06 and all(0<=v["clearance"]<=.002 for q in contact.values() for v in q.values()) and wm>.035 and pm>.035 and intr<-.01 and close_ok)
        return {"frame":f,"candidate_hash":state_hash(after),"rotation_channels":channels(),"requested_degrees":requested,"motion":motion,"outside_mask_m":outside,"facial_hash":state_hash(face),"protected_pose_hash":state_hash(pose),"dental_exact":oral_exact,"protected_mesh_pass":True,"cross_pair_checks":checks,"cross_triangle_pairs":cross,"environment_triangle_pairs":env,"raw_oral":oral,"own_contact_pass":own_ok,"own_contacts_before":own0,"own_contacts_after":own,"facial_contacts_exact":face1==face0,"contacts":contact,"actual_x_gaps":gaps,"wide_margin":wm,"pip_margin":pm,"pip_human_max_x":intr,"closeup_pass":close_ok,"pass":gate}
    finally:
        for r in roles:
            for side,p in shoulders[r].items():set_rotation(p,original[r][side])
        assert state_hash(full_state(tick,advance=False))==state_hash(st),(f,"restore drift")
# Prior failure was at frame 1 while Emma was moving. Include that
# frame, peak envelopes and one-second grid, but screen each actor alone
# before testing the combined pose. Fast rejection frames first.
# Search compact smooth windows, not a fixed nonzero global envelope.
# Every active half-frame is tested. Alternate actor windows so no
# untested simultaneous shoulder motion can enter the accepted scene.
report["screening"]=[]
report["profile_strategy"]="Nonoverlapping 24-frame sin-squared windows, role-separated five-second blocks, exact per-half-frame screening; hair isolation uses frozen original action."
selected={r:[] for r in roles}
def test_window(role,profile,order):
    other=next(x for x in roles if x!=role)
    profiles={role:profile,other:ZERO}
    rec={"role":role,"profiles":profiles,"sample_count":0,"pass":False}
    motion={}
    for tick in order:
        report.pop("last_triangle_failure",None)
        try:
            row=assess(tick,profiles)
            rec["sample_count"]+=1
            for n,v in row["motion"].items():motion[n]=max(motion.get(n,0.),v)
            if not row["pass"]:rec["rejected_sample"]=row;break
        except AssertionError as e:
            rec["error"]=str(e);rec["error_frame"]=tick/2
            if "last_triangle_failure" in report:rec["triangle_failure"]=report["last_triangle_failure"]
            break
    rec["max_motion_m"]=motion
    rec["pass"]=rec["sample_count"]==len(order) and "rejected_sample" not in rec and "error" not in rec and all(motion.get(n,0.)>.0005 for n in (role,clothes[role]))
    report["screening"].append(rec);save()
    return rec["pass"]
for block in range(6):
    r=roles[block%2]
    lo=2+240*block;hi=min(1440,lo+238)
    centers=sorted([lo+48,lo+120,lo+192],key=lambda k:(-shoulder_response(t["lines"],r,k/2),k))
    found=False
    for center in centers:
        left,right=center-24,center+24
        assert lo<=left<right<=hi
        probe=sorted({center,center-12,center+12,left,right},key=lambda k:abs(k-center))
        rest=[k for k in range(left,right+1) if k not in probe]
        order=probe+rest
        for side in ("both","L","R"):
            for amplitude in (.5,.25,1.,1.5):
                for direction in DIRECTIONS:
                    p={"degrees":amplitude,"direction":direction,"sides":side,"window":[left,right]}
                    if test_window(r,p,order):
                        selected[r].append(p);report["selected_profiles"]=selected;save();found=True;break
                if found:break
            if found:break
        if found:break
    assert found,(r,block,"No safe nonzero shoulder pulse in assigned block")
def profiles_at(tick):
    return {r:next((p for p in selected[r] if p["window"][0]<=tick<=p["window"][1]),ZERO) for r in roles}
report["selected_profiles"]=selected
report["selected_degrees"]={r:max(p["degrees"] for p in selected[r]) for r in roles};save()
for tick in range(2,1441):
    try:row=assess(tick,profiles_at(tick))
    except Exception as e:
        report["rejected_frame"]=tick/2;report["error"]=str(e);save();raise
    if not row["pass"]:
        report["rejected_sample"]=row;save();raise AssertionError((tick,"shoulder geometry gate"))
    report["samples"].append(row);report["exact_trial_matches"]+=1
    if tick%120==0:save();print("TRIO_BODY_TRIAL",tick/2,flush=True)
report["max_motion_m"]={n:max(x["motion"][n] for x in report["samples"]) for n in masks}
report["max_half_frame_angle_step_deg"]=max(abs(a["requested_degrees"][r][side]-b["requested_degrees"][r][side]) for a,b in zip(report["samples"],report["samples"][1:]) for r in roles for side in sides)
assert report["max_half_frame_angle_step_deg"]<.1
assert all(report["max_motion_m"][r]>.0005 and report["max_motion_m"][clothes[r]]>.0005 for r in roles)
report["preview_max_motion_m"]={n:max(x["motion"][n] for x in report["samples"][:575]) for n in masks}
assert all(v>.0005 for v in report["preview_max_motion_m"].values())
assert all(len(selected[r])==3 for r in roles)
for r in roles:
    for side,p in shoulders[r].items():
        for row in report["samples"]:
            set_rotation(p,row["rotation_channels"][r][side])
            assert p.keyframe_insert(data_path=channel_name(p),frame=row["frame"],group=p.name)
    for fc in action_curves(rigs[r]):
        if fc.data_path not in target_paths(r):continue
        side=target_paths(r)[fc.data_path];assert len(fc.keyframe_points)==1439
        for k,row in zip(fc.keyframe_points,report["samples"]):
            k.co=(row["frame"],row["rotation_channels"][r][side][fc.array_index]);k.interpolation="LINEAR"
        fc.update()
def verify_curves():
    assert snapshot_actions()==original_actions
    assert all(curve_digest(hair_rigs[r])==hair_bindings[r]["base_curves"] for r in roles)
    assert modes=={r:{side:p.rotation_mode for side,p in shoulders[r].items()} for r in roles}
    total=0
    for r in roles:
        fc=[c for c in action_curves(rigs[r]) if c.data_path in target_paths(r)]
        expected={(path,i) for path,side in target_paths(r).items() for i in range(len(report["samples"][0]["rotation_channels"][r][side]))}
        assert {(c.data_path,c.array_index) for c in fc}==expected and len(fc)==len(expected)
        total+=len(fc)
        for c in fc:
            side=target_paths(r)[c.data_path];assert len(c.keyframe_points)==1439
            for k,row in zip(c.keyframe_points,report["samples"]):
                assert float(k.co.x)==row["frame"] and float(k.co.y)==row["rotation_channels"][r][side][c.array_index] and k.interpolation=="LINEAR"
    return {"roles":2,"bones":4,"channels":total,"keys_per_channel":1439,"rotation_modes":modes}
report["keyed_channels"]=verify_curves()
def verify_sample(tick):
    row=report["samples"][tick-2];state=full_state(tick)
    assert state_hash(state)==row["candidate_hash"] and channels()==row["rotation_channels"] and state_hash(expr())==row["facial_hash"] and state_hash(protected_pose())==row["protected_pose_hash"],(tick,"body state drift")
    verify_hair_binding()
for tick in range(2,1441):
    verify_sample(tick);report["exact_keyed_matches"]+=1
    if tick%240==0:save()
s.frame_set(1);bpy.context.view_layer.update()
blend=out/"trio-chapter02-body-preview.blend"
bpy.ops.wm.save_as_mainfile(filepath=str(blend))
bpy.ops.wm.open_mainfile(filepath=str(blend));s=bpy.context.scene
old={r:bpy.data.objects[r+".story_teeth_rigid"] for r in roles}
new={r:bpy.data.objects[r+".independent_dental_diagnostic"] for r in roles}
bodies={r:bpy.data.objects[r] for r in roles}
rigs={r:next(m.object for m in bodies[r].modifiers if m.type=="ARMATURE") for r in roles}
eye_rigs={r:bpy.data.objects[grounded["isolated_eye_rigs"][r]["clone"]] for r in roles}
hair_rigs={r:bpy.data.objects[hair_bindings[r]["clone"]] for r in roles}
shoulders=bind();cams={n:bpy.data.objects[n] for n in camera_names}
assert verify_curves()==report["keyed_channels"]
for n in masks:assert np.array_equal(weight_mask(n,group(n)),masks[n])
for tick in range(2,1441):
    verify_sample(tick);report["exact_reloaded_state_matches"]+=1
    if tick%240==0:save()
assert report["exact_trial_matches"]==report["exact_keyed_matches"]==report["exact_reloaded_state_matches"]==1439
report.update(candidate_saved=True,blend_file=blend.name,blend_sha256=sha(blend),sample_count=1439);save()
# One chronological 12-second preview covers the first three speakers.
# Keep exact source PCM alongside the lossy AAC playback audio.
start,end=1,288
assert {x["speaker"] for x in t["cues"][start-1:end] if x["speaker"] is not None}=={"Alex","Emma","Pip"}
with wave.open(str(preview_source),"rb") as w:
    assert (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getnframes(),w.getcomptype())==(1,2,24000,288000,"NONE")
    w.setpos((start-1)*1000);pcm=w.readframes((end-start+1)*1000)
assert len(pcm)==576000
audio_path=out/"preview-exact.wav"
with wave.open(str(audio_path),"wb") as w:
    w.setnchannels(1);w.setsampwidth(2);w.setframerate(24000);w.writeframes(pcm)
with wave.open(str(audio_path),"rb") as w:
    assert w.getnframes()==288000 and w.readframes(288000)==pcm
report["exact_pcm"]={"file":audio_path.name,"sha256":sha(audio_path),"pcm_sha256":hashlib.sha256(pcm).hexdigest(),"sample_count":288000}
assert report["exact_pcm"]==grounded["exact_pcm"] and audio_path.read_bytes()==(Path("gaze/output")/grounded["exact_pcm"]["file"]).read_bytes()
frames=Path("preview-frames").resolve();frames.mkdir(exist_ok=True)
s.render.engine="CYCLES";s.cycles.device="CPU";s.cycles.samples=8;s.cycles.use_denoising=True;s.cycles.seed=173;s.cycles.use_animated_seed=False
s.render.resolution_x=480;s.render.resolution_y=270;s.render.resolution_percentage=100
s.render.fps=24;s.render.fps_base=1;s.render.image_settings.file_format="PNG";s.render.image_settings.color_mode="RGB";s.render.image_settings.color_depth="8";s.render.film_transparent=False
assert not s.render.use_border
report["preview_frames"]=[]
events=[]
def pre(scene,*args):events.append((scene.frame_current,scene.camera.name))
bpy.app.handlers.render_pre.append(pre)
try:
    for f in range(start,end+1):
        verify_sample(2*f);h=state_hash(full_state(2*f));cue=t["cues"][f-1]
        assert h==report["samples"][2*f-2]["candidate_hash"] and material_signature()==material_before
        p=frames/f"{f:04d}.png";s.render.filepath=str(p);events.clear()
        bpy.ops.render.render(write_still=True)
        assert events==[(f,cue["camera"])]
        im=bpy.data.images.load(str(p),check_existing=False)
        try:assert tuple(im.size)==(480,270)
        finally:bpy.data.images.remove(im)
        assert state_hash(full_state(2*f))==h
        report["preview_frames"].append({"frame":f,"camera":cue["camera"],"actual_render_camera":events[0][1],"speaker":cue["speaker"],"scene_hash":h,"file":p.name,"sha256":sha(p),"bytes":p.stat().st_size})
        if f%24==0:save();print("TRIO_CHAPTER02_GROUNDED_PREVIEW",f,flush=True)
finally:bpy.app.handlers.render_pre.remove(pre)
assert sorted(p.name for p in frames.glob("*.png"))==[f"{f:04d}.png" for f in range(1,289)]
video=out/"trio-chapter02-body-preview.mp4"
subprocess.run(["ffmpeg","-hide_banner","-loglevel","error","-y","-framerate","24","-start_number","1","-i",str(frames/"%04d.png"),"-i",str(audio_path),"-map","0:v:0","-map","1:a:0","-c:v","libx264","-preset","medium","-crf","18","-pix_fmt","yuv420p","-c:a","aac","-b:a","128k","-ar","24000","-ac","1","-movflags","+faststart",str(video)],check=True)
probe=json.loads(subprocess.check_output(["ffprobe","-v","error","-count_frames","-show_streams","-show_format","-of","json",str(video)]))
v,a=[x for x in probe["streams"] if x["codec_type"]=="video"][0],[x for x in probe["streams"] if x["codec_type"]=="audio"][0]
assert len(probe["streams"])==2 and v["codec_name"]=="h264" and (v["width"],v["height"])==(480,270) and v["avg_frame_rate"]=="24/1" and int(v["nb_read_frames"])==288
assert a["codec_name"]=="aac" and int(a["sample_rate"])==24000 and a["channels"]==1
assert abs(float(v["duration"])-12)<1e-6 and abs(float(a["duration"])-12)<.05 and abs(float(probe["format"]["duration"])-12)<.05
assert abs(float(v.get("start_time",0)))<.001 and abs(float(a.get("start_time",0)))<.001
subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(video),"-map","0:v:0","-map","0:a:0","-f","null","-"],check=True)
decoded=subprocess.check_output(["ffmpeg","-v","error","-i",str(video),"-map","0:a:0","-f","s16le","-acodec","pcm_s16le","-"])
assert 288000<=len(decoded)//2<=289024
x=np.frombuffer(pcm,dtype="<i2").astype(np.float64);y=np.frombuffer(decoded,dtype="<i2").astype(np.float64)[:len(x)]
corr=float(np.corrcoef(x,y)[0,1]);assert math.isfinite(corr) and corr>.95
assert sha(source)==report["source_blend_sha256"] and sha(blend)==report["blend_sha256"] and sha(schedule)==report["motion_schedule_sha256"] and sha(preview_source)==report["preview_audio_sha256"] and sha(subtitle)==report["source_subtitle_sha256"] and material_signature()==material_before
report.update(diagnostic_pass=True,frame_count=288,duration_seconds=12,fps=24,width=480,height=270,cycles_samples=8,exact_render_state_matches=288,
video={"file":video.name,"sha256":sha(video),"bytes":video.stat().st_size,"video_frames":288,"video_duration":float(v["duration"]),"audio_duration":float(a["duration"]),"decoded_audio_samples":len(decoded)//2,"decoded_audio_correlation":corr},
limitations="Shoulder/clavicle elevation is a respiration-like motion proxy, not anatomical thoracic expansion or full-body weight shift. Phase-separated local shoulder pulses use independently screened bounded axes and side patterns, with exact zero window endpoints and adjacent half-frame requested-angle steps below 0.1 degrees. Three tested pulses per actor are required, including actual motion in the 12s preview. Hair alone uses a separate copy of the frozen source armature/action to preserve exact hair geometry; all previous hair/contact gates are retained. Source head, eye, arm local channels, facial and oral animation preserved; non-target geometry and source gaze contact counts exactly protected, original same-frame collision and geometry gates retained. Original full 30s PCM/timeline are unavailable; only the original exact 12s PCM is played. The motion schedule is derived from the byte-identical subtitle and frozen scene cues, validated against all original per-half-frame scene hashes during the full geometry regression. This is a preview-only candidate, not full chapter audio recovery or a production replacement. No continuous collision, calibrated gaze, phoneme, artistic, listening or production approval.")
save()
