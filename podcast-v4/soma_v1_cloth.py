import bpy,json,math
from pathlib import Path
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath=str(Path("u16-input/u16-armature/soma-u16-armature.blend").resolve()))
body=bpy.data.objects["SOMA"]
scene=bpy.context.scene
# Experimental fitted torso shell, derived from mesh topology, not a tailored garment.
scene.frame_set(1)
bpy.context.view_layer.update()
ev=body.evaluated_get(bpy.context.evaluated_depsgraph_get())
m=ev.to_mesh()
try:
    coords=[v.co.copy() for v in m.vertices]
    lo=min(v.y for v in coords); hi=max(v.y for v in coords)
    h=hi-lo
    selected={v.index for v in m.vertices if lo+.48*h<v.co.y<lo+.79*h and abs(v.co.x)<.16*h}
    faces=[tuple(p.vertices) for p in m.polygons if all(i in selected for i in p.vertices)]
    ids=sorted({i for f in faces for i in f})
    assert len(ids)>100 and len(faces)>100
    remap={v:i for i,v in enumerate(ids)}
    mesh=bpy.data.meshes.new("V1 torso shell")
    mesh.from_pydata([coords[i]+m.vertices[i].normal*.008*h for i in ids],[],[tuple(remap[i] for i in f) for f in faces])
    mesh.update()
finally:
    ev.to_mesh_clear()
cloth=bpy.data.objects.new("V1 experimental shell",mesh)
bpy.context.collection.objects.link(cloth)
cloth.matrix_world=body.matrix_world.copy()
# Surface deform follows the evaluated body including corrective shapes.
mod=cloth.modifiers.new("Body surface binding","SURFACE_DEFORM")
mod.target=body
bpy.context.view_layer.objects.active=cloth
bpy.ops.object.surfacedeform_bind(modifier=mod.name)
assert mod.is_bound
out=Path("v1-cloth");out.mkdir(exist_ok=True)
path=out/"v1-shell.blend"
bpy.ops.wm.save_as_mainfile(filepath=str(path.resolve()))
bpy.ops.wm.open_mainfile(filepath=str(path.resolve()))
cloth=bpy.data.objects["V1 experimental shell"];scene=bpy.context.scene
assert cloth.modifiers[0].is_bound
rows=[];first=None
for t in range(1,62):
    scene.frame_set(t);bpy.context.view_layer.update()
    ev=cloth.evaluated_get(bpy.context.evaluated_depsgraph_get());m=ev.to_mesh()
    try:
        points=[v.co.copy() for v in m.vertices]
        assert len(points)==len(ids) and all(math.isfinite(x) for v in points for x in v)
        if first is None:first=points
        rows.append(dict(frame=t,max_displacement=max((a-b).length for a,b in zip(points,first))))
    finally:ev.to_mesh_clear()
assert max(r["max_displacement"] for r in rows)>1e-5
(out/"audit.json").write_text(json.dumps(dict(vertices=len(ids),faces=len(faces),frames=rows,method="experimental surface-bound torso shell",cloth_simulation=False,visual_acceptance=False,collision_acceptance=False),indent=2))
print("shell",len(ids),len(faces),"max displacement",max(r["max_displacement"] for r in rows))
