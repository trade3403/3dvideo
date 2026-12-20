import json, math
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
out=Path("v5-cloth");out.mkdir(exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=str(Path("v1-input/v1-shell.blend").resolve()))
scene=bpy.context.scene
obj=bpy.data.objects["SOMA"]
cloth=bpy.data.objects["V1 experimental shell"]
assert cloth.modifiers[0].is_bound
def geometry(o):
    ev=o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    m=ev.to_mesh()
    try:
        m.calc_loop_triangles()
        return [ev.matrix_world@v.co for v in m.vertices],[tuple(p.vertices) for p in m.loop_triangles]
    finally: ev.to_mesh_clear()
# Bake the selected correction as per-frame mesh shape keys in world coordinates.
source=cloth
samples=[]; bounds=[]; rows=[]
for t in range(1,62):
    scene.frame_set(t);bpy.context.view_layer.update()
    bv,bt=geometry(obj);cv,ct=geometry(source)
    b=BVHTree.FromPolygons(bv,bt,all_triangles=True,epsilon=0)
    points=[v.copy() for v in cv]
    for i,v in enumerate(points):
        p,n,_,dist=b.find_nearest(v)
        signed=(v-p).dot(n)
        if signed<.002 and dist<.04:
            points[i]=v+n*min(.015,.002-signed)
    assert max((a-z).length for a,z in zip(points,cv))<=.0105
    assert not b.overlap(BVHTree.FromPolygons(points,ct,all_triangles=True,epsilon=0))
    samples.append(points);bounds.append(np.asarray(bv))
mesh=bpy.data.meshes.new("V5 corrected shell")
mesh.from_pydata(samples[0],[],ct);mesh.update()
cloth=bpy.data.objects.new("V5 corrected shell",mesh)
scene.collection.objects.link(cloth)
cloth.shape_key_add(name="Basis")
for i,points in enumerate(samples,1):
    key=cloth.shape_key_add(name=f"Frame_{i:03d}")
    key.data.foreach_set("co",np.asarray(points,dtype=np.float32).ravel())
    for t in range(1,62):
        key.value=float(t==i);key.keyframe_insert(data_path="value",frame=t)
source.hide_render=True;source.hide_set(True)
cloth.color=(.12,.32,.55,1)
for p in cloth.data.polygons:p.use_smooth=True
scene.frame_set(1)
path=out/"v5-shell.blend"
bpy.ops.wm.save_as_mainfile(filepath=str(path.resolve()))
bpy.ops.wm.open_mainfile(filepath=str(path.resolve()))
scene=bpy.context.scene;obj=bpy.data.objects["SOMA"];cloth=bpy.data.objects["V5 corrected shell"]
for t in range(1,62):
    scene.frame_set(t);bpy.context.view_layer.update()
    bv,bt=geometry(obj);cv,ct=geometry(cloth)
    assert len(cv)==1527 and len(ct)==2866
    error=max((a-z).length for a,z in zip(cv,samples[t-1]))
    assert error<=1e-5
    pairs=BVHTree.FromPolygons(bv,bt,all_triangles=True,epsilon=0).overlap(BVHTree.FromPolygons(cv,ct,all_triangles=True,epsilon=0))
    assert not pairs,(t,len(pairs))
    rows.append(dict(frame=t,overlap_pairs=len(pairs),replay_error=error))
(out/"audit.json").write_text(json.dumps(dict(frames=rows,visual_acceptance=False,collision_acceptance=False,cloth_simulation=False),indent=2))
print("zero overlap frames",len(rows),"max replay error",max(r["replay_error"] for r in rows))
allv=np.concatenate(bounds)
center = Vector((allv.min(axis=0)+allv.max(axis=0))/2)
span = float(np.max(np.ptp(allv,axis=0)))
assert span > 0
for p in obj.data.polygons:
    p.use_smooth = True
obj.color = (.62,.68,.75,1)
scene.render.engine = "BLENDER_WORKBENCH"
scene.display.shading.light = "STUDIO"
scene.display.shading.color_type = "OBJECT"
scene.display.shading.show_shadows = True
scene.display.shading.show_cavity = True
scene.render.resolution_x = 640
scene.render.resolution_y = 640
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.fps = 30
camera_data = bpy.data.cameras.new("AuditCamera")
camera = bpy.data.objects.new("AuditCamera",camera_data)
scene.collection.objects.link(camera)
scene.camera = camera
camera_data.type = "ORTHO"
camera_data.ortho_scale = span*1.25
# SOMA Y-up: confirm head-to-foot extent and use explicit camera up.
extent = np.ptp(allv,axis=0)
assert extent[1] > extent[2], extent
up = Vector((0,1,0))
for name, direction in (("axis_y",(0,0,1)),("axis_x",(1,0,0)),("oblique",(1,0.15,1))):
    back = Vector(direction).normalized()
    right = up.cross(back).normalized()
    camera_up = back.cross(right).normalized()
    camera.location = center + back*span*3
    camera.rotation_euler = Matrix((right,camera_up,back)).transposed().to_euler()
    assert camera_up.dot(up) > .95
    for i in range(1,62):
        scene.frame_set(i)
        scene.render.filepath = str((out/f"{name}-{i:03d}.png").resolve())
        bpy.ops.render.render(write_still=True)
