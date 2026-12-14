"""Independent three-character layout prototype with frozen human pose snapshots.
Append the accepted Pip animation; preserve original inputs and mechanical motion.
This round tests framing and conservative horizontal separation, not full collision.
"""
import bpy,json,hashlib,math
import numpy as np
from pathlib import Path
from mathutils import Vector,Matrix
from bpy_extras.object_utils import world_to_camera_view
out=Path("output").resolve();out.mkdir(exist_ok=True)
human=Path("human/story30-gesture-candidate.blend").resolve()
robot=Path("robot/output/robot-voice-candidate.blend").resolve()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(Path(p).read_text())
assert sha(human)=="449eafa22aecac12378e6a006e413ff9e1f66e1a45fd51d93255a03c4aaaf333"
assert sha(robot)=="ecd0b6a8e6b71e8ab4689c46f6fba46907c71feb6e4e9ccd21425aeafa20d910"
assert Path(bpy.data.filepath).resolve()==human
voice=read("robot/output/report.json");timeline=read("robot/output/timeline.json")
mech=read("mechanical/report.json")
assert voice["diagnostic_pass"] and voice["max_mechanical_matrix_drift"]==0 and voice["sample_count"]==287
assert mech["diagnostic_pass"] and mech["blend_sha256"]==voice["source_blend_sha256"]
assert sha(Path("robot/output/timeline.json"))==voice["timeline_sha256"]
assert sha(Path("robot/output/dialogue.wav"))==voice["audio_sha256"]
s=bpy.context.scene;s.frame_set(1);bpy.context.view_layer.update()
roles=("Alex","Emma");oldcam=s.camera
assert oldcam.name=="Camera.001" and oldcam.data.type=="ORTHO"
right=oldcam.matrix_world.to_3x3().col[0];right.z=0;right.normalize()
up=Vector((0,0,1));toward=right.cross(up).normalized()
assert toward.dot(oldcam.matrix_world.to_3x3().col[2])>.9
basis=np.array([tuple(v) for v in (right,up,toward)])
def project(p):return p@basis.T
def world(q):return Vector(basis.T@np.asarray(q))
def points(o):
    ev=o.evaluated_get(bpy.context.evaluated_depsgraph_get());m=ev.to_mesh()
    try:
        p=np.array([tuple(ev.matrix_world@v.co) for v in m.vertices])
        assert len(p) and np.isfinite(p).all()
        return p
    finally:ev.to_mesh_clear()
def mesh_hash(o):
    return hashlib.sha256(repr(([tuple(v.co) for v in o.data.vertices],[tuple(p.vertices) for p in o.data.polygons])).encode()).hexdigest()
def geometry_hash(o):return hashlib.sha256(points(o).tobytes()).hexdigest()
report={"diagnostic_pass":False,"visual_acceptance":False,"human_integration_verified":False,
        "continuous_collision_verified":False,"full_collision_verified":False,
        "frames":144,"fps":24,"samples":[],"renders":[]}
def save():(out/"report.json").write_text(json.dumps(report,indent=2))
save()
# Bake frame-one evaluated visible meshes into a separate layout-only collection.
# Original rigs/actions remain in this copy but are excluded from rendering.
original=[o for o in s.objects if o.type=="MESH" and not o.hide_render and o.name.startswith(roles)]
assert len(original)==16
original=list(original);before={o.name:points(o) for o in original}
collection=bpy.data.collections.new("Layout.NeutralHumanSnapshots");s.collection.children.link(collection)
snapshots={r:[] for r in roles}
for ob in original:
    ev=ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    m=bpy.data.meshes.new_from_object(ev,preserve_all_data_layers=True,depsgraph=bpy.context.evaluated_depsgraph_get())
    copy=bpy.data.objects.new("Layout."+ob.name,m);collection.objects.link(copy);copy.matrix_world=ev.matrix_world.copy()
    # Preserve object-level material slots as well as mesh material slots.
    for i,slot in enumerate(ev.material_slots):
        if i<len(copy.material_slots) and slot.material:
            copy.material_slots[i].link="OBJECT";copy.material_slots[i].material=slot.material
    role=next(r for r in roles if ob.name.startswith(r));snapshots[role].append(copy)
bpy.context.view_layer.update()
for r,objects in snapshots.items():
    for o in objects:
        p=before[o.name.removeprefix("Layout.")]
        assert p.shape==points(o).shape and np.max(np.abs(points(o)-p))<1e-6,o.name
# A standalone studio avoids extending or mutating the original interior.
keep={o.name for objects in snapshots.values() for o in objects}
for o in list(s.objects):
    if o.type in ("MESH","LIGHT","CURVE","SURFACE","FONT","META","VOLUME") and o.name not in keep:o.hide_render=True
for ob in original:ob.hide_set(True)
s.timeline_markers.clear();s.frame_start=1;s.frame_end=144;s.render.fps=24;s.render.fps_base=1
s.render.resolution_x=960;s.render.resolution_y=540;s.render.resolution_percentage=100
s.render.engine="CYCLES";s.cycles.device="CPU";s.cycles.samples=16;s.cycles.use_denoising=True
s.render.image_settings.file_format="PNG";s.render.image_settings.color_mode="RGB"
# Append only the robot object hierarchy, not the robot studio or source camera.
with bpy.data.libraries.load(str(robot),link=False) as (src,dst):
    names=[n for n in src.objects if n.startswith("Robot.") and n!="Robot.StudioCamera"]
    assert "Robot.Root" in names
    assert not any(n in bpy.data.objects for n in names)
    dst.objects=names
robot_col=bpy.data.collections.new("Layout.Pip");s.collection.children.link(robot_col)
for o in dst.objects:
    assert o is not None;robot_col.objects.link(o)
parts=[o for o in dst.objects if o.type=="MESH"];assert len(parts)==27
assert {o.name for o in parts}==set(mech["mesh_hashes"])
assert all(mesh_hash(o)==mech["mesh_hashes"][o.name] for o in parts)
root=bpy.data.objects["Robot.Root"];assert root.parent is None
def at(tick):
    f,h=divmod(tick,2);s.frame_set(f,subframe=h*.5);bpy.context.view_layer.update()
def active():
    return [o.name for o in parts if o.name.startswith("Robot.Mouth.") and not o.hide_render]
def visible_points():return np.concatenate([points(o) for o in parts if not o.hide_render])
baseline={};lo=np.full(3,np.inf);hi=-lo
# Before placement, verify imported animation against the first two passed reports.
for tick in range(2,289):
    at(tick);dg=bpy.context.evaluated_depsgraph_get()
    mats={o.name:np.array(o.evaluated_get(dg).matrix_world) for o in parts}
    expected=mech["samples"][tick-2]
    assert max(math.dist(mats[n][:3,3],p) for n,p in expected["positions"].items())<1e-6
    assert active()==["Robot.Mouth."+timeline["cues"][tick//2-1]["state"]]
    baseline[tick]=mats;p=visible_points();lo=np.minimum(lo,p.min(0));hi=np.maximum(hi,p.max(0))
hp=np.concatenate([project(points(o)) for objects in snapshots.values() for o in objects])
hlo,hhi=hp.min(0),hp.max(0);H=float(hhi[1]-hlo[1]);assert H>0
scale=.70*H/(hi[2]-lo[2])
# Local robot -Y faces the audience; local X follows screen-right, local Z vertical.
rotation=Matrix((tuple(right),tuple(-toward),tuple(up))).transposed().to_4x4()
assert abs(rotation.to_3x3().determinant()-1)<1e-6
# Use full sampled motion bounds for placement and both cameras.
unplaced=np.array([project(np.array([tuple(rotation.to_3x3()@Vector((x,y,z))*scale)]))[0]
                   for x in (lo[0],hi[0]) for y in (lo[1],hi[1]) for z in (lo[2],hi[2])])
rlo,rhi=unplaced.min(0),unplaced.max(0)
solo_width=max((rhi[0]-rlo[0])/.82,(rhi[1]-rlo[1])*16/9/.82)
# Guarantee that the solo frame's left edge is separated from both humans.
cx=max(hhi[0]+.12*H+solo_width/2,hhi[0]+.15*H+(rhi[0]-rlo[0])/2)
shift=np.array([cx-(rlo[0]+rhi[0])/2,hlo[1]-rlo[1]+.002*H,(hlo[2]+hhi[2]-rlo[2]-rhi[2])/2])
carrier=bpy.data.objects.new("Layout.PipPlacement",None);robot_col.objects.link(carrier)
carrier.matrix_world=Matrix.Translation(world(shift))@rotation@Matrix.Scale(float(scale),4)
root.parent=carrier;root.matrix_parent_inverse=Matrix.Identity(4)
bpy.context.view_layer.update();placement=np.array(carrier.matrix_world)
rlo+=shift;rhi+=shift
all_lo=np.minimum(hlo,rlo);all_hi=np.maximum(hhi,rhi)
def camera(name,low,high):
    center=(low+high)/2
    width=max((high[0]-low[0])/.82,(high[1]-low[1])*16/9/.82)
    data=bpy.data.cameras.new(name);data.type="ORTHO";data.ortho_scale=float(width)
    data.clip_start=float(.001*H);data.clip_end=float(50*H)
    o=bpy.data.objects.new(name,data);s.collection.objects.link(o)
    o.location=world((center[0],center[1],all_hi[2]+5*H))
    o.rotation_euler=Matrix((tuple(right),tuple(up),tuple(toward))).transposed().to_euler()
    return o
wide=camera("Layout.TrioWide",all_lo,all_hi);solo=camera("Layout.PipSolo",rlo,rhi)
shots=[];last=None
for f in range(1,145):
    line=next((x for x in timeline["lines"] if x["start"]+3<=f<=x["end"]),None)
    cam=solo if line else wide
    if cam!=last:
        m=s.timeline_markers.new("LayoutShot_"+str(f),frame=f);m.camera=cam
        shots.append({"start":f,"end":f,"camera":cam.name});last=cam
    else:shots[-1]["end"]=f
s.camera=wide
# Independent simple studio sized from actual human height.
def material(name,color):
    m=bpy.data.materials.new(name);m.diffuse_color=(*color,1);m.use_nodes=True
    bs=m.node_tree.nodes.get("Principled BSDF");bs.inputs["Base Color"].default_value=(*color,1);bs.inputs["Roughness"].default_value=.8
    return m
center=(all_lo+all_hi)/2
bpy.ops.mesh.primitive_cube_add(size=1)
floor=bpy.context.object;floor.name="Layout.StudioFloor";floor.dimensions=(40*H,40*H,.04*H)
floor.location=world((center[0],hlo[1]-.02*H,center[2]));floor.data.materials.append(material("Layout.Floor",(.16,.21,.27)))
bpy.ops.mesh.primitive_cube_add(size=1)
wall=bpy.context.object;wall.name="Layout.StudioBackdrop";wall.rotation_euler=wide.rotation_euler
wall.dimensions=(40*H,40*H,.04*H);wall.location=world((center[0],center[1],all_lo[2]-2*H))
wall.data.materials.append(material("Layout.Wall",(.23,.31,.39)))
s.world=bpy.data.worlds.new("Layout.StudioWorld");s.world.use_nodes=True
s.world.node_tree.nodes["Background"].inputs[0].default_value=(.3,.35,.45,1)
s.world.node_tree.nodes["Background"].inputs[1].default_value=.35
for name,q,power in (("Key",(-2,2,3),250),("Fill",(2,1,2),150),("Rim",(0,2,-1),200)):
    data=bpy.data.lights.new("Layout."+name,"AREA");data.energy=power*H**2;data.shape="DISK";data.size=2*H
    ob=bpy.data.objects.new(data.name,data);s.collection.objects.link(ob)
    ob.location=world(center+np.array(q)*H);ob.rotation_euler=(world(center)-ob.location).to_track_quat("-Z","Y").to_euler()
bpy.context.view_layer.update()
snapshot_hashes={o.name:geometry_hash(o) for objects in snapshots.values() for o in objects}
def ndc(p,cam):
    # Independent explicit orthographic projection, checked against Blender on first vertex.
    q=project(p);c=project(np.array([tuple(cam.matrix_world.translation)]))[0]
    w=float(cam.data.ortho_scale)
    x=.5+(q[:,0]-c[0])/w;y=.5+(q[:,1]-c[1])/(w*9/16)
    z=c[2]-q[:,2]
    ref=world_to_camera_view(s,cam,Vector(p[0]))
    assert abs(ref.x-x[0])<1e-5 and abs(ref.y-y[0])<1e-5
    assert (z>cam.data.clip_start).all() and (z<cam.data.clip_end).all()
    return np.stack([x,y],axis=1)
def test(tick,parts,snapshots):
    at(tick);dg=bpy.context.evaluated_depsgraph_get();f=tick//2
    expected=next(x["camera"] for x in shots if x["start"]<=f<=x["end"])
    assert s.camera.name==expected,(tick,s.camera.name,expected)
    drift=max(float(np.abs(np.array(o.evaluated_get(dg).matrix_world)-placement@baseline[tick][o.name]).max()) for o in parts)
    assert drift<max(1e-6,1e-5*H),(tick,drift)
    visible=[o for o in parts if not o.hide_render]
    expected_visible={o.name for o in visible}|set(snapshot_hashes)|{"Layout.StudioFloor","Layout.StudioBackdrop"}
    actual_visible={o.name for o in s.objects if o.type=="MESH" and not o.hide_render}
    assert actual_visible==expected_visible,(tick,"unexpected visible mesh",actual_visible-expected_visible,expected_visible-actual_visible)
    assert all(o.hide_render for o in s.objects if o.type=="LIGHT" and not o.name.startswith("Layout."))
    rp=np.concatenate([points(o) for o in visible]);rproj=project(rp)
    gap=float(rproj[:,0].min()-hhi[0]);floor_gap=float(rproj[:,1].min()-hlo[1])
    assert gap>.1*H and floor_gap>=-1e-6*H
    humans=np.concatenate([points(o) for objects in snapshots.values() for o in objects])
    assert all(geometry_hash(o)==snapshot_hashes[o.name] for objects in snapshots.values() for o in objects)
    wide_ndc=ndc(np.concatenate([humans,rp]),wide);solo_ndc=ndc(rp,solo)
    margin=lambda p:float(min(p.min(),1-p.max()))
    wm,sm=margin(wide_ndc),margin(solo_ndc)
    intrusion=float(ndc(humans,solo)[:,0].max())
    assert wm>.035 and sm>.035 and intrusion<-.01,(tick,wm,sm,intrusion)
    state=[o.name for o in visible if o.name.startswith("Robot.Mouth.")]
    assert state==["Robot.Mouth."+timeline["cues"][f-1]["state"]]
    return {"frame":tick/2,"camera":expected,"state":state[0],"matrix_error":drift,
            "horizontal_gap":gap,"floor_gap":floor_gap,"wide_margin":wm,"solo_margin":sm,
            "solo_human_max_x":intrusion}
for tick in range(2,289):
    report["samples"].append(test(tick,parts,snapshots))
    if tick%48==0:print("TRIO_LAYOUT_PROGRESS",tick/2,flush=True)
report.update({"sample_count":287,"human_snapshot_count":16,"robot_mesh_count":27,
               "human_height":H,"robot_scale":scale,"shots":shots,
               "min_horizontal_gap":min(x["horizontal_gap"] for x in report["samples"]),
               "min_wide_margin":min(x["wide_margin"] for x in report["samples"]),
               "min_solo_margin":min(x["solo_margin"] for x in report["samples"]),
               "max_robot_matrix_error":max(x["matrix_error"] for x in report["samples"]),
               "min_floor_gap":min(x["floor_gap"] for x in report["samples"]),
               "source_human_sha256":sha(human),"source_robot_sha256":sha(robot),
               "static_human_geometry_verified":True,"layout_gate_pass":True})
save()
chosen=[1,17,72,87,130,144]
for f in chosen:
    at(2*f);p=out/f"trio-{f:03d}.png";s.render.filepath=str(p)
    bpy.ops.render.render(write_still=True);assert p.stat().st_size>0
    report["renders"].append({"frame":f,"camera":s.camera.name,"file":p.name,"sha256":sha(p)})
at(2);bpy.ops.file.pack_all()
blend=out/"trio-layout-candidate.blend";bpy.ops.wm.save_as_mainfile(filepath=str(blend))
bpy.ops.wm.open_mainfile(filepath=str(blend));s=bpy.context.scene
wide=bpy.data.objects["Layout.TrioWide"];solo=bpy.data.objects["Layout.PipSolo"]
parts=[bpy.data.objects[n] for n in mech["mesh_hashes"]]
snapshots={r:[bpy.data.objects[n] for n in snapshot_hashes if n.startswith("Layout."+r)] for r in roles}
assert all(mesh_hash(o)==mech["mesh_hashes"][o.name] for o in parts)
reload=[]
for tick in sorted({2,3,287,288}|{2*f for f in chosen}|{2*f+1 for f in chosen if f<144}):
    x=test(tick,parts,snapshots);old=report["samples"][tick-2]
    assert x==old,(tick,x,old)
    reload.append(tick/2)
assert sha(human)==report["source_human_sha256"] and sha(robot)==report["source_robot_sha256"]
report.update({"diagnostic_pass":True,"reload_checks":reload,"blend_sha256":sha(blend),
               "limitations":"Independent studio, static neutral human mesh snapshots; moving Pip only. Conservative projected horizontal separation, no full BVH/self-collision, no three-role dialogue, no audio/video render or artistic acceptance. Original human rigs and source files preserved."})
save()
print("TRIO_LAYOUT_RESULT",json.dumps({k:v for k,v in report.items() if k!="samples"}),flush=True)
