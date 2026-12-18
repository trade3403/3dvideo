import bpy,json,math
from mathutils import Vector
from pathlib import Path
root=Path("soma-continuous-motion")
d=json.loads((root/"continuous-motion-data.json").read_text())
frames=d["frames"];base=frames[0]["vertices"];faces=d["faces"]
scene=bpy.context.scene
scene.render.fps=d["fps"];scene.frame_start=1;scene.frame_end=len(frames)
mesh=bpy.data.meshes.new("SOMA_Continuous_Arm_Mesh")
mesh.from_pydata(base,[],faces);mesh.update()
obj=bpy.data.objects.new("SOMA_Continuous_Arm_MeshCache",mesh);bpy.context.collection.objects.link(obj)
basis=obj.shape_key_add(name="Basis")
for f in frames[1:]:
 key=obj.shape_key_add(name="Pose_%03d"%f["frame"])
 for i,v in enumerate(f["vertices"]):key.data[i].co=Vector(v)
 key.value=0.0
 key.keyframe_insert(data_path="value",frame=1)
 key.value=1.0
 key.keyframe_insert(data_path="value",frame=f["frame"])
# Linear interpolation and one-hot-like transitions create temporal mesh states;
# a mesh cache is used intentionally, not misrepresented as a bone rig.
for key in obj.data.shape_keys.key_blocks:
 if key.name=="Basis":continue
 for fc in key.id_data.animation_data.action.fcurves if key.id_data.animation_data else []:
  for kp in fc.keyframe_points:kp.interpolation="LINEAR"
# Create a camera and basic lighting for a reproducible preview render.
bpy.ops.object.camera_add(location=(2.2,-3.0,1.4),rotation=(math.radians(70),0,math.radians(35)))
scene.camera=bpy.context.object
bpy.ops.object.light_add(type="AREA",location=(0,-2,2));bpy.context.object.data.energy=900
scene.render.resolution_x=960;scene.render.resolution_y=540;scene.render.resolution_percentage=100
scene.render.image_settings.file_format="FFMPEG";scene.render.ffmpeg.format="MPEG4"
scene.render.filepath=str(root/"left-arm-motion-preview.mp4")
scene.frame_set(1)
report={"frames":len(frames),"fps":d["fps"],"duration_seconds":len(frames)/d["fps"],
 "mesh_vertices":len(base),"motion_joint":d["pose_joint"],
 "representation":"SOMA per-frame vertex mesh cache via shape keys; not a production armature",
 "visual_acceptance":False,"production_approved":False,
 "note":"Preview is a technical deformation visualization. Do not interpret as a complete dressed human or realistic body-motion result."}
(root/"continuous-motion-report.json").write_text(json.dumps(report,indent=2)+"\n")
bpy.ops.wm.save_as_mainfile(filepath=str(root/"continuous-motion-preview.blend"))
print(json.dumps(report,indent=2))
