"""Read-only seam check between the frozen first chapter and new second chapter.
Both local timelines use 1..720; the join is global frame 720 -> 721.
This verifies saved geometry/pose/camera continuity, not pixel or sound quality.
"""
import bpy,hashlib,json,math
import numpy as np
from pathlib import Path
out=Path("output").resolve()
report_path=out/"chapter-seam-report.json"
roles=("Alex","Emma")
report={"diagnostic_pass":False,"visual_acceptance":False,"phoneme_sync_verified":False,
        "first_global_frame":720,"second_global_frame":721}
def save():
    report_path.write_text(json.dumps(report,indent=2))
save()
def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def geometry(o,dg):
    ev=o.evaluated_get(dg);mesh=ev.to_mesh()
    try:
        points=np.array([tuple(ev.matrix_world@v.co) for v in mesh.vertices])
        topology=hashlib.sha256(repr(tuple(tuple(p.vertices) for p in mesh.polygons)).encode()).hexdigest()
        assert len(points)>0 and np.isfinite(points).all()
        return points,topology
    finally:ev.to_mesh_clear()
def snapshot(frame):
    s=bpy.context.scene
    assert (s.frame_start,s.frame_end,s.render.fps,s.render.fps_base)==(1,720,24,1)
    assert (s.render.resolution_x,s.render.resolution_y,s.render.resolution_percentage)==(960,540,100)
    s.frame_set(int(frame),subframe=frame-int(frame));bpy.context.view_layer.update()
    dg=bpy.context.evaluated_depsgraph_get()
    meshes={o.name:geometry(o,dg) for o in s.objects if o.type=="MESH" and not o.hide_render and o.name.startswith(roles)}
    assert len(meshes)==16
    room={o.name:geometry(o,dg) for o in bpy.data.collections["Original Dialogue Interior"].objects if o.type=="MESH" and not o.hide_render}
    assert room
    bones={};expressions={}
    for role in roles:
        ob=bpy.data.objects[role]
        rig=next(m.object for m in ob.modifiers if m.type=="ARMATURE")
        bones[role]={b.name:np.array(rig.matrix_world@b.matrix) for b in rig.pose.bones}
        k=ob.data.shape_keys.evaluated_get(dg).key_blocks
        expressions[role]={x.name:float(x.value) for x in k if x.name.startswith("!ex-") or x.name=="Corrective_mouthClose_jaw"}
    cam=s.camera
    assert cam and cam.name=="Camera.001" and cam.data.type=="ORTHO"
    camera={"name":cam.name,"matrix":np.array(cam.matrix_world),"scale":float(cam.data.ortho_scale),
            "shift":[float(cam.data.shift_x),float(cam.data.shift_y)],
            "clip":[float(cam.data.clip_start),float(cam.data.clip_end)]}
    return meshes,room,bones,expressions,camera
def mesh_errors(a,b):
    assert set(a)==set(b)
    errors={}
    for n,(p,t) in a.items():
        q,u=b[n];assert p.shape==q.shape and t==u,(n,"topology mismatch")
        errors[n]=float(np.linalg.norm(p-q,axis=1).max())
    return errors
first=Path("chapter01/story30-gesture-candidate.blend").resolve()
second=out/"story30-gesture-candidate.blend"
report["first_blend_sha256"]=sha(first);report["second_blend_sha256"]=sha(second)
assert report["first_blend_sha256"]=="449eafa22aecac12378e6a006e413ff9e1f66e1a45fd51d93255a03c4aaaf333"
bpy.ops.wm.open_mainfile(filepath=str(first))
a_prev=snapshot(719.5);a=snapshot(720)
bpy.ops.wm.open_mainfile(filepath=str(second))
b=snapshot(1);b_next=snapshot(1.5)
actor=mesh_errors(a[0],b[0]);room=mesh_errors(a[1],b[1])
bone={};expr={}
for r in roles:
    assert set(a[2][r])==set(b[2][r]) and set(a[3][r])==set(b[3][r])
    bone[r]=max(float(np.abs(x-b[2][r][k]).max()) for k,x in a[2][r].items())
    expr[r]=max(abs(x-b[3][r][k]) for k,x in a[3][r].items())
ca,cb=a[4],b[4]
cam=max(float(np.abs(ca["matrix"]-cb["matrix"]).max()),abs(ca["scale"]-cb["scale"]),
        *[abs(x-y) for k in ("shift","clip") for x,y in zip(ca[k],cb[k])])
report.update({"actor_mesh_displacement":actor,"room_mesh_displacement":room,
               "body_bone_matrix_error":bone,"expression_error":expr,"camera_error":cam,
               "incoming_halfstep_displacement":mesh_errors(a_prev[0],a[0]),
               "outgoing_halfstep_displacement":mesh_errors(b[0],b_next[0]),
               "camera":ca["name"],"actor_mesh_count":len(actor),"room_mesh_count":len(room),
               "limits":{"actor_mesh":1e-5,"room_mesh":1e-5,"body_bone":1e-5,"expression":1e-6,"camera":1e-6},
               "limitations":"Boundary continuity of saved geometry, body bones, expression and active camera only; no audio listening, pixel continuity, continuous collision or artistic acceptance."})
save()
assert max(actor.values())<1e-5 and max(room.values())<1e-5,(actor,room)
assert max(bone.values())<1e-5 and max(expr.values())<1e-6,(bone,expr)
assert cam<1e-6,cam
assert sha(first)==report["first_blend_sha256"] and sha(second)==report["second_blend_sha256"]
report["diagnostic_pass"]=True;save()
print("CHAPTER_SEAM_RESULT",json.dumps(report),flush=True)
