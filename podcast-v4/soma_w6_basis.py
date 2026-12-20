"""Rest-basis rotation conversion for aligned armature object spaces."""
import bpy, math, json
from mathutils import Quaternion, Vector
from pathlib import Path

def convert(source_rest,target_rest,delta):
    basis=target_rest.inverted() @ source_rest
    return (basis @ delta @ basis.inverted()).normalized()

def rig(name,tail,roll):
    data=bpy.data.armatures.new(name)
    obj=bpy.data.objects.new(name,data)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active=obj
    obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bone=data.edit_bones.new("head")
    bone.head=(0,0,0);bone.tail=tail;bone.roll=roll
    bpy.ops.object.mode_set(mode="OBJECT")
    obj.select_set(False)
    obj.pose.bones["head"].rotation_mode="QUATERNION"
    return obj

bpy.ops.wm.read_factory_settings(use_empty=True)
source=rig("source",(0,1,0),0.2)
target=rig("target",(1,0,1),0.7)
a=source.data.bones["head"].matrix_local.to_quaternion()
b=target.data.bones["head"].matrix_local.to_quaternion()
scene=bpy.context.scene
scene.frame_end=61
scene.render.fps=30
max_error=0; naive_error=0
for frame in range(1,62):
    scene.frame_set(frame)
    q=Quaternion(Vector((1,2,3)).normalized(),0.6*math.sin((frame-1)*math.pi/30))
    p=target.pose.bones["head"]
    p.rotation_quaternion=convert(a,b,q)
    bpy.context.view_layer.update()
    expected=a @ q @ a.inverted()
    actual=p.matrix.to_quaternion() @ b.inverted()
    naive=b @ q @ b.inverted()
    for v in (Vector((1,0,0)),Vector((0,1,0)),Vector((0,0,1))):
        max_error=max(max_error,((actual@v)-(expected@v)).length)
        naive_error=max(naive_error,((naive@v)-(expected@v)).length)
    p.keyframe_insert(data_path="rotation_quaternion",frame=frame)
assert max_error<1e-5,max_error
assert naive_error>0.1,naive_error
out=Path("w6-output");out.mkdir(exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=str((out/"fixture.blend").resolve()))
report=dict(frames=61,max_basis_vector_error=max_error,naive_error=naive_error,synthetic=True,hd_acceptance=False)
(out/"audit.json").write_text(json.dumps(report,indent=2))
print("W6 basis",json.dumps(report))
