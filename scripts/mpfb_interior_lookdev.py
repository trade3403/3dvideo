"""Original procedural interior backdrop, controlled camera-only comparison."""
import bpy,json,hashlib,math,time
import numpy as np
from pathlib import Path
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
s=bpy.context.scene
out=Path("output").resolve();out.mkdir(exist_ok=True)
prior=json.loads(Path("previous/report.json").read_text())
coverage=json.loads(Path("coverage/report.json").read_text())
review=json.loads(Path("review/report.json").read_text())
assert prior["diagnostic_pass"] and len(prior["samples"])==369 and prior["closeup_checks"]==113
assert coverage["diagnostic_pass"] and coverage["reload_camera_checks"]==185
assert review["diagnostic_pass"] and len(review["renders"])==8 and review["reload_camera_checks"]==185
roles=("Alex","Emma")
visible=[o for o in s.objects if o.type=="MESH" and not o.hide_render and o.name.startswith(roles)]
assert len(visible)==16
report={"diagnostic_pass":False,"visual_acceptance":False,"geometry_checks":[],"renders":[],"depth_checks":[],"camera_checks":[],"set_objects":[]}
def save():
    (out/"report.json").write_text(json.dumps(report,indent=2))
save()
def update(f,half=0.):
    s.frame_set(f,subframe=half);bpy.context.view_layer.update()
def points(o):
    e=o.evaluated_get(bpy.context.evaluated_depsgraph_get());m=e.to_mesh()
    try:
        p=np.array([tuple(e.matrix_world@v.co) for v in m.vertices],dtype=np.float64)
        assert len(p) and np.isfinite(p).all()
        return p
    finally:e.to_mesh_clear()
def expr():
    dg=bpy.context.evaluated_depsgraph_get()
    return {r:{k.name:float(k.value) for k in bpy.data.objects[r].data.shape_keys.evaluated_get(dg).key_blocks if k.name.startswith("!ex-")} for r in roles}
def camera_state():
    c=s.camera
    return {"name":c.name,"matrix":[list(row) for row in c.matrix_world],"scale":float(c.data.ortho_scale),"shift":[c.data.shift_x,c.data.shift_y]}
def lights_state():
    return {o.name:{"matrix":[list(row) for row in o.matrix_world],"energy":float(o.data.energy),"color":list(o.data.color),"hidden":o.hide_render} for o in s.objects if o.type=="LIGHT"}
def snapshot():
    return {"mesh":{o.name:hashlib.sha256(points(o).tobytes()).hexdigest() for o in visible},"expressions":expr(),"camera":camera_state(),"lights":lights_state()}
update(1)
assert s.camera and s.camera.data.type=="ORTHO"
B=np.array([tuple(s.camera.matrix_world.to_3x3().col[i].normalized()) for i in range(3)])
assert np.max(np.abs(B@B.T-np.eye(3)))<1e-5
body=[points(bpy.data.objects[r]) for r in roles]
h=float(np.mean([p[:,2].max()-p[:,2].min() for p in body]))
assert .8<h<2.5
bounds=np.concatenate(body)@B.T
center=(bounds.min(0)+bounds.max(0))/2
# Measure the entire protected cast, including hair, clothes and oral attachments,
# at every integer/half-frame before placing any new object.
protected_min=float("inf")
for tick in range(2,371):
    update(tick//2,.5*(tick%2))
    minimum=min(float((points(o)@B[2]).min()) for o in visible)
    protected_min=min(protected_min,minimum)
    report["depth_checks"].append({"frame":tick/2,"actor_min":minimum})
    if tick%120==0:print("INTERIOR_DEPTH",tick/2,minimum,flush=True)
assert math.isfinite(protected_min)
frames=(1,35,93,130,185)
baseline={}
for f in frames:
    update(f);assert s.camera.name==coverage["frames"][f-1]["camera"]
    baseline[f]=snapshot()
s.render.engine="CYCLES";s.cycles.device="CPU";s.cycles.samples=24;s.cycles.use_denoising=True;s.cycles.seed=19
s.render.resolution_x=1280;s.render.resolution_y=720;s.render.resolution_percentage=100
s.render.image_settings.file_format="PNG";s.render.image_settings.color_mode="RGB";s.render.use_file_extension=True
assert s.render.pixel_aspect_x==s.render.pixel_aspect_y
s.render.film_transparent=False
def render(label,f):
    update(f);assert s.camera.name==coverage["frames"][f-1]["camera"]
    path=out/f"{label}-{f:03d}.png";s.render.filepath=str(path)
    t=time.monotonic();bpy.ops.render.render(write_still=True)
    assert path.stat().st_size>0
    report["renders"].append({"variant":label,"frame":f,"camera":s.camera.name,"seconds":time.monotonic()-t,"sha256":hashlib.sha256(path.read_bytes()).hexdigest()});save()
for f in (1,35,130):render("baseline",f)
# Original, asset-free set. Camera-facing emission and transparent non-camera
# rays deliberately keep the established character illumination separate.
# This is a stylized backdrop test, not a physically lit room or a full set.
collection=bpy.data.collections.new("Original Dialogue Interior")
s.collection.children.link(collection)
def material(name,color):
    mat=bpy.data.materials.new(name);mat.use_nodes=True
    nt=mat.node_tree;nt.nodes.clear()
    output=nt.nodes.new("ShaderNodeOutputMaterial")
    ray=nt.nodes.new("ShaderNodeLightPath")
    mix=nt.nodes.new("ShaderNodeMixShader")
    transparent=nt.nodes.new("ShaderNodeBsdfTransparent")
    emission=nt.nodes.new("ShaderNodeEmission")
    emission.inputs["Color"].default_value=(*color,1)
    emission.inputs["Strength"].default_value=1
    nt.links.new(ray.outputs["Is Camera Ray"],mix.inputs[0])
    nt.links.new(transparent.outputs[0],mix.inputs[1]);nt.links.new(emission.outputs[0],mix.inputs[2])
    nt.links.new(mix.outputs[0],output.inputs["Surface"])
    return mat
palette={"wall":(.125,.17,.19),"inset":(.095,.135,.155),"wood":(.23,.16,.115),
         "trim":(.075,.10,.11),"glass":(.28,.36,.39),"glass_soft":(.22,.30,.33)}
materials={k:material("Interior "+k,v) for k,v in palette.items()}
# All dimensions in the original dual camera's orthonormal basis, in scene units.
# Keep every surface well behind the cast, never occluding or contacting a character.
back=protected_min-1.15*h
cx=float(center[0]);cy=float(center[1])
def box(name,x,y,z,dx,dy,dz,mat):
    assert min(dx,dy,dz)>0
    verts=[B.T@np.array([x+sx*dx/2,y+sy*dy/2,z+sz*dz/2]) for sx,sy,sz in
           ((-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),(-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1))]
    faces=[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
    mesh=bpy.data.meshes.new(name);mesh.from_pydata([tuple(v) for v in verts],[],faces);mesh.update()
    obj=bpy.data.objects.new(name,mesh);collection.objects.link(obj);obj.data.materials.append(materials[mat])
    report["set_objects"].append({"name":name,"material":mat,"center":[x,y,z],"dimensions":[dx,dy,dz],"max_depth":z+dz/2})
    return obj
wall=box("Interior Back Wall",cx,cy,back,4.5*h,3.0*h,.045*h,"wall")
# A quiet asymmetrical accent wall, with a muted framed frosted window
# and restrained wood detailing. No external models, textures or logos.
box("Interior Recess",cx-.68*h,cy+.30*h,back+.032*h,.63*h,1.48*h,.016*h,"inset")
for i in range(5):
    box("Interior Timber Slat "+str(i+1),cx-.94*h+i*.075*h,cy+.30*h,back+.052*h,.018*h,1.48*h,.018*h,"wood")
wx=cx+.52*h;wy=cy+.48*h;ww=.56*h;wh=.60*h
box("Interior Window Surround",wx,wy,back+.034*h,ww+.06*h,wh+.06*h,.026*h,"trim")
box("Interior Frosted Window",wx,wy,back+.055*h,ww,wh,.016*h,"glass")
box("Interior Window Lower Panel",wx,wy-.15*h,back+.067*h,ww,.29*h,.009*h,"glass_soft")
for i,xx in enumerate((wx-ww/2,wx,wx+ww/2)):
    box("Interior Window Vertical "+str(i),xx,wy,back+.080*h,.012*h,wh+.025*h,.018*h,"trim")
for i,yy in enumerate((wy-wh/2,wy,wy+wh/2)):
    box("Interior Window Horizontal "+str(i),wx,yy,back+.080*h,ww+.025*h,.012*h,.018*h,"trim")
box("Interior Low Wall Rail",cx,cy-.10*h,back+.045*h,4.3*h,.018*h,.018*h,"wood")
bpy.context.view_layer.update()
set_max=max(float((points(o)@B[2]).max()) for o in collection.objects)
report["set_depth_max"]=set_max
report["min_actor_set_depth_gap"]=protected_min-set_max
assert protected_min-set_max>.8*h
# The backing wall must cover the complete orthographic camera frame at all shots.
# Its projected corners form the screen-aligned wall rectangle.
wall_points=points(wall)
for row in coverage["frames"]:
    f=row["frame"];update(f);cam=s.camera
    assert cam.name==row["camera"] and cam.data.type=="ORTHO"
    assert np.max(np.abs(np.array([tuple(cam.matrix_world.to_3x3().col[i].normalized()) for i in range(3)])-B))<1e-5
    ndc=np.array([tuple(world_to_camera_view(s,cam,Vector(tuple(v)))) for v in wall_points])
    lo,hi=ndc.min(0),ndc.max(0)
    assert lo[0]<0 and lo[1]<0 and hi[0]>1 and hi[1]>1 and lo[2]>0,(f,lo,hi)
    assert hi[2]<cam.data.clip_end
    report["camera_checks"].append({"frame":f,"camera":cam.name})
assert len(report["camera_checks"])==185
for f in frames:
    update(f)
    assert snapshot()==baseline[f],(f,"protected scene changed")
    report["geometry_checks"].append({"frame":f,"exact_mesh_expression_camera_light_match":True})
save()
for f in (1,35,130):render("interior",f)
update(1);bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(out/"interior-candidate.blend"))
report["limitations"]="Original camera-only architectural backdrop; transparent non-camera rays preserve the established lighting design but do not establish physical indoor light transport. 369 sampled depth separation and 185 camera wall coverage checks, five exact protected scene snapshots, six stills. No new character motion, full video, continuous collision or visual acceptance."
report["diagnostic_pass"]=True;save()
print("INTERIOR_RESULT",json.dumps({k:v for k,v in report.items() if k not in ("depth_checks","camera_checks")}),flush=True)
