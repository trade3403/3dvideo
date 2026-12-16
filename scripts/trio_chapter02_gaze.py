"""Chapter two binocular dialogue gaze with exact prior-motion preservation and matched preview."""
import bpy,json,hashlib,math,itertools,wave,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from trio_gaze_response import gaze_target
from pathlib import Path
from mathutils import Vector,Quaternion,Matrix
from mathutils.bvhtree import BVHTree
from bpy_extras.object_utils import world_to_camera_view
import numpy as np
out=Path("output").resolve();out.mkdir(exist_ok=True)
def sha(p):
    with open(p,"rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def read(p):return json.loads(Path(p).read_text())
source=Path("head/output/trio-chapter02-head-response.blend")
grounded=read("head/output/report.json");t=read("story/timeline.json")
flags=("ready_for_render","visual_acceptance","motion_naturalness_approved","new_asset_accepted","original_rigidity_gate_pass","original_zero_overlap_gate_waived","original_raw_oral_zero_pass","phoneme_sync_verified","continuous_collision_verified")
assert grounded["diagnostic_pass"] and grounded["candidate_saved"] and grounded["sample_count"]==grounded["exact_reloaded_state_matches"]==grounded["exact_trial_matches"]==grounded["exact_keyed_matches"]==len(grounded["samples"])==1439
assert grounded["story_id"]==t["story_id"]=="small_steps_trio_060_part2"
assert sha(source)==sha(bpy.data.filepath)==grounded["blend_sha256"]
assert sha("story/timeline.json")==grounded["timeline_sha256"] and sha("story/dialogue.wav")==grounded["audio_sha256"]
assert not any(grounded[k] for k in flags)
assert grounded["frame_count"]==288 and grounded["duration_seconds"]==12
for k in ("video","exact_pcm"):
    row=grounded[k];assert sha(Path("head/output")/row["file"])==row["sha256"]
assert [x["frame"] for x in grounded["samples"]]==[1+i*.5 for i in range(1439)]
assert all(x["cross_pair_checks"]==464 and x["cross_triangle_pairs"]==x["environment_triangle_pairs"]==0 and all(v==[0,0,0] for v in x["raw_oral"].values()) and x["oral_follow_pass"] and x["attachment_correction_pass"] and all(y["component_count"]==34 and not any(y["geometry"].values()) and y["relative_edge_change_vs_frozen_sample"]<.0005 for y in x["dental"].values()) and x["pass"] and x["own_contact_pass"] and x["protected_mesh_pass"] for x in grounded["samples"])
s=bpy.context.scene;roles=("Alex","Emma");labels=roles+("Pip",)
assert t["frames"]==720 and [x["role"] for x in t["lines"]]==["Alex","Emma","Pip"]*2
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
report.update(diagnostic_pass=False,candidate_saved=False,story_id=t["story_id"],source_blend_sha256=sha(source),source_head_report_sha256=sha("head/output/report.json"),timeline_sha256=sha("story/timeline.json"),audio_sha256=sha("story/dialogue.wav"),samples=[],images=[],exact_trial_matches=0,exact_keyed_matches=0,exact_reloaded_state_matches=0)
def save():(out/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False))
save()
sides=("L","R");eyes={r:r+".high-poly" for r in roles}
# Duplicate the eye armature controller, not the visible geometry. Skin,
# lashes, brows, oral carriers and clothing continue using the source rig.
s.frame_set(1);bpy.context.view_layer.update()
assert state_hash(full_state(2))==grounded["samples"][0]["candidate_hash"]
eye_rigs={};eye_modifier_names={}
report["isolated_eye_rigs"]={}
for r in roles:
    rig=rigs[r];ad=rig.animation_data
    assert ad and ad.action and ad.action_slot and not ad.drivers and not ad.nla_tracks
    ob=bpy.data.objects[eyes[r]]
    mods=[m for m in ob.modifiers if m.type=="ARMATURE"]
    assert len(mods)==1 and mods[0].object==rig
    assert len(rig.users_collection)>0
    clone=rig.copy();clone.data=rig.data.copy();clone.name=r+".DialogueEyeRig"
    rig.users_collection[0].objects.link(clone)
    clone.hide_render=True
    ca=clone.animation_data
    assert ca and ca.action==ad.action and not ca.drivers and not ca.nla_tracks
    slot_id=ad.action_slot.identifier
    ca.action=ad.action.copy()
    slot=next(x for x in ca.action.slots if x.identifier==slot_id)
    ca.action_slot=slot
    assert ca.action!=ad.action and ca.action_slot.identifier==slot_id
    assert {p.name for p in clone.pose.bones}=={p.name for p in rig.pose.bones}
    assert all(np.array_equal(np.array(p.bone.matrix_local),np.array(rig.pose.bones[p.name].bone.matrix_local)) for p in clone.pose.bones)
    mods[0].object=clone
    eye_rigs[r]=clone;eye_modifier_names[r]=mods[0].name
    report["isolated_eye_rigs"][r]={"source":rig.name,"clone":clone.name,"eye_mesh":ob.name,"modifier":mods[0].name,"source_action":ad.action.name_full,"clone_action":ca.action.name_full,"slot":slot_id}
    save()
def bind():
    return {r:{side:eye_rigs[r].pose.bones["eye."+side] for side in sides} for r in roles}
eye_bones=bind()
assert state_hash(full_state(2))==grounded["samples"][0]["candidate_hash"],"isolated eye rig changed frozen initial geometry"
save()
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
s.frame_set(1);bpy.context.view_layer.update()
original_modes={r:{side:p.rotation_mode for side,p in eye_bones[r].items()} for r in roles}
report["eye_rotation_modes"]=original_modes
save()
def masks_for(n,r):
    o=bpy.data.objects[n];ids={g.index for g in o.vertex_groups if g.name in {p.name for p in eye_bones[r].values()}}
    ev=o.evaluated_get(bpy.context.evaluated_depsgraph_get());m=ev.to_mesh()
    try:return np.array([any(x.group in ids and x.weight>1e-8 for x in v.groups) for v in m.vertices],dtype=bool)
    finally:ev.to_mesh_clear()
masks={};eye_masks={};front_local={};facial_attachment_masks={};eye_all_masks={};facial_attachments={r:[] for r in roles}
report["eye_binding"]={}
for r in roles:
    o=bpy.data.objects[eyes[r]]
    assert not o.hide_render and any(m.type=="ARMATURE" and m.object==eye_rigs[r] for m in o.modifiers)
    assert all(p.bone.use_deform and not p.constraints and not p.children for p in eye_bones[r].values())
    assert all(p.rotation_mode in ("QUATERNION","AXIS_ANGLE","XYZ","XZY","YXZ","YZX","ZXY","ZYX") for p in eye_bones[r].values()),(r,"unsupported eye mode")
    geom(o)
    p=vertices_cache[o.name]
    eye_masks[r]={}
    for side,bone in eye_bones[r].items():
        ids={g.index for g in o.vertex_groups if g.name==bone.name}
        assert ids
        ev=o.evaluated_get(bpy.context.evaluated_depsgraph_get());m=ev.to_mesh()
        try:mask=np.array([any(g.group in ids and g.weight>.5 for g in v.groups) for v in m.vertices],dtype=bool)
        finally:ev.to_mesh_clear()
        assert len(mask)==len(p) and mask.sum()>20
        eye_masks[r][side]=mask
        # Face-forward reference derived from the accepted front solo camera,
        # expressed in the moving head frame. It is a gaze-axis proxy, not
        # an iris/optical axis measurement. The visible MPFB eyes are used,
        # not the six legacy hidden iris/pupil/sclera meshes.
        cam=cams["Layout."+r+"Solo"]
        world_front=cam.matrix_world.to_3x3().col[2].normalized()
        head=rigs[r].matrix_world@rigs[r].pose.bones["head"].matrix
        front_local[r]=(head.to_quaternion().inverted()@world_front).normalized()
    assert not np.any(eye_masks[r]["L"]&eye_masks[r]["R"])
    masks[r]=masks_for(r,r)
    eye_all_masks[r]=masks_for(eyes[r],r)
    assert len(eye_all_masks[r])==len(p) and all(not np.any(mask&~eye_all_masks[r]) for mask in eye_masks[r].values())
    # Record original attachment weights even though the isolated eye
    # controller no longer animates those attachments.
    for n in mesh_names:
        if not n.startswith(r+".") or n not in (r+".eyelashes01",r+".eyebrow001"):continue
        ob=bpy.data.objects[n]
        assert not ob.hide_render and any(m.type=="ARMATURE" and m.object==rigs[r] for m in ob.modifiers),(n,"face accessory binding")
        geom(ob);mask=masks_for(n,r)
        assert len(mask)==len(vertices_cache[n])
        facial_attachments[r].append(n)
        facial_attachment_masks[n]=mask
    report["eye_binding"][r]={"mesh":o.name,"bone_names":[p.name for p in eye_bones[r].values()],"vertices_per_eye":{k:int(v.sum()) for k,v in eye_masks[r].items()},"body_eye_weight_vertices":int(masks[r].sum()),"head_local_forward_proxy":list(front_local[r])}
report["facial_attachment_binding"]={n:{"role":r,"vertices":len(facial_attachment_masks[n]),"eye_weighted_vertices":int(facial_attachment_masks[n].sum()),"mask_sha256":hashlib.sha256(facial_attachment_masks[n].tobytes()).hexdigest()} for r in roles for n in facial_attachments[r]}
assert "Alex.eyelashes01" in facial_attachment_masks and facial_attachment_masks["Alex.eyelashes01"].any(),("observed lash change is not supported by actual eye weights",report["facial_attachment_binding"])
save()
def expr():
    dg=bpy.context.evaluated_depsgraph_get()
    return {r:{k.name:float(k.value) for k in bodies[r].data.shape_keys.evaluated_get(dg).key_blocks} for r in roles}
def head_mats():return {r:np.array(rigs[r].matrix_world@rigs[r].pose.bones["head"].matrix).tolist() for r in roles}
def own_counts():
    return {r:{n:hits(lazy(vertices_cache[r],triangles_cache[r]),lazy(vertices_cache[n],triangles_cache[n])) for n in (clothes[r],hair[r])} for r in roles}
def channels():
    return {r:{side:get_rotation(p) for side,p in eye_bones[r].items()} for r in roles}
def target_paths(r):
    return {p.path_from_id(channel_name(p)):side for side,p in eye_bones[r].items()}
def all_eye_rotation_paths(r):
    return {p.path_from_id(name) for p in eye_bones[r].values() for name in ("rotation_quaternion","rotation_axis_angle","rotation_euler")}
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
def snapshot_actions():
    result={}
    for r in roles:
        rig=rigs[r];ad=rig.animation_data
        assert ad and ad.action and ad.action_slot and not any(not n.mute for n in ad.nla_tracks)
        result[r]={"action":ad.action.name_full,"slot":ad.action_slot.identifier,"curves":curve_digest(rig),"clone_base_curves":curve_digest(eye_rigs[r],target_paths(r)),
            "drivers":state_hash([(fc.data_path,fc.array_index,fc.driver.expression) for fc in ad.drivers]),"nla":state_hash([(n.name,n.mute) for n in ad.nla_tracks]),
            "face":curve_digest(bodies[r].data.shape_keys),"face_accessory_actions":{n:{"object":curve_digest(bpy.data.objects[n]),"shape_keys":curve_digest(bpy.data.objects[n].data.shape_keys)} for n in facial_attachments[r]},"clothes":curve_digest(bpy.data.objects[clothes[r]]),"hair":curve_digest(bpy.data.objects[hair[r]]),"dental":curve_digest(new[r].data.shape_keys),"tongue":curve_digest(bpy.data.objects[r+".story_tongue"].data.shape_keys)}
    return result
for r in roles:
    assert not any(fc.data_path in all_eye_rotation_paths(r) for fc in action_curves(rigs[r]))
    assert not any(fc.data_path in all_eye_rotation_paths(r) for fc in action_curves(eye_rigs[r]))
    assert not any(fc.data_path in all_eye_rotation_paths(r) for fc in rigs[r].animation_data.drivers)
    assert curve_digest(rigs[r])==curve_digest(eye_rigs[r]),(r,"cloned base action differs")
original_actions=snapshot_actions()
report["protected_action_hashes"]=original_actions
def norm(v):
    return v.normalized()
def angle(a,b):
    return math.degrees(a.angle(b))
def verify_eye_rig_binding():
    for r in roles:
        src=rigs[r];clone=eye_rigs[r];meta=report["isolated_eye_rigs"][r]
        assert src.name==meta["source"] and clone.name==meta["clone"] and clone.hide_render
        assert bpy.data.objects[eyes[r]].modifiers[eye_modifier_names[r]].object==clone
        assert src.animation_data.action.name_full==meta["source_action"]
        assert clone.animation_data.action.name_full==meta["clone_action"] and clone.animation_data.action_slot.identifier==meta["slot"]
        assert src.animation_data.action!=clone.animation_data.action
        assert np.array_equal(np.array(src.matrix_world),np.array(clone.matrix_world))
        for p in clone.pose.bones:
            if p.name in {x.name for x in eye_bones[r].values()}:continue
            assert np.array_equal(np.array(p.matrix),np.array(src.pose.bones[p.name].matrix)),(r,p.name,"cloned non-eye pose differs")
        for n in mesh_names:
            if n==eyes[r]:continue
            assert all(m.type!="ARMATURE" or m.object!=clone for m in bpy.data.objects[n].modifiers),(r,n,"unexpected clone consumer")
def assess(tick):
    st=full_state(tick);f=tick/2;prior=grounded["samples"][tick-2]
    assert state_hash(st)==prior["candidate_hash"],(f,"source state mismatch")
    verify_eye_rig_binding()
    for r in roles:
        for side,p in eye_bones[r].items():
            assert np.array_equal(np.array(p.matrix),np.array(rigs[r].pose.bones[p.name].matrix)),(f,r,side,"cloned eye rest pose differs")
    verts={n:vertices_cache[n] for n in mesh_names};tris={n:triangles_cache[n] for n in mesh_names}
    face=expr();heads=head_mats();own0=own_counts()
    assert own0==prior["own_contacts_after"]
    def accessory_contacts():
        return {n:{"body":hits(lazy(vertices_cache[r],triangles_cache[r]),lazy(vertices_cache[n],triangles_cache[n])),
                   "eye":hits(lazy(vertices_cache[eyes[r]],triangles_cache[eyes[r]]),lazy(vertices_cache[n],triangles_cache[n]))} for r in roles for n in facial_attachments[r]}
    accessory_contacts_before=accessory_contacts()
    for r in roles:
        assert np.array_equal(masks_for(r,r),masks[r])
        assert np.array_equal(masks_for(eyes[r],r),eye_all_masks[r])
        for n in facial_attachments[r]:
            assert np.array_equal(masks_for(n,r),facial_attachment_masks[n]),(f,n,"source weight mask drift")
    original=channels()
    gaze={};centers={r:{side:Vector(verts[eyes[r]][mask].mean(0)) for side,mask in eye_masks[r].items()} for r in roles}
    targets={r:(centers[r]["L"]+centers[r]["R"])*.5 for r in roles}
    targets["Pip"]=Vector(np.concatenate([verts["Robot.Eye.L"],verts["Robot.Eye.R"]]).mean(0))
    try:
        for r in roles:
            target,weight=gaze_target(t["lines"],r,f)
            head=rigs[r].matrix_world@rigs[r].pose.bones["head"].matrix
            front=norm(head.to_quaternion()@front_local[r])
            gaze[r]={"target":target,"weight":weight,"eyes":{}}
            for side,p in eye_bones[r].items():
                center=centers[r][side]
                aim=norm(targets[target]-center) if target else front
                diff=front.rotation_difference(aim)
                degrees=min(12.,angle(front,aim))*weight
                world_axis=diff.axis
                world=eye_rigs[r].matrix_world@p.matrix
                axis=norm(world.to_quaternion().inverted()@world_axis)
                q=Quaternion(axis,math.radians(degrees))
                if degrees>0.:compose(p,original[r][side],q)
                gaze[r]["eyes"][side]={"proxy_before_deg":angle(front,aim),"requested_deg":degrees,"center":list(center),"target_point":list(targets[target]) if target else None,"front":list(front),"aim":list(aim),"matrix_before":np.array(world).tolist()}
        after=full_state(tick,advance=False)
        assert expr()==face and head_mats()==heads and material_signature()==material_before
        verify_eye_rig_binding()
        assert all(st[k]==after[k] for k in ("cameras","lights","visible","camera"))
        max_body_drift=0.;motion={};accessory_motion={};eye_unweighted_drift={}
        for n in mesh_names:
            x=dict(st["meshes"][n]);y=dict(after["meshes"][n]);r=group(n)
            if r in roles and n==eyes[r]:
                assert np.array_equal(tris[n],triangles_cache[n]),(f,n,"eye dependency triangle topology changed")
                x.pop("hash");y.pop("hash")
            assert x==y,(f,n,"protected mesh changed")
            if n in facial_attachment_masks:
                mask=facial_attachment_masks[n]
                assert np.array_equal(masks_for(n,r),mask),(f,n,"posed eye mask drift")
                delta=np.linalg.norm(vertices_cache[n]-verts[n],axis=1)
                assert len(delta)==len(mask)
                outside=float(delta[~mask].max()) if (~mask).any() else 0.
                maximum=float(delta.max())
                accessory_motion[n]={"max_m":maximum,"non_eye_weighted_max_m":outside,"eye_weighted_vertices":int(mask.sum())}
                assert outside==0. and maximum==0.,(f,n,"isolated eye action changed protected accessory",accessory_motion[n])
        accessory_contacts_after=accessory_contacts()
        for r in roles:
            delta=np.linalg.norm(vertices_cache[r]-verts[r],axis=1)
            assert masks[r].shape==delta.shape
            if (~masks[r]).any():max_body_drift=max(max_body_drift,float(delta[~masks[r]].max()))
            assert np.array_equal(masks_for(r,r),masks[r]) and np.array_equal(masks_for(eyes[r],r),eye_all_masks[r])
            ed=np.linalg.norm(vertices_cache[eyes[r]]-verts[eyes[r]],axis=1)
            em=eye_all_masks[r]
            eye_unweighted_drift[r]=float(ed[~em].max()) if (~em).any() else 0.
            assert eye_unweighted_drift[r]<1e-5,(f,r,"unweighted eye mesh drift")
            motion[r]={}
            for side,p in eye_bones[r].items():
                row=gaze[r]["eyes"][side];B=np.array(row["matrix_before"]);A=np.array(eye_rigs[r].matrix_world@p.matrix);D=A@np.linalg.inv(B);R=D[:3,:3]
                assert np.max(np.abs(R.T@R-np.eye(3)))<1e-5 and abs(np.linalg.det(R)-1)<1e-5
                v=Vector(R@np.array(row["front"]));aim=Vector(row["aim"])
                row["proxy_after_deg"]=angle(v,aim)
                row["actual_rotation_deg"]=math.degrees(math.acos(float(np.clip((np.trace(R)-1)/2,-1,1))))
                assert abs(row["actual_rotation_deg"]-row["requested_deg"])<.1
                assert row["proxy_after_deg"]<=row["proxy_before_deg"]+.1
                mask=eye_masks[r][side];p0=verts[eyes[r]][mask];p1=vertices_cache[eyes[r]][mask]
                expected=p0@R.T+D[:3,3]
                row["mesh_follow_max_m"]=float(np.linalg.norm(p1-expected,axis=1).max())
                motion[r][side]=float(np.linalg.norm(p1-p0,axis=1).max())
                # The visible eye mesh must actually follow the eye bone,
                # not merely report a rotated control with no visible effect.
                assert row["mesh_follow_max_m"]<.0001 and motion[r][side]<.01,(f,r,side,row)
        assert max_body_drift<1e-5
        groups={r:{n:lazy(vertices_cache[n],triangles_cache[n]) for n in after["visible"] if group(n)==r} for r in labels}
        assert [len(groups[r]) for r in labels]==[8,8,25]
        cross=checks=0
        for a,b in itertools.combinations(groups,2):
            for x,y in itertools.product(groups[a].values(),groups[b].values()):checks+=1;cross+=hits(x,y)
        env=sum(hits(g,lazy(vertices_cache[n],triangles_cache[n])) for q in groups.values() for g in q.values() for n in ("Trio.StudioFloor","Trio.StudioBackdrop"))
        oral={r:[hits(groups[r][r],groups[r][new[r].name]),hits(groups[r][new[r].name],groups[r][r+".story_tongue"]),hits(groups[r][r],groups[r][r+".story_tongue"])] for r in roles}
        own=own_counts()
        points={r:np.concatenate([g[0] for g in groups[r].values()]) for r in labels}
        tree,top=floor_bvh();contact={r:contacts(p,tree,top) for r,p in points.items()}
        gaps={"Alex_Emma":float(points["Emma"][:,0].min()-points["Alex"][:,0].max()),"Emma_Pip":float(points["Pip"][:,0].min()-points["Emma"][:,0].max()),"Alex_Pip":float(points["Pip"][:,0].min()-points["Alex"][:,0].max())}
        hp=np.concatenate([points[r] for r in roles]);rp=points["Pip"]
        wm=xy_margin(ndc(np.concatenate([hp,rp]),cams["Layout.TrioWide"]));pm=xy_margin(ndc(rp,cams["Layout.PipSolo"]));intr=float(ndc(hp,cams["Layout.PipSolo"])[:,0].max())
        close_ok=True
        if s.camera.name in ("Layout.AlexSolo","Layout.EmmaSolo"):
            r="Alex" if s.camera.name=="Layout.AlexSolo" else "Emma"
            close=xy_margin(ndc(np.concatenate([groups[r][new[r].name][0],groups[r][r+".story_tongue"][0],vertices_cache[eyes[r]]]),s.camera))
            q=ndc(rp,s.camera);close_ok=bool(close>.035 and (q[:,0].min()>1 or q[:,0].max()<0 or q[:,1].min()>1 or q[:,1].max()<0))
        dental_exact=all(st["meshes"][n]==after["meshes"][n] for n in oral_names)
        own_ok=all(own[r][n]<=own0[r][n] for r in roles for n in own[r])
        gate=bool(dental_exact and checks==464 and cross==env==0 and all(v==[0,0,0] for v in oral.values()) and own_ok and min(gaps.values())>=.06 and all(0<=v["clearance"]<=.002 for q in contact.values() for v in q.values()) and wm>.035 and pm>.035 and intr<-.01 and close_ok)
        return {"frame":f,"candidate_hash":state_hash(after),"rotation_channels":channels(),"gaze":gaze,"motion":motion,"facial_hash":state_hash(face),"head_hash":state_hash(heads),"body_non_eye_drift":max_body_drift,"eye_nonweighted_drift":eye_unweighted_drift,"facial_attachment_motion":accessory_motion,"facial_attachment_contacts_before":accessory_contacts_before,"facial_attachment_contacts_after":accessory_contacts_after,"dental_exact":dental_exact,"protected_mesh_pass":True,"cross_pair_checks":checks,"cross_triangle_pairs":cross,"environment_triangle_pairs":env,"raw_oral":oral,"own_contact_pass":own_ok,"own_contacts_before":own0,"own_contacts_after":own,"contacts":contact,"actual_x_gaps":gaps,"wide_margin":wm,"pip_margin":pm,"pip_human_max_x":intr,"closeup_pass":close_ok,"pass":gate}
    finally:
        for r in roles:
            for side,p in eye_bones[r].items():set_rotation(p,original[r][side])
        assert state_hash(full_state(tick,advance=False))==state_hash(st),(f,"restore drift")
for tick in range(2,1441):
    try:row=assess(tick)
    except Exception as e:
        report["rejected_frame"]=tick/2;report["error"]=str(e);save();raise
    if not row["pass"]:
        report["rejected_sample"]=row;save();raise AssertionError((tick,"gaze geometry gate"))
    report["samples"].append(row);report["exact_trial_matches"]+=1
    if tick%120==0:save();print("TRIO_GAZE_TRIAL",tick/2,flush=True)
report["max_eye_motion_m"]={r:{side:max(x["motion"][r][side] for x in report["samples"]) for side in sides} for r in roles}
report["max_eye_rotation_deg"]={r:{side:max(x["gaze"][r]["eyes"][side]["actual_rotation_deg"] for x in report["samples"]) for side in sides} for r in roles}
assert all(v>.0005 for q in report["max_eye_motion_m"].values() for v in q.values())
assert all(v>3 for q in report["max_eye_rotation_deg"].values() for v in q.values())
for r in roles:
    for side,p in eye_bones[r].items():
        for row in report["samples"]:
            set_rotation(p,row["rotation_channels"][r][side])
            assert p.keyframe_insert(data_path=channel_name(p),frame=row["frame"],group=p.name)
    for fc in action_curves(eye_rigs[r]):
        if fc.data_path not in target_paths(r):continue
        side=target_paths(r)[fc.data_path];assert len(fc.keyframe_points)==1439
        for k,row in zip(fc.keyframe_points,report["samples"]):
            k.co=(row["frame"],row["rotation_channels"][r][side][fc.array_index]);k.interpolation="LINEAR"
        fc.update()
def verify_curves():
    assert snapshot_actions()==original_actions,"protected source animation drift"
    assert {r:{side:p.rotation_mode for side,p in eye_bones[r].items()} for r in roles}==original_modes
    total=0
    for r in roles:
        fc=[c for c in action_curves(eye_rigs[r]) if c.data_path in target_paths(r)]
        expected={(path,i) for path,side in target_paths(r).items() for i in range(len(report["samples"][0]["rotation_channels"][r][side]))}
        assert len(fc)==len(expected) and {(c.data_path,c.array_index) for c in fc}==expected
        total+=len(fc)
        for c in fc:
            side=target_paths(r)[c.data_path];assert len(c.keyframe_points)==1439
            for k,row in zip(c.keyframe_points,report["samples"]):
                assert float(k.co.x)==row["frame"] and float(k.co.y)==row["rotation_channels"][r][side][c.array_index] and k.interpolation=="LINEAR"
    return {"roles":2,"eyes":4,"channels":total,"keys_per_channel":1439,"rotation_modes":original_modes}
report["keyed_channels"]=verify_curves()
def verify_sample(tick):
    row=report["samples"][tick-2];state=full_state(tick)
    assert state_hash(state)==row["candidate_hash"] and channels()==row["rotation_channels"] and state_hash(expr())==row["facial_hash"] and state_hash(head_mats())==row["head_hash"],(tick,"gaze state drift")
    verify_eye_rig_binding()
for tick in range(2,1441):
    verify_sample(tick);report["exact_keyed_matches"]+=1
    if tick%240==0:save()
s.frame_set(1);bpy.context.view_layer.update()
blend=out/"trio-chapter02-gaze.blend"
bpy.ops.wm.save_as_mainfile(filepath=str(blend))
bpy.ops.wm.open_mainfile(filepath=str(blend));s=bpy.context.scene
old={r:bpy.data.objects[r+".story_teeth_rigid"] for r in roles}
new={r:bpy.data.objects[r+".independent_dental_diagnostic"] for r in roles}
bodies={r:bpy.data.objects[r] for r in roles}
rigs={r:next(m.object for m in bodies[r].modifiers if m.type=="ARMATURE") for r in roles}
eye_rigs={r:bpy.data.objects[report["isolated_eye_rigs"][r]["clone"]] for r in roles}
eye_bones=bind();cams={n:bpy.data.objects[n] for n in camera_names}
assert verify_curves()==report["keyed_channels"]
for r in roles:
    assert np.array_equal(masks_for(r,r),masks[r]) and np.array_equal(masks_for(eyes[r],r),eye_all_masks[r])
    for n in facial_attachments[r]:
        assert np.array_equal(masks_for(n,r),facial_attachment_masks[n]),(n,"eye accessory weight mask reload drift")
for tick in range(2,1441):
    verify_sample(tick);report["exact_reloaded_state_matches"]+=1
    if tick%240==0:save()
assert report["exact_trial_matches"]==report["exact_keyed_matches"]==report["exact_reloaded_state_matches"]==1439
report.update(candidate_saved=True,blend_file=blend.name,blend_sha256=sha(blend),sample_count=1439);save()
# One chronological 12-second preview covers the first three speakers.
# Keep exact source PCM alongside the lossy AAC playback audio.
start,end=1,288
assert {x["speaker"] for x in t["cues"][start-1:end] if x["speaker"] is not None}=={"Alex","Emma","Pip"}
with wave.open("story/dialogue.wav","rb") as w:
    assert (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getnframes(),w.getcomptype())==(1,2,24000,720000,"NONE")
    w.setpos((start-1)*1000);pcm=w.readframes((end-start+1)*1000)
assert len(pcm)==576000
audio_path=out/"preview-exact.wav"
with wave.open(str(audio_path),"wb") as w:
    w.setnchannels(1);w.setsampwidth(2);w.setframerate(24000);w.writeframes(pcm)
with wave.open(str(audio_path),"rb") as w:
    assert w.getnframes()==288000 and w.readframes(288000)==pcm
report["exact_pcm"]={"file":audio_path.name,"sha256":sha(audio_path),"pcm_sha256":hashlib.sha256(pcm).hexdigest(),"sample_count":288000}
assert report["exact_pcm"]==grounded["exact_pcm"] and audio_path.read_bytes()==(Path("head/output")/grounded["exact_pcm"]["file"]).read_bytes()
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
video=out/"trio-chapter02-gaze-preview.mp4"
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
assert sha(source)==report["source_blend_sha256"] and sha(blend)==report["blend_sha256"] and sha("story/timeline.json")==report["timeline_sha256"] and sha("story/dialogue.wav")==report["audio_sha256"] and material_signature()==material_before
report.update(diagnostic_pass=True,frame_count=288,duration_seconds=12,fps=24,width=480,height=270,cycles_samples=8,exact_render_state_matches=288,
video={"file":video.name,"sha256":sha(video),"bytes":video.stat().st_size,"video_frames":288,"video_duration":float(v["duration"]),"audio_duration":float(a["duration"]),"decoded_audio_samples":len(decoded)//2,"decoded_audio_correlation":corr},
limitations="Dialogue-selected binocular gaze uses actual eye bone transforms and visible weighted MPFB eye geometry; head-local camera-front axis is a proxy, not measured optical gaze or anatomical fixation. Both visible eyes must move and improve proxy target angle. Visible eye meshes alone use isolated copied armature controllers with copied original base actions. Source rig, skin, lash, brow, head, arm, face, dental, tongue and garment correction states are exactly protected; no original weights removed. All original mesh triangle indices remain exact, except no exception is made for eye tessellation either. Eye/body accessory BVH contacts are separately recorded diagnostics, not signed penetration or new acceptance gates; exact oral geometry inherits source 34-component dental gates, raw oral/cross/environment and own clothing/hair counts rechecked at every half-frame. No new breath, blink, expression, phoneme, continuous collision, artistic, listening or production acceptance.")
save()
