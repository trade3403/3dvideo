"""Hierarchical rotation transfer in shared armature space, synthetic fixture."""
import bpy, math, json
from mathutils import Quaternion, Vector
from pathlib import Path

def rig(name, directions, rolls):
    data=bpy.data.armatures.new(name)
    obj=bpy.data.objects.new(name,data)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active=obj
    obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    prev=None
    for i,(direction,roll) in enumerate(zip(directions,rolls)):
        bone=data.edit_bones.new("joint"+str(i))
        bone.head=prev.tail if prev else (0,0,0)
        bone.tail=bone.head+Vector(direction)
        bone.roll=roll
        if prev: bone.parent=prev;bone.use_connect=True
        prev=bone
    bpy.ops.object.mode_set(mode="OBJECT")
    obj.select_set(False)
    for p in obj.pose.bones: p.rotation_mode="QUATERNION"
    return obj

def transfer(source,target):
    for a in source.pose.bones:
        b=target.pose.bones[a.name]
        basis=b.bone.matrix_local.to_quaternion().inverted() @ a.bone.matrix_local.to_quaternion()
        b.rotation_quaternion=(basis @ a.rotation_quaternion @ basis.inverted()).normalized()

def deformation(p):
    return p.matrix.to_quaternion() @ p.bone.matrix_local.to_quaternion().inverted()

bpy.ops.wm.read_factory_settings(use_empty=True)
source=rig("source",[(0,1,0),(0,1,1),(0,0,1)],[0,.2,.4])
target=rig("target",[(1,0,1),(0,2,1),(1,1,0)],[.7,-.4,.9])
scene=bpy.context.scene
scene.frame_end=61
scene.render.fps=30
expected={}
max_error=0
for frame in range(1,62):
    scene.frame_set(frame)
    for i,p in enumerate(source.pose.bones):
        p.rotation_quaternion=Quaternion(Vector((1+i,2,3)).normalized(),.3*(i+1)*math.sin((frame-1)*math.pi/30))
    transfer(source,target)
    bpy.context.view_layer.update()
    expected[frame]={p.name:deformation(p).copy() for p in source.pose.bones}
    for p in target.pose.bones:
        p.keyframe_insert(data_path="rotation_quaternion",frame=frame)
out=Path("w7-output");out.mkdir(exist_ok=True)
file=(out/"fixture.blend").resolve()
bpy.ops.wm.save_as_mainfile(filepath=str(file))
bpy.ops.wm.open_mainfile(filepath=str(file))
target=bpy.data.objects["target"]
for frame in range(1,62):
    bpy.context.scene.frame_set(frame)
    for p in target.pose.bones:
        actual=deformation(p)
        for v in (Vector((1,0,0)),Vector((0,1,0)),Vector((0,0,1))):
            max_error=max(max_error,((actual@v)-(expected[frame][p.name]@v)).length)
assert max_error<1e-5,max_error
report=dict(frames=61,bones=3,max_hierarchy_replay_error=max_error,synthetic=True,hd_acceptance=False)
(out/"audit.json").write_text(json.dumps(report,indent=2))
print("W7 hierarchy",json.dumps(report))
