import bpy,json,math
from mathutils import Vector
from pathlib import Path
root=Path("soma-continuous-motion")
d=json.loads((root/"continuous-motion-data.json").read_text())
frames=d["frames"];base=frames[0]["vertices"];faces=d["faces"]
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
scene=bpy.context.scene
scene.render.fps=d["fps"];scene.frame_start=1;scene.frame_end=len(frames)
mesh=bpy.data.meshes.new("SOMA_Continuous_Arm_Mesh")
mesh.from_pydata(base,[],faces);mesh.update()
obj=bpy.data.objects.new("SOMA_Continuous_Arm_MeshCache",mesh);bpy.context.collection.objects.link(obj)
basis=obj.shape_key_add(name="Basis")
for f in frames[1:]:
 key=obj.shape_key_add(name="Pose_%03d"%f["frame"])
 for i,v in enumerate(f["vertices"]):key.data[i].co=Vector(v)
 for n in range(1,len(frames)+1):
  key.value=float(n==f["frame"])
  key.keyframe_insert(data_path="value",frame=n)
# Validate actual evaluated geometry at every sampled frame.
errors=[]
for f in frames:
 scene.frame_set(f["frame"])
 evaluated=obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
 actual=evaluated.to_mesh()
 try:
  assert len(actual.vertices)==len(f["vertices"])
  error=max(math.dist(v.co,ref) for v,ref in zip(actual.vertices,f["vertices"]))
  assert math.isfinite(error) and error<1e-5,(f["frame"],error)
  errors.append(error)
 finally:
  evaluated.to_mesh_clear()
print("Evaluated mesh max error:",max(errors))
# Shape keys are retained as per-frame geometry states. Avoid Blender-version-specific
# Action.fcurves access; the animation is a mesh-cache preview, not a bone rig.
# Create a camera and basic lighting for a reproducible preview render.
bpy.ops.object.camera_add(location=(2.2,-3.0,1.4),rotation=(math.radians(70),0,math.radians(35)))
scene.camera=bpy.context.object
bpy.ops.object.light_add(type="AREA",location=(0,-2,2));bpy.context.object.data.energy=900
scene.render.resolution_x=960;scene.render.resolution_y=540;scene.render.resolution_percentage=100
scene.frame_set(11)
scene.render.image_settings.file_format="PNG"
scene.render.filepath=str(root/"motion-preview-frame-011.png")
bpy.ops.render.render(write_still=True)
report={"frames":len(frames),"fps":d["fps"],"duration_seconds":len(frames)/d["fps"],
 "evaluated_mesh_max_error":max(errors),"evaluated_frames":len(errors),"mesh_vertices":len(base),"motion_joint":d["pose_joint"],
 "representation":"SOMA per-frame vertex mesh cache via shape keys; not a production armature",
 "visual_acceptance":False,"production_approved":False,
 "preview_image":"motion-preview-frame-011.png",
 "note":"Preview is a technical deformation visualization. Do not interpret as a complete dressed human or realistic body-motion result."}
(root/"continuous-motion-report.json").write_text(json.dumps(report,indent=2)+"\n")
bpy.ops.wm.save_as_mainfile(filepath=str(root/"continuous-motion-preview.blend"))
print(json.dumps(report,indent=2))
