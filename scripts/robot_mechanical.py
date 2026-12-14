"""Original procedural robot rig, independent of the frozen human previews.
First bounded mechanical motion test: 144 frames, four stills, no dialogue.
"""
import bpy,math,json,hashlib
import numpy as np
from pathlib import Path
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
out=Path("output").resolve();out.mkdir(exist_ok=True)
report={"diagnostic_pass":False,"visual_acceptance":False,"voice_verified":False,
        "human_integration_verified":False,"continuous_collision_verified":False,
        "frames":144,"fps":24,"samples":[],"renders":[]}
def save():
    (out/"report.json").write_text(json.dumps(report,indent=2))
save()
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
s.frame_start=1;s.frame_end=144;s.render.fps=24;s.render.fps_base=1
s.render.engine="CYCLES";s.cycles.device="CPU";s.cycles.samples=16;s.cycles.use_denoising=True
s.render.resolution_x=960;s.render.resolution_y=540;s.render.resolution_percentage=100
s.render.image_settings.file_format="PNG";s.render.image_settings.color_mode="RGB"
s.world=bpy.data.worlds.new("Robot studio world");s.world.use_nodes=True
s.world.node_tree.nodes["Background"].inputs[0].default_value=(.18,.21,.28,1)
s.world.node_tree.nodes["Background"].inputs[1].default_value=.35
def material(name,color,metal=0,emission=0):
    m=bpy.data.materials.new(name);m.use_nodes=True
    p=m.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value=(*color,1)
    p.inputs["Metallic"].default_value=metal;p.inputs["Roughness"].default_value=.32
    p.inputs["Emission Color"].default_value=(*color,1);p.inputs["Emission Strength"].default_value=emission
    return m
white=material("Porcelain shell",(.78,.83,.88),.12)
navy=material("Midnight screen",(.014,.026,.055),.24)
blue=material("Cyan display",(.018,.55,.88),0,2.5)
jointmat=material("Graphite joints",(.11,.16,.22),.5)
accent=material("Apricot accent",(.9,.36,.12),.18)
floor=material("Studio floor",(.17,.22,.29))
parts=[]
def pivot(name,location,parent=None):
    ob=bpy.data.objects.new(name,None);s.collection.objects.link(ob);ob.parent=parent;ob.location=location
    ob.rotation_mode="XYZ";return ob
def mesh(name,location,dimensions,mat,parent=None,rounding=.05,sphere=False,track=True):
    if sphere:bpy.ops.mesh.primitive_uv_sphere_add(segments=32,ring_count=16)
    else:bpy.ops.mesh.primitive_cube_add(size=1)
    o=bpy.context.object;o.name=name;o.dimensions=dimensions
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    if not sphere and rounding:
        mod=o.modifiers.new("Rounded mechanical shell","BEVEL");mod.width=rounding;mod.segments=4
        bpy.ops.object.modifier_apply(modifier=mod.name)
        mod=o.modifiers.new("Weighted normals","WEIGHTED_NORMAL")
        bpy.ops.object.modifier_apply(modifier=mod.name)
    if sphere:
        for p in o.data.polygons:p.use_smooth=True
    o.parent=parent;o.location=location;o.data.materials.append(mat)
    if track:parts.append(o)
    return o
root=pivot("Robot.Root",(0,0,0))
mesh("Robot.Torso",(0,0,1.12),(.72,.48,.76),white,root,.14)
mesh("Robot.ChestPanel",(0,-.25,1.15),(.31,.045,.26),navy,root,.055)
mesh("Robot.ChestLight",(0,-.278,1.15),(.16,.018,.06),accent,root,.014)
mesh("Robot.Neck",(0,0,1.55),(.24,.24,.22),jointmat,root,.05)
head=pivot("Robot.HeadPivot",(0,0,1.66),root)
mesh("Robot.HeadShell",(0,0,.30),(.88,.57,.61),white,head,.16)
mesh("Robot.FaceScreen",(0,-.292,.30),(.71,.065,.43),navy,head,.105)
for side in (-1,1):
    label="L" if side<0 else "R"
    mesh("Robot.Ear."+label,(side*.45,0,.30),(.12,.21,.23),accent,head,.05)
    mesh("Robot.Eye."+label,(side*.16,-.337,.37),(.118,.025,.125),blue,head,sphere=True)
mouths=[]
for name,dim in (("neutral",(.19,.023,.039)),("open",(.15,.023,.10)),("smile",(.24,.023,.055))):
    mouths.append(mesh("Robot.Mouth."+name,(0,-.338,.21),dim,blue,head,.012))
# All expression elements remain rigid. Only display visibility changes.
arms={};elbows={}
for side in (-1,1):
    label="L" if side<0 else "R"
    mesh("Robot.Leg."+label,(side*.20,0,.44),(.20,.23,.55),jointmat,root,.06)
    mesh("Robot.Foot."+label,(side*.20,-.075,.13),(.30,.40,.25),white,root,.08)
    shoulder=pivot("Robot.Shoulder."+label,(side*.47,0,1.40),root)
    arms[label]=shoulder
    mesh("Robot.ShoulderJoint."+label,(0,0,0),(.20,.20,.20),jointmat,shoulder,sphere=True)
    mesh("Robot.UpperArm."+label,(0,0,-.17),(.18,.21,.30),white,shoulder,.06)
    elbow=pivot("Robot.Elbow."+label,(0,0,-.35),shoulder);elbows[label]=elbow
    mesh("Robot.ElbowJoint."+label,(0,0,0),(.16,.16,.16),accent,elbow,sphere=True)
    mesh("Robot.Forearm."+label,(0,0,-.15),(.17,.19,.27),white,elbow,.055)
    mesh("Robot.Hand."+label,(0,0,-.33),(.20,.20,.15),jointmat,elbow,.06)
mesh("Studio.Floor",(0,0,-.075),(200,200,.15),floor,rounding=0,track=False)
def aim(ob,target):
    ob.rotation_euler=(Vector(target)-ob.location).to_track_quat("-Z","Y").to_euler()
bpy.ops.object.camera_add(location=(3.4,-7.5,3.15))
cam=bpy.context.object;cam.name="Robot.StudioCamera";cam.data.type="ORTHO";cam.data.ortho_scale=4.2
aim(cam,(0,0,1.14));s.camera=cam
for name,loc,power,size in (("Key",(3,-4,6),650,4),("Fill",(-4,-3,3),350,4),("Rim",(1,3,5),750,3)):
    bpy.ops.object.light_add(type="AREA",location=loc);o=bpy.context.object;o.name="Studio."+name
    o.data.energy=power;o.data.shape="DISK";o.data.size=size;aim(o,(0,0,1.2))
def plan(f):
    # Arms stay outside the torso; positive Y rotation on left, negative on right.
    phase=(f-1)/143
    lift=math.sin(math.pi*phase)**2
    wave=math.sin(6*math.pi*phase)*lift
    return (math.radians(12)*math.sin(2*math.pi*phase),
            math.radians(12+55*lift),math.radians(18+24*wave+24*lift))
def face(f):
    return 0 if f<37 or f>=121 else 1 if f<73 else 2
prefs=bpy.context.preferences.edit;old=prefs.keyframe_new_interpolation_type
try:
    prefs.keyframe_new_interpolation_type="LINEAR"
    for f in range(1,145):
        yaw,raise_angle,bend=plan(f)
        head.rotation_euler.z=yaw
        arms["L"].rotation_euler.y=raise_angle;arms["R"].rotation_euler.y=math.radians(-12)
        elbows["L"].rotation_euler.y=bend;elbows["R"].rotation_euler.y=math.radians(-18)
        for ob in (head,*arms.values(),*elbows.values()):ob.keyframe_insert("rotation_euler",frame=f)
    prefs.keyframe_new_interpolation_type="CONSTANT"
    for f in (1,37,73,121,144):
        for i,ob in enumerate(mouths):
            ob.hide_render=i!=face(f);ob.hide_viewport=i!=face(f)
            ob.keyframe_insert("hide_render",frame=f);ob.keyframe_insert("hide_viewport",frame=f)
finally:prefs.keyframe_new_interpolation_type=old
def mesh_hash(ob):
    # Local vertices and topology must never change across motion/reload.
    data=[tuple(v.co) for v in ob.data.vertices]
    poly=[tuple(p.vertices) for p in ob.data.polygons]
    return hashlib.sha256(repr((data,poly)).encode()).hexdigest()
def at(tick):
    f,h=divmod(tick,2);s.frame_set(f,subframe=h*.5);bpy.context.view_layer.update()
def sample(tick,objects):
    at(tick);dg=bpy.context.evaluated_depsgraph_get()
    positions={};min_z=1e9;min_margin=1;err=0.;edge=0.
    for ob in objects:
        ev=ob.evaluated_get(dg);m=np.array(ev.matrix_world.to_3x3())
        err=max(err,float(np.abs(m.T@m-np.eye(3)).max()),abs(float(np.linalg.det(m))-1))
        assert not ob.modifiers and ob.data.shape_keys is None
        p=np.array([tuple(ev.matrix_world@v.co) for v in ob.data.vertices])
        local=np.array([tuple(v.co) for v in ob.data.vertices])
        e=np.array([tuple(v.vertices) for v in ob.data.edges])
        ref=np.linalg.norm(local[e[:,0]]-local[e[:,1]],axis=1);ok=ref>1e-5
        assert ok.any()
        dist=np.linalg.norm(p[e[:,0]]-p[e[:,1]],axis=1)
        edge=max(edge,float(np.abs(dist[ok]/ref[ok]-1).max()))
        assert np.isfinite(p).all()
        positions[ob.name]=tuple(ev.matrix_world.translation)
        if not ob.hide_render:
            min_z=min(min_z,float(p[:,2].min()))
            for v in ob.bound_box:
                q=world_to_camera_view(s,s.camera,ev.matrix_world@Vector(v))
                assert q.z>0
                min_margin=min(min_margin,q.x,q.y,1-q.x,1-q.y)
    active=[ob.name for ob in objects if ob.name.startswith("Robot.Mouth.") and not ob.hide_render]
    assert active==["Robot.Mouth."+("neutral","open","smile")[face(tick//2)]],(tick,active)
    assert err<1e-5 and edge<.001 and min_z>=-.0001 and min_margin>.035,(tick,err,edge,min_z,min_margin)
    return {"frame":tick/2,"rigidity_error":err,"edge_relative_error":edge,"min_z":min_z,
            "camera_margin":min_margin,"expression":active[0],"positions":positions}
at(2)
names=[o.name for o in parts];baseline={o.name:mesh_hash(o) for o in parts}
for tick in range(2,289):
    report["samples"].append(sample(tick,parts))
    if tick%48==0:print("ROBOT_PROGRESS",tick/2,flush=True)
assert len(report["samples"])==287
assert all(mesh_hash(o)==baseline[o.name] for o in parts)
start=report["samples"][0]["positions"];end=report["samples"][-1]["positions"]
assert max(math.dist(start[n],end[n]) for n in names)<1e-5
travel=max(math.dist(x["positions"]["Robot.Hand.L"],start["Robot.Hand.L"]) for x in report["samples"])
assert .15<travel<1.3,travel
report.update({"mesh_count":len(parts),"mesh_hashes":baseline,"sample_count":287,
               "max_rigidity_error":max(x["rigidity_error"] for x in report["samples"]),
               "max_edge_relative_error":max(x["edge_relative_error"] for x in report["samples"]),
               "min_floor_z":min(x["min_z"] for x in report["samples"]),
               "min_camera_margin":min(x["camera_margin"] for x in report["samples"]),
               "left_hand_travel":travel,"expressions":sorted(set(x["expression"] for x in report["samples"]))})
save()
for f in (1,48,84,132):
    at(f*2);p=out/f"robot-{f:03d}.png";s.render.filepath=str(p)
    bpy.ops.render.render(write_still=True);assert p.stat().st_size>0
    report["renders"].append({"frame":f,"file":p.name,"sha256":hashlib.sha256(p.read_bytes()).hexdigest()})
at(2);blend=out/"robot-mechanical-candidate.blend";bpy.ops.wm.save_as_mainfile(filepath=str(blend))
bpy.ops.wm.open_mainfile(filepath=str(blend));s=bpy.context.scene
parts=[bpy.data.objects[n] for n in names];assert all(mesh_hash(o)==baseline[o.name] for o in parts)
reload=[]
for tick in (2,3,73,74,96,145,146,168,241,242,264,288):
    x=sample(tick,parts);old=report["samples"][tick-2]
    assert x["expression"]==old["expression"]
    assert max(math.dist(x["positions"][n],old["positions"][n]) for n in names)<1e-6
    reload.append(tick/2)
report.update({"reload_checks":reload,"blend_sha256":hashlib.sha256(blend.read_bytes()).hexdigest(),
               "diagnostic_pass":True,"limitations":"Original procedural robot only: rigid part transforms, sampled floor and camera bounds, three display states, one arm gesture and head yaw. No self-collision gate, no locomotion, no voice or lip sync, no human integration, no full video or artistic acceptance."})
save()
print("ROBOT_MECHANICAL_RESULT",json.dumps({k:v for k,v in report.items() if k not in ("samples","mesh_hashes")}),flush=True)
