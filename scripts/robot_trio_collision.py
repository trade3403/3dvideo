"""Sampled trio collision and support gate, with bounded static human floor alignment.
Only direct designed mechanical attachments may have triangle overlap.
No continuous collision, containment, penetration depth or human self-collision claim.
"""
import bpy,json,hashlib,math,itertools
import numpy as np
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from bpy_extras.object_utils import world_to_camera_view
out=Path("output").resolve();out.mkdir(exist_ok=True)
prior=Path("layout")
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
source=json.loads((prior/"report.json").read_text())
assert source["diagnostic_pass"] and source["layout_gate_pass"] and source["sample_count"]==287
assert sha(bpy.data.filepath)==source["blend_sha256"]=="b49c0b72203651b25db138cf0370e06fa36e25fed02a4d5363ba74f1f62d8d97"
s=bpy.context.scene
assert (s.frame_start,s.frame_end,s.render.fps,s.render.fps_base)==(1,144,24,1)
assert (s.render.resolution_x,s.render.resolution_y,s.render.resolution_percentage)==(960,540,100)
assert s.render.engine=="CYCLES" and s.cycles.device=="CPU" and s.cycles.samples==16
H=float(source["human_height"])
report={"diagnostic_pass":False,"sampled_cross_surface_gate_pass":False,
        "sampled_robot_nonattachment_gate_pass":False,"continuous_collision_verified":False,
        "full_collision_verified":False,"visual_acceptance":False,"human_dialogue_verified":False,
        "samples":[],"renders":[]}
def save():(out/"report.json").write_text(json.dumps(report,indent=2))
save()
roles=("Alex","Emma")
def get_objects():
    humans={r:sorted([o for o in s.objects if o.type=="MESH" and o.name.startswith("Layout."+r)],key=lambda x:x.name) for r in roles}
    robot=sorted([o for o in s.objects if o.type=="MESH" and o.name.startswith("Robot.")],key=lambda x:x.name)
    assert sum(map(len,humans.values()))==16 and len(robot)==27
    return humans,robot
humans,robot=get_objects()
def at(tick):
    f,h=divmod(tick,2);s.frame_set(f,subframe=h*.5);bpy.context.view_layer.update()
def geometry(o):
    ev=o.evaluated_get(bpy.context.evaluated_depsgraph_get());mesh=ev.to_mesh()
    try:
        mesh.calc_loop_triangles()
        p=np.array([tuple(ev.matrix_world@v.co) for v in mesh.vertices],dtype=np.float64)
        t=[tuple(x.vertices) for x in mesh.loop_triangles]
        assert len(p)>0 and t and np.isfinite(p).all()
        return p,p.min(0),p.max(0),BVHTree.FromPolygons([Vector(v) for v in p],t,all_triangles=True,epsilon=0.)
    finally:ev.to_mesh_clear()
def hits(a,b):
    if np.any(a[2]<b[1]) or np.any(b[2]<a[1]):return 0,False
    return len(a[3].overlap(b[3])),True
def hash_local(o):
    return hashlib.sha256(repr(([tuple(v.co) for v in o.data.vertices],[tuple(p.vertices) for p in o.data.polygons])).encode()).hexdigest()
local_hash={o.name:hash_local(o) for o in robot+[o for v in humans.values() for o in v]}
at(2)
floor=bpy.data.objects["Layout.StudioFloor"];wall=bpy.data.objects["Layout.StudioBackdrop"]
floor_top=float(geometry(floor)[2][2])
assert abs(floor_top)<100*H
# Align each frozen human independently to the existing floor. Preserve all meshes
# in each character by the exact same translation; no deformation or rig edit.
support={}
for r,objects in humans.items():
    old={o.name:geometry(o)[0] for o in objects}
    low=min(float(p[:,2].min()) for p in old.values())
    dz=floor_top+.002*H-low
    assert abs(dz)<.15*H,(r,"floor correction too large",dz)
    for o in objects:
        assert o.parent is None and not o.animation_data and not o.constraints
        o.location.z+=dz
    bpy.context.view_layer.update()
    max_error=max(float(np.abs(geometry(o)[0]-old[o.name]-np.array([0.,0.,dz])).max()) for o in objects)
    assert max_error<2e-6,(r,max_error)
    after=min(float(geometry(o)[1][2]) for o in objects)-floor_top
    assert abs(after-.002*H)<2e-6
    support[r]={"before_floor_gap":low-floor_top,"translation_z":dz,"after_floor_gap":after,"geometry_translation_error":max_error}
report["support_correction"]=support
save()
# Repair only the measured left elbow shell interference. Do not exempt the pair.
# Compare the exact original layout with the verified failed report before editing.
failed_path=Path("failed/report.json")
assert sha(failed_path.parent/"../failed.zip")=="6a44ec28dd2716edf951db483e35562e0bc792b9a36fbcf5db7281b988da81fd"
failed=json.loads(failed_path.read_text())
assert failed["sample_count"]==287 and failed["nonattachment_failure_samples"]==24
assert failed["robot_nonattachment_overlap_peaks"]=={"Robot.Forearm.L | Robot.UpperArm.L":28}
elbow=bpy.data.objects["Robot.Elbow.L"]
assert elbow.rotation_mode=="XYZ" and not elbow.constraints and elbow.animation_data and elbow.animation_data.action
upper=bpy.data.objects["Robot.UpperArm.L"];fore=bpy.data.objects["Robot.Forearm.L"]
affected={"Robot.ElbowJoint.L","Robot.Forearm.L","Robot.Hand.L"}
assert {o.name for o in elbow.children_recursive if o.type=="MESH"}==affected
def matrices():
    dg=bpy.context.evaluated_depsgraph_get()
    return {o.name:np.array(o.evaluated_get(dg).matrix_world) for o in robot}
before_matrices={};before_angles={};original_hits={}
for tick in range(2,289):
    at(tick);before_matrices[tick]=matrices()
    before_angles[tick]=float(elbow.rotation_euler.y)
    assert abs(elbow.rotation_euler.x)<1e-8 and abs(elbow.rotation_euler.z)<1e-8
    n,_=hits(geometry(upper),geometry(fore))
    expected=sum(x["overlaps"] for x in failed["samples"][tick-2]["unexpected"] if x["pair"]==["Robot.Forearm.L","Robot.UpperArm.L"])
    assert n==expected,(tick,n,expected)
    if n:original_hits[tick]=n
assert len(original_hits)==24 and max(original_hits.values())==28
# Keep the original action intact. A local rotation limit operates after
# interpolation, rather than rewriting keys and changing the half-frame curve.
assert all(0<angle<math.pi/2 for angle in before_angles.values())
peak=math.degrees(max(before_angles.values()))
assert 18<peak<70 and abs(before_angles[2]-before_angles[288])<1e-6
action=elbow.animation_data.action
slot=elbow.animation_data.action_slot
curves=[fc for layer in action.layers for strip in layer.strips
        if strip.type=="KEYFRAME" for bag in strip.channelbags if bag.slot_handle==slot.handle
        for fc in bag.fcurves]
assert len([fc for fc in curves if fc.data_path=="rotation_euler" and fc.array_index==1])==1
def curve_signature():
    return hashlib.sha256(repr([(fc.data_path,fc.array_index,fc.extrapolation,
        [(tuple(k.co),tuple(k.handle_left),tuple(k.handle_right),k.interpolation,k.handle_left_type,k.handle_right_type)
         for k in fc.keyframe_points]) for fc in curves]).encode()).hexdigest()
curve_hash=curve_signature()
# Previous retry established 55 degrees with key edits, but failed interpolation
# protection. Independently search again using a non-destructive constraint.
limit=elbow.constraints.new("LIMIT_ROTATION")
limit.name="Pip.LeftElbow.SampledClearanceLimit"
limit.owner_space="LOCAL";limit.use_limit_x=False;limit.use_limit_z=False
limit.use_limit_y=True;limit.min_y=0.;limit.use_transform_limit=False
trials=[];selected=None
for cap in range(55,17,-1):
    limit.max_y=math.radians(cap)
    bpy.context.view_layer.update()
    count=0;maximum=0
    for tick in range(2,289):
        at(tick);n,_=hits(geometry(upper),geometry(fore))
        count+=int(n>0);maximum=max(maximum,n)
    trials.append({"cap_degrees":cap,"failure_samples":count,"peak_triangle_overlaps":maximum})
    if not count:
        selected=cap;break
report["elbow_repair"]={"original_peak_degrees":peak,"original_failure_samples":len(original_hits),
                         "original_overlap_peak":28,"trials":trials,"selected_cap_degrees":selected,
                         "source_action_curve_sha256":curve_hash,
                         "method":"Independent LOCAL Y rotation limit after interpolation; original action and attachment allowlist unchanged."}
save()
assert selected is not None,"no feasible left elbow cap; no candidate"
assert peak-selected<35,(peak,selected)
assert curve_signature()==curve_hash
def evaluated_elbow_angle():
    dg=bpy.context.evaluated_depsgraph_get()
    ev=elbow.evaluated_get(dg)
    parent=elbow.parent.evaluated_get(dg)
    local=elbow.matrix_parent_inverse.inverted() @ parent.matrix_world.inverted() @ ev.matrix_world
    return local.to_quaternion().to_euler("XYZ").y
protected_drift=0.;max_angle_change=0.;changed_ticks=[];hand_positions=[];raw_curve_drift=0.
for tick in range(2,289):
    at(tick);m=matrices()
    raw=float(elbow.rotation_euler.y)
    raw_curve_drift=max(raw_curve_drift,abs(raw-before_angles[tick]))
    assert raw==before_angles[tick],(tick,raw,before_angles[tick])
    drift=max(float(np.abs(m[n]-before_matrices[tick][n]).max()) for n in m if n not in affected)
    protected_drift=max(protected_drift,drift)
    a=evaluated_elbow_angle()
    expected=min(before_angles[tick],math.radians(selected))
    assert abs(a-expected)<1e-6,(tick,a,expected)
    delta=abs(expected-before_angles[tick]);max_angle_change=max(max_angle_change,delta)
    if delta>1e-6:changed_ticks.append(tick/2)
    else:assert max(float(np.abs(m[n]-before_matrices[tick][n]).max()) for n in affected)<1e-6
    hand_positions.append(m["Robot.Hand.L"][:3,3])
assert protected_drift==0 and raw_curve_drift==0 and curve_signature()==curve_hash
assert changed_ticks and changed_ticks[0]>1 and changed_ticks[-1]<144
hand_travel=max(float(np.linalg.norm(x-hand_positions[0])) for x in hand_positions)
assert .1*H<hand_travel< H
report["elbow_repair"].update({"protected_matrix_drift":protected_drift,
    "raw_curve_drift":raw_curve_drift,"action_curve_unchanged":True,
    "max_angle_change_degrees":math.degrees(max_angle_change),"changed_samples":changed_ticks,
    "affected_meshes":sorted(affected),"hand_travel":hand_travel,"repair_pass":True})
save()
# Explicit direct joints or surface decorations only; no broad pair exemption.
allow={}
def joint(a,b,reason):
    k=tuple(sorted(("Robot."+a,"Robot."+b)));assert k not in allow;allow[k]=reason
joint("Torso","ChestPanel","mounted chest display")
joint("ChestPanel","ChestLight","mounted indicator")
joint("Torso","Neck","fixed neck mount")
joint("Neck","HeadShell","head pivot connection")
joint("HeadShell","FaceScreen","mounted face display")
for side in ("L","R"):
    joint("HeadShell","Ear."+side,"mounted ear")
    joint("FaceScreen","Eye."+side,"display element")
    joint("Torso","ShoulderJoint."+side,"shoulder mount")
    joint("ShoulderJoint."+side,"UpperArm."+side,"shoulder pivot")
    joint("UpperArm."+side,"ElbowJoint."+side,"elbow pivot")
    joint("ElbowJoint."+side,"Forearm."+side,"elbow pivot")
    joint("Forearm."+side,"Hand."+side,"fixed hand mount")
    joint("Torso","Leg."+side,"leg mount")
    joint("Leg."+side,"Foot."+side,"foot mount")
for state in ("neutral","open","smile"):joint("FaceScreen","Mouth."+state,"display element")
assert all(a in local_hash and b in local_hash for a,b in allow)
report["attachment_allowlist"]=[{"pair":list(k),"reason":v} for k,v in sorted(allow.items())]
report["attachment_overlap_peaks"]={ " | ".join(k):0 for k in allow}
report["robot_nonattachment_overlap_peaks"]={}
report["human_own_surface_overlap_counts"]={}
def static_geometry():
    g={r:{o.name:geometry(o) for o in objects} for r,objects in humans.items()}
    env={o.name:geometry(o) for o in (bpy.data.objects["Layout.StudioFloor"],bpy.data.objects["Layout.StudioBackdrop"])}
    return g,env
hg,env=static_geometry()
for r in roles:
    for a,b in itertools.combinations(hg[r],2):
        n,_=hits(hg[r][a],hg[r][b])
        if n:report["human_own_surface_overlap_counts"][" | ".join((a,b))]=n
# Human snapshot own intersections are reported, not accepted as anatomical safety.
static_world={o.name:hashlib.sha256(hg[r][o.name][0].tobytes()).hexdigest() for r in roles for o in humans[r]}
def cameras():
    return bpy.data.objects["Layout.TrioWide"],bpy.data.objects["Layout.PipSolo"]
wide,solo=cameras()
def project(p,cam):
    B=np.array([tuple(cam.matrix_world.to_3x3().col[i].normalized()) for i in range(3)])
    q=(p-np.array(cam.matrix_world.translation))@B.T
    w=cam.data.ortho_scale
    xy=np.column_stack((.5+q[:,0]/w,.5+q[:,1]/(w*9/16)))
    v=world_to_camera_view(s,cam,Vector(p[0]));assert abs(v.x-xy[0,0])<1e-5 and abs(v.y-xy[0,1])<1e-5
    assert (-q[:,2]>cam.data.clip_start).all() and (-q[:,2]<cam.data.clip_end).all()
    return xy
def margin(p):return float(min(p.min(),1-p.max()))
def check(tick,aggregate=False):
    at(tick);old=source["samples"][tick-2];f=tick//2
    assert old["frame"]==tick/2 and s.camera.name==old["camera"]
    vis=[o for o in robot if not o.hide_render]
    assert len(vis)==25 and [o.name for o in vis if o.name.startswith("Robot.Mouth.")]==[old["state"]]
    rg={o.name:geometry(o) for o in vis}
    assert {o.name for o in s.objects if o.type=="MESH" and not o.hide_render}==set(rg)|set(static_world)|set(env)
    for r in roles:
        for o in humans[r]:
            assert hashlib.sha256(geometry(o)[0].tobytes()).hexdigest()==static_world[o.name]
    groups={**hg,"Pip":rg}
    cross_tests=0;cross_hits=0;cross_aabb=0
    for a,b in itertools.combinations(groups,2):
        for x,y in itertools.product(groups[a],groups[b]):
            n,over=hits(groups[a][x],groups[b][y]);cross_tests+=1;cross_hits+=n;cross_aabb+=int(over)
            assert n==0,(tick,"cross actor surface",x,y,n)
    robot_tests=0;robot_aabb=0;attachment_tests=0;attachment_hits=0;unexpected=[]
    for a,b in itertools.combinations(sorted(rg),2):
        n,over=hits(rg[a],rg[b]);key=(a,b);label=" | ".join(key)
        if key in allow:
            attachment_tests+=1;attachment_hits+=n
            if aggregate:report["attachment_overlap_peaks"][label]=max(report["attachment_overlap_peaks"][label],n)
        else:
            robot_tests+=1;robot_aabb+=int(over)
            if n:
                unexpected.append({"pair":list(key),"overlaps":n})
                if aggregate:report["robot_nonattachment_overlap_peaks"][label]=max(report["robot_nonattachment_overlap_peaks"].get(label,0),n)
    env_tests=0;env_hits=0
    for g in groups.values():
        for a,b in itertools.product(g,env):
            n,_=hits(g[a],env[b]);env_tests+=1;env_hits+=n
            assert n==0,(tick,"environment surface",a,b,n)
    hp=np.concatenate([g[0] for x in hg.values() for g in x.values()])
    rp=np.concatenate([g[0] for g in rg.values()])
    wm=margin(project(np.concatenate([hp,rp]),wide));sm=margin(project(rp,solo))
    intrusion=float(project(hp,solo)[:,0].max())
    ground=min(float(g[1][2])-floor_top for x in groups.values() for g in x.values())
    assert wm>.035 and sm>.035 and intrusion<-.01 and ground>=-1e-6*H,(tick,wm,sm,intrusion,ground)
    dg=bpy.context.evaluated_depsgraph_get()
    matrices={o.name:np.array(o.evaluated_get(dg).matrix_world).tolist() for o in robot}
    assert all(np.array_equal(np.array(matrices[n]),before_matrices[tick][n]) for n in matrices if n not in affected)
    return {"frame":tick/2,"camera":old["camera"],"state":old["state"],"cross_tests":cross_tests,
            "cross_aabb_candidates":cross_aabb,"cross_hits":cross_hits,"robot_nonattachment_tests":robot_tests,
            "robot_nonattachment_aabb_candidates":robot_aabb,"unexpected":unexpected,
            "attachment_tests":attachment_tests,"attachment_hits":attachment_hits,
            "environment_tests":env_tests,"environment_hits":env_hits,
            "wide_margin":wm,"solo_margin":sm,"floor_gap":ground,"solo_human_max_x":intrusion,
            "robot_matrix_hash":hashlib.sha256(json.dumps(matrices,sort_keys=True).encode()).hexdigest()}
# Exhaust all integer/half-frame samples and retain detailed failures before refusing candidate.
for tick in range(2,289):
    report["samples"].append(check(tick,True))
    if tick%48==0:save();print("TRIO_COLLISION_PROGRESS",tick/2,flush=True)
report.update({"sample_count":len(report["samples"]),"cross_pair_checks":sum(x["cross_tests"] for x in report["samples"]),
               "robot_nonattachment_pair_checks":sum(x["robot_nonattachment_tests"] for x in report["samples"]),
               "attachment_pair_checks":sum(x["attachment_tests"] for x in report["samples"]),
               "environment_pair_checks":sum(x["environment_tests"] for x in report["samples"]),
               "nonattachment_failure_samples":sum(bool(x["unexpected"]) for x in report["samples"]),
               "min_floor_gap":min(x["floor_gap"] for x in report["samples"]),
               "min_wide_margin":min(x["wide_margin"] for x in report["samples"]),
               "min_solo_margin":min(x["solo_margin"] for x in report["samples"]),
               "sampled_cross_surface_gate_pass":True,
               "sampled_robot_nonattachment_gate_pass":not report["robot_nonattachment_overlap_peaks"]})
save()
assert len(report["samples"])==287 and report["cross_pair_checks"]==287*(8*8+16*25)
assert report["sampled_robot_nonattachment_gate_pass"],report["robot_nonattachment_overlap_peaks"]
assert all(hash_local(o)==local_hash[o.name] for o in robot+[o for v in humans.values() for o in v])
for f in (1,72,87,144):
    at(2*f);p=out/f"trio-collision-{f:03d}.png";s.render.filepath=str(p)
    bpy.ops.render.render(write_still=True);assert p.stat().st_size>0
    report["renders"].append({"frame":f,"file":p.name,"sha256":sha(p),"camera":s.camera.name})
at(2);bpy.ops.file.pack_all()
blend=out/"trio-collision-candidate.blend";bpy.ops.wm.save_as_mainfile(filepath=str(blend))
bpy.ops.wm.open_mainfile(filepath=str(blend));s=bpy.context.scene
humans,robot=get_objects();hg,env=static_geometry();wide,solo=cameras()
elbow=bpy.data.objects["Robot.Elbow.L"]
action=elbow.animation_data.action;slot=elbow.animation_data.action_slot
curves=[fc for layer in action.layers for strip in layer.strips
        if strip.type=="KEYFRAME" for bag in strip.channelbags if bag.slot_handle==slot.handle
        for fc in bag.fcurves]
assert curve_signature()==curve_hash
limit=elbow.constraints["Pip.LeftElbow.SampledClearanceLimit"]
assert limit.type=="LIMIT_ROTATION" and limit.owner_space=="LOCAL" and limit.use_limit_y
assert not limit.use_limit_x and not limit.use_limit_z and abs(limit.max_y-math.radians(selected))<1e-6
for tick in range(2,289):
    at(tick)
    assert float(elbow.rotation_euler.y)==before_angles[tick]
    assert abs(evaluated_elbow_angle()-min(before_angles[tick],math.radians(selected)))<1e-6
report["elbow_repair"]["reload_curve_checks"]=287
report["elbow_repair"]["reload_action_curve_unchanged"]=True
assert all(hash_local(o)==local_hash[o.name] for o in robot+[o for v in humans.values() for o in v])
reload=[]
for tick in (2,3,19,20,94,95,144,145,174,175,287,288):
    x=check(tick);assert x==report["samples"][tick-2],(tick,x)
    reload.append(tick/2)
assert sha(prior/"trio-layout-candidate.blend")==source["blend_sha256"]
report.update({"diagnostic_pass":True,"reload_checks":reload,"blend_sha256":sha(blend),
               "source_blend_sha256":source["blend_sha256"],
               "limitations":"Sampled BVH triangle-surface overlaps only, direct designed mechanical attachment pairs explicitly reported/exempted. No containment, penetration depth, continuous collision or human anatomical self-collision acceptance. Static human snapshots, only Pip speaks/moves; no full dialogue, listening or artistic acceptance."})
save()
print("TRIO_COLLISION_RESULT",json.dumps({k:v for k,v in report.items() if k!="samples"}),flush=True)
