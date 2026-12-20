"""Synthetic linear blend skinning verification against evaluated Blender mesh."""
import bpy, math, json
from mathutils import Vector, Quaternion
from pathlib import Path

bpy.ops.wm.read_factory_settings(use_empty=True)
data=bpy.data.armatures.new("rig")
rig=bpy.data.objects.new("rig",data)
bpy.context.collection.objects.link(rig)
bpy.context.view_layer.objects.active=rig
rig.select_set(True)
bpy.ops.object.mode_set(mode="EDIT")
a=data.edit_bones.new("lower");a.head=(0,0,0);a.tail=(0,1,0)
b=data.edit_bones.new("upper");b.head=(0,1,0);b.tail=(0,2,0);b.parent=a;b.use_connect=True
bpy.ops.object.mode_set(mode="OBJECT")
verts=[(x,y,0) for y in (0,.5,1,1.5,2) for x in (-.2,.2)]
faces=[(i,i+1,i+3,i+2) for i in range(0,8,2)]
mesh=bpy.data.meshes.new("strip");mesh.from_pydata(verts,[],faces);mesh.update()
obj=bpy.data.objects.new("strip",mesh);bpy.context.collection.objects.link(obj)
g1=obj.vertex_groups.new(name="lower");g2=obj.vertex_groups.new(name="upper")
weights=[]
for i,(_,y,_) in enumerate(verts):
    w=max(0,min(1,1.5-y));weights.append(w)
    if w:g1.add([i],w,"REPLACE")
    if w<1:g2.add([i],1-w,"REPLACE")
mod=obj.modifiers.new("skin","ARMATURE");mod.object=rig;mod.use_deform_preserve_volume=False
scene=bpy.context.scene;scene.frame_end=61;scene.render.fps=30
expected={}
for frame in range(1,62):
    scene.frame_set(frame)
    for i,p in enumerate(rig.pose.bones):
        p.rotation_mode="QUATERNION"
        p.rotation_quaternion=Quaternion((0,0,1),(.3+i*.4)*math.sin((frame-1)*math.pi/30))
        p.keyframe_insert(data_path="rotation_quaternion",frame=frame)
    bpy.context.view_layer.update()
    mats=[rig.pose.bones[n].matrix @ data.bones[n].matrix_local.inverted() for n in ("lower","upper")]
    expected[frame]=[w*(mats[0]@Vector(v))+(1-w)*(mats[1]@Vector(v)) for v,w in zip(verts,weights)]
out=Path("w8-output");out.mkdir(exist_ok=True)
file=(out/"fixture.blend").resolve()
bpy.ops.wm.save_as_mainfile(filepath=str(file))
bpy.ops.wm.open_mainfile(filepath=str(file))
obj=bpy.data.objects["strip"]
max_error=0;max_motion=0
for frame in range(1,62):
    bpy.context.scene.frame_set(frame)
    evaluated=obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    m=evaluated.to_mesh()
    try:
        assert len(m.vertices)==len(verts)
        for i,v in enumerate(m.vertices):
            assert all(math.isfinite(x) for x in v.co)
            max_error=max(max_error,(v.co-expected[frame][i]).length)
            max_motion=max(max_motion,(v.co-Vector(verts[i])).length)
    finally:evaluated.to_mesh_clear()
assert max_error<1e-5,max_error
assert max_motion>.1,max_motion
report=dict(frames=61,vertices=len(verts),max_skin_error=max_error,max_motion=max_motion,synthetic=True,hd_acceptance=False)
(out/"audit.json").write_text(json.dumps(report,indent=2))
print("W8 skin",json.dumps(report))
