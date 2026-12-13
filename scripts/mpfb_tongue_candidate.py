"""Baked evaluated tongue clearance candidate, bounded to the existing dialogue."""
import bpy
import numpy as np
import json
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
out=Path("output");out.mkdir(exist_ok=True)
s=bpy.context.scene
report={"visual_acceptance":False,"collision_acceptance":False,"production_rig":False,"characters":{}}
def update(f):
    s.frame_set(f);bpy.context.view_layer.update()
def geometry(o):
    ev=o.evaluated_get(bpy.context.evaluated_depsgraph_get());m=ev.to_mesh()
    try:
        m.calc_loop_triangles()
        return np.array([tuple(ev.matrix_world@v.co) for v in m.vertices]),[tuple(t.vertices) for t in m.loop_triangles]
    finally:ev.to_mesh_clear()
def tree(p,t):
    return BVHTree.FromPolygons([Vector(v) for v in p],t,all_triangles=True,epsilon=0)
def expressions(body):
    k=body.data.shape_keys.evaluated_get(bpy.context.evaluated_depsgraph_get()).key_blocks
    return {v.name:float(v.value) for v in k if v.name.startswith("!ex-")}
cam=s.camera;cm=cam.matrix_world.copy();cs=cam.data.ortho_scale
s.render.engine="CYCLES";s.cycles.device="CPU";s.cycles.samples=24;s.cycles.use_denoising=True
s.render.resolution_percentage=100;s.render.image_settings.file_format="PNG"
def portrait(body,name):
    p,_=geometry(body);top=p[:,2].max();height=top-p[:,2].min()
    head=p[p[:,2]>top-.145*height];lo=head.min(0);hi=head.max(0)
    center=Vector((lo+hi)/2);cam.location=center+Vector((0,-2,0))
    cam.rotation_euler=(center-cam.location).to_track_quat("-Z","Y").to_euler()
    cam.data.ortho_scale=max(hi[0]-lo[0],hi[2]-lo[2])*1.35
    s.render.resolution_x=s.render.resolution_y=768
    bpy.context.view_layer.update();s.render.filepath=str(out/(name+".png"))
    bpy.ops.render.render(write_still=True)
    cam.matrix_world=cm;cam.data.ortho_scale=cs;bpy.context.view_layer.update()
for role in ("Alex","Emma"):
    body=bpy.data.objects[role];teeth=bpy.data.objects[role+".teeth_rigid"];src=bpy.data.objects[role+".tongue01"]
    source={};target={};expr={};tri=None
    for f in range(1,186):
        update(f);p,t=geometry(src)
        assert np.isfinite(p).all() and len(p)==len(src.data.vertices)
        if tri is None:tri=t
        assert tri==t
        source[f]=p;target[f]=p.mean(0)+(p-p.mean(0))*.85+np.array([0,.004,0])
        expr[f]=expressions(body)
    peak=max(expr,key=lambda f:expr[f]["!ex-jawOpen"])
    update(peak);portrait(body,"before-"+role)
    # Preserve source topology, UVs and materials. Candidate uses one baked
    # relative shape per frame, in world coordinates, with no armature modifier.
    mesh=src.data.copy()
    ob=bpy.data.objects.new(role+".tongue_clearance_baked",mesh)
    s.collection.objects.link(ob)
    if mesh.shape_keys:ob.shape_key_clear()
    assert mesh.shape_keys is None
    for v,p in zip(mesh.vertices,target[1]):v.co=Vector(p)
    basis=ob.shape_key_add(name="Basis")
    for f in range(2,186):
        k=ob.shape_key_add(name=f"Frame_{f:04d}",from_mix=False)
        for v,p in zip(k.data,target[f]):v.co=Vector(p)
        for at,val in ((f-1,0),(f,1),(f+1,0)):
            k.value=val;k.keyframe_insert(data_path="value",frame=at)
        k.value=0
    src.hide_render=True;src.hide_viewport=True
    total=0;maximum=0;body_max=0;err=0.;drift=0.;displacement=0.;rows=[]
    for f in range(1,186):
        update(f);p,t=geometry(ob);q,u=geometry(teeth);b,v=geometry(body)
        assert t==tri and p.shape==target[f].shape and np.isfinite(p).all()
        err=max(err,float(np.linalg.norm(p-target[f],axis=1).max()))
        displacement=max(displacement,float(np.linalg.norm(p-source[f],axis=1).max()))
        tt=tree(p,t);n=len(tree(q,u).overlap(tt));m=len(tree(b,v).overlap(tt))
        total+=n;maximum=max(maximum,n);body_max=max(body_max,m)
        current=expressions(body);drift=max(drift,max(abs(current[k]-x) for k,x in expr[f].items()))
        rows.append({"frame":f,"teeth_tongue":n,"body_tongue":m})
    expected={"Alex":(40239,369),"Emma":(41971,386)}[role]
    report["characters"][role]={"total_pairs":total,"max_pairs":maximum,"body_max":body_max,"geometry_error":err,"source_animation_drift":drift,"max_displacement":displacement,"samples":rows}
    # Float32 mesh conversion may perturb triangle contact at numerical boundaries.
    assert err<1e-5 and drift<1e-5 and displacement<=.008 and body_max==0
    assert total<=expected[0]*1.01 and maximum<=expected[1]+5
    update(peak);portrait(body,"after-"+role)
update(13);s.render.resolution_x=1280;s.render.resolution_y=720
s.render.filepath=str(out/"dual.png");bpy.ops.render.render(write_still=True)
report["diagnostic_pass"]=True
report["limitations"]="185-frame world-space shape-key bake only; no production tongue controller, no subframe or phoneme acceptance, no signed penetration depth; Emma body-teeth unchanged."
(out/"report.json").write_text(json.dumps(report,indent=2))
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str((out/"tongue-clearance.blend").resolve()))
