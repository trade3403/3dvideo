"""Controlled studio lighting and background comparison on the repaired dialogue.
Do not edit character meshes, materials, rig actions, camera or expression data.
"""
import bpy, json, math, time
import numpy as np
from pathlib import Path
from mathutils import Vector
s=bpy.context.scene
out=Path("output").resolve();out.mkdir(exist_ok=True)
source=json.loads(Path("previous/report.json").read_text())
preflight=json.loads(Path("preview/preflight/report.json").read_text())
assert source["diagnostic_pass"] and preflight["diagnostic_pass"]
assert len(preflight["samples"])==369 and not any(preflight["cross_totals"].values())
assert s.camera and s.camera.type=="CAMERA"
roles=("Alex","Emma")
frames=(13,60,140)
report={"diagnostic_pass":False,"visual_acceptance":False,"collision_acceptance":False,
        "frames":list(frames),"renders":[],"geometry_checks":[]}
def save():
    (out/"report.json").write_text(json.dumps(report,indent=2))
save()
def update(f):
    s.frame_set(f);bpy.context.view_layer.update()
def points(o):
    ev=o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    m=ev.to_mesh()
    try:
        p=np.array([tuple(ev.matrix_world@v.co) for v in m.vertices],dtype=np.float64)
        assert len(p) and np.isfinite(p).all(),o.name
        return p
    finally:
        ev.to_mesh_clear()
def expressions(role):
    ob=bpy.data.objects[role]
    keys=ob.data.shape_keys.evaluated_get(bpy.context.evaluated_depsgraph_get()).key_blocks
    return {k.name:float(k.value) for k in keys if k.name.startswith("!ex-")}
visible=[o for o in s.objects if o.type=="MESH" and not o.hide_render and o.name.startswith(roles)]
assert all(bpy.data.objects[r] in visible for r in roles)
report["visible_meshes"]=[o.name for o in visible]
def snapshot():
    return {o.name:points(o) for o in visible},{r:expressions(r) for r in roles},s.camera.matrix_world.copy()
baseline={}
for f in frames:
    update(f);baseline[f]=snapshot()
update(frames[0])
# Use measured head/upper torso dimensions and camera basis, not a fixed world-facing assumption.
heads=[];heights=[]
for role in roles:
    p=baseline[frames[0]][0][role]
    low,high=p.min(0),p.max(0)
    h=float(high[2]-low[2]);assert h>0
    heights.append(h)
    head=p[p[:,2]>high[2]-.16*h];assert len(head)>100
    heads.append(Vector(tuple((head.min(0)+head.max(0))/2)))
h=sum(heights)/2
right=s.camera.matrix_world.to_3x3().col[0].normalized()
up=s.camera.matrix_world.to_3x3().col[1].normalized()
toward=s.camera.matrix_world.to_3x3().col[2].normalized()
target=(heads[0]+heads[1])/2-up*(.10*h)
report["target"]=list(target);report["mean_body_height"]=h
report["original_lights"]=[{"name":o.name,"type":o.data.type,"energy":o.data.energy,
    "hide_render":o.hide_render} for o in s.objects if o.type=="LIGHT"]
report["view"]={"transform":s.view_settings.view_transform,"look":s.view_settings.look,
                "exposure":s.view_settings.exposure,"gamma":s.view_settings.gamma}
s.render.engine="CYCLES";s.cycles.device="CPU";s.cycles.samples=24;s.cycles.use_denoising=True
s.render.resolution_x=1280;s.render.resolution_y=720;s.render.resolution_percentage=100
s.render.image_settings.file_format="PNG";s.render.image_settings.color_mode="RGB"
s.render.use_file_extension=True
s.cycles.seed=19
def render(label,f):
    update(f)
    path=out/f"{label}-{f:03d}.png"
    s.render.filepath=str(path)
    t=time.monotonic();bpy.ops.render.render(write_still=True)
    assert path.stat().st_size>0
    im=bpy.data.images.load(str(path),check_existing=False)
    try:
        assert tuple(im.size)==(1280,720)
        data=np.empty(len(im.pixels),dtype=np.float32);im.pixels.foreach_get(data)
        rgb=data.reshape(-1,4)[:,:3]
        assert np.isfinite(rgb).all()
        lum=rgb@np.array([.2126,.7152,.0722],dtype=np.float32)
        stats={"mean_luminance":float(lum.mean()),"p05":float(np.percentile(lum,5)),
               "p95":float(np.percentile(lum,95))}
    finally:
        bpy.data.images.remove(im)
    row={"variant":label,"frame":f,"seconds":time.monotonic()-t,**stats}
    report["renders"].append(row);save()
    print("STUDIO_RENDER",json.dumps(row),flush=True)
for f in frames:render("baseline",f)
# Hide existing lamps only in this candidate; preserve their data.
for o in list(s.objects):
    if o.type=="LIGHT":o.hide_render=True
studio=bpy.data.collections.new("Dialogue Studio Lookdev")
s.collection.children.link(studio)
def area(name,offset,watts,size,color):
    data=bpy.data.lights.new(name,"AREA")
    data.energy=watts*(h/1.7)**2;data.shape="DISK";data.size=size*h;data.color=color
    ob=bpy.data.objects.new(name,data);studio.objects.link(ob)
    ob.location=target+right*(offset[0]*h)+up*(offset[1]*h)+toward*(offset[2]*h)
    ob.rotation_euler=(target-ob.location).to_track_quat("-Z","Y").to_euler()
    return {"name":name,"energy":data.energy,"size":data.size,"position":list(ob.location),"color":list(data.color)}
report["candidate_lights"]=[
    area("Studio Key",(-.85,.75,1.25),420,1.0,(1.0,.91,.82)),
    area("Studio Fill",(.95,.28,1.05),130,1.2,(.84,.91,1.0)),
    area("Studio Rim",(.30,.65,-.90),260,.65,(.91,.95,1.0))]
# A camera-only background separates framing from neutral indirect illumination.
world=bpy.data.worlds.new("Dialogue Studio World")
world.use_nodes=True
nt=world.node_tree;nt.nodes.clear()
output=nt.nodes.new("ShaderNodeOutputWorld")
mix=nt.nodes.new("ShaderNodeMixShader")
ray=nt.nodes.new("ShaderNodeLightPath")
env=nt.nodes.new("ShaderNodeBackground")
env.inputs["Color"].default_value=(.35,.35,.35,1)
env.inputs["Strength"].default_value=.25
bg=nt.nodes.new("ShaderNodeBackground")
bg.inputs["Color"].default_value=(.055,.075,.105,1)
bg.inputs["Strength"].default_value=1.0
nt.links.new(ray.outputs["Is Camera Ray"],mix.inputs[0])
nt.links.new(env.outputs[0],mix.inputs[1]);nt.links.new(bg.outputs[0],mix.inputs[2])
nt.links.new(mix.outputs[0],output.inputs["Surface"])
s.world=world;s.render.film_transparent=False
for f in frames:
    update(f)
    now,expr,cam=snapshot();old,oldexpr,oldcam=baseline[f]
    assert now.keys()==old.keys()
    delta=max(float(np.linalg.norm(now[k]-old[k],axis=1).max()) for k in now)
    drift=max(abs(expr[r][k]-v) for r in roles for k,v in oldexpr[r].items())
    camera_error=max(abs(cam[i][j]-oldcam[i][j]) for i in range(4) for j in range(4))
    row={"frame":f,"mesh_drift":delta,"expression_drift":drift,"camera_drift":camera_error}
    report["geometry_checks"].append(row);save()
    assert max(delta,drift,camera_error)<1e-5,row
    render("studio",f)
update(13);bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(out/"studio-candidate.blend"))
report["limitations"]="Controlled three-frame still comparison, lighting/background only. Full-image luminance is descriptive, not a realism score. No skin or hair material edits, no new motion, no continuous collision or visual acceptance. Candidate not selected until reviewed."
report["diagnostic_pass"]=True
save()
print("STUDIO_SUMMARY",json.dumps(report),flush=True)
