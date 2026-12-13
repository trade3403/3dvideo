"""Isolate mouthClose deformation over the complete 185-frame dialogue.

This is a diagnostic only: it never edits source shape-key values or animation.
It compares evaluated character geometry with the original mouthClose key enabled
and temporarily muted, then restores the original mute state before continuing.
"""
import bpy
import numpy as np
import json
from pathlib import Path

out=Path("output").resolve()
out.mkdir(exist_ok=True)
scene=bpy.context.scene
roles=("Alex","Emma")
TOL=1e-5
report={"blender":bpy.app.version_string,"frames":185,"visual_acceptance":False,
        "collision_test":False,"production_rig":False,"characters":{},"problems":[]}

def update(frame):
    scene.frame_set(frame)
    bpy.context.view_layer.update()

def world_points(obj):
    ev=obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return np.asarray([tuple(ev.matrix_world @ v.co) for v in ev.data.vertices],dtype=np.float64)

def expression_value(body,key_name):
    dg=bpy.context.evaluated_depsgraph_get()
    keys=body.data.shape_keys.evaluated_get(dg).key_blocks
    return float(keys[key_name].value)

def render(name):
    scene.render.filepath=str(out/(name+".png"))
    bpy.ops.render.render(write_still=True)

camera=scene.camera
camera_matrix=camera.matrix_world.copy()
camera_scale=camera.data.ortho_scale
camera_lens=camera.data.lens
def portrait(role,name):
    pts=world_points(bpy.data.objects[role])
    top=float(pts[:,2].max())
    height=top-float(pts[:,2].min())
    head=pts[pts[:,2]>top-.145*height]
    lo=head.min(axis=0); hi=head.max(axis=0)
    from mathutils import Vector
    center=Vector((lo+hi)/2)
    camera.location=center+Vector((0,-2,0))
    camera.rotation_euler=(center-camera.location).to_track_quat("-Z","Y").to_euler()
    camera.data.ortho_scale=max(float(hi[0]-lo[0]),float(hi[2]-lo[2]))*1.35
    scene.render.resolution_x=scene.render.resolution_y=768
    bpy.context.view_layer.update()
    render(name)
    camera.matrix_world=camera_matrix
    camera.data.ortho_scale=camera_scale
    camera.data.lens=camera_lens
    scene.render.resolution_x,scene.render.resolution_y=1280,720
    bpy.context.view_layer.update()

scene.render.engine="CYCLES"
scene.cycles.device="CPU"
scene.cycles.samples=32
scene.cycles.use_denoising=False
scene.render.resolution_percentage=100
scene.view_settings.exposure=-.65
scene.render.image_settings.file_format="PNG"

for role in roles:
    body=bpy.data.objects.get(role)
    if body is None or body.type!="MESH" or body.data.shape_keys is None:
        report["problems"].append(role+" body or shape keys missing")
        continue
    keys=body.data.shape_keys
    key=keys.key_blocks.get("!ex-mouthClose")
    if key is None:
        report["problems"].append(role+" !ex-mouthClose missing")
        continue
    original_mute=bool(key.mute)
    basis=keys.key_blocks[0]
    source_local=np.asarray([tuple(v.co) for v in body.data.vertices],dtype=np.float64)
    shape_delta=np.asarray([tuple(key.data[i].co-basis.data[i].co)
                            for i in range(len(body.data.vertices))],dtype=np.float64)
    # Evaluated modifiers can change vertex count; compare A/B on evaluated topology
    # and keep source shape-key vertex indices in a separate diagnostic list.
    update(1)
    initial_eval=body.evaluated_get(bpy.context.evaluated_depsgraph_get())
    initial_mesh=initial_eval.to_mesh()
    local=np.asarray([tuple(v.co) for v in initial_mesh.vertices],dtype=np.float64)
    initial_eval.to_mesh_clear()
    finite=np.isfinite(shape_delta).all() and np.isfinite(local).all()
    if not finite:
        report["problems"].append(role+" mouthClose contains non-finite shape deltas")
        continue
    max_per_vertex=np.zeros(len(local),dtype=np.float64)
    frame_max=[]
    value_samples={}
    active_snapshots={}
    muted_snapshots={}
    quiet_frame=None
    peak_frame=None
    quiet_jaw=1e9
    peak_jaw=-1.0
    for frame in range(1,186):
        update(frame)
        vals={k.name:float(k.value) for k in keys.key_blocks if k.name.startswith("!ex-")}
        value_samples[frame]=vals
        if vals.get("!ex-jawOpen",0.0)<quiet_jaw:
            quiet_jaw=vals.get("!ex-jawOpen",0.0);quiet_frame=frame
        if vals.get("!ex-jawOpen",0.0)>peak_jaw:
            peak_jaw=vals.get("!ex-jawOpen",0.0);peak_frame=frame
        active=world_points(body)
        try:
            key.mute=True
            bpy.context.view_layer.update()
            muted=world_points(body)
        finally:
            key.mute=original_mute
            bpy.context.view_layer.update()
        if active.shape!=muted.shape or active.shape[0]!=len(local) or not np.isfinite(active).all() or not np.isfinite(muted).all():
            report["problems"].append(role+" invalid evaluated mesh at frame "+str(frame))
            break
        delta=np.linalg.norm(active-muted,axis=1)
        max_per_vertex=np.maximum(max_per_vertex,delta)
        idx=int(np.argmax(delta))
        frame_max.append({"frame":frame,"mouthClose":vals.get("!ex-mouthClose",0.0),
                           "jawOpen":vals.get("!ex-jawOpen",0.0),
                           "max_world_delta":float(delta[idx]),"vertex":idx})
        if frame in (quiet_frame,peak_frame):
            active_snapshots[frame]=active.copy()
            muted_snapshots[frame]=muted.copy()
    # Render direct A/B comparisons at quiet and jaw-open frames.
    if quiet_frame is not None:
        update(quiet_frame)
        portrait(role,"mouthClose-on-quiet-"+role)
        try:
            key.mute=True
            bpy.context.view_layer.update()
            portrait(role,"mouthClose-off-quiet-"+role)
        finally:
            key.mute=original_mute
            bpy.context.view_layer.update()
    if peak_frame is not None:
        update(peak_frame)
        portrait(role,"mouthClose-on-jawPeak-"+role)
    if not frame_max:
        continue
    frame_worst=max(frame_max,key=lambda x:x["max_world_delta"])
    order=np.argsort(max_per_vertex)
    top_ids=order[-20:][::-1]
    source_norm=np.linalg.norm(shape_delta,axis=1)
    source_top_ids=np.argsort(source_norm)[-20:][::-1]
    zmin,zmax=float(local[:,2].min()),float(local[:,2].max())
    xmin,xmax=float(local[:,0].min()),float(local[:,0].max())
    zspan=max(zmax-zmin,1e-12)
    xmid=(xmin+xmax)/2
    xspan=max(xmax-xmin,1e-12)
    bands=[]
    for low,high in ((.70,.80),(.80,.88),(.88,.95),(.95,1.001)):
        mask=((local[:,2]>=zmin+low*zspan)&(local[:,2]<zmin+high*zspan)&
              (np.abs(local[:,0]-xmid)<.28*xspan))
        values=max_per_vertex[mask]
        bands.append({"z_fraction":[low,high],"vertex_count":int(mask.sum()),
                      "max_delta":float(values.max()) if len(values) else 0.0,
                      "p95_delta":float(np.percentile(values,95)) if len(values) else 0.0})
    row={"quiet_frame":quiet_frame,"jaw_peak_frame":peak_frame,
         "quiet_expressions":value_samples[quiet_frame],
         "peak_expressions":value_samples[peak_frame],
         "source_key_mute_restored":bool(key.mute)==original_mute,
         "shape_key_local_delta":{"max":float(np.linalg.norm(shape_delta,axis=1).max()),
             "p95":float(np.percentile(np.linalg.norm(shape_delta,axis=1),95)),
             "nonzero_vertices":int(np.count_nonzero(np.linalg.norm(shape_delta,axis=1)>TOL))},
         "evaluated_world_delta":{"max":frame_worst["max_world_delta"],
             "p95_per_vertex_over_frames":float(np.percentile(max_per_vertex,95)),
             "affected_vertices_over_tolerance":int(np.count_nonzero(max_per_vertex>TOL)),
             "worst_frame":frame_worst,"frame_samples":frame_max},
         "lower_face_bands":bands,
         "top_evaluated_vertices":[{"evaluated_index":int(i),"local_coordinate":local[i].tolist(),
                                    "max_world_delta":float(max_per_vertex[i])} for i in top_ids],
         "top_source_shape_key_vertices":[{"source_index":int(i),"local_coordinate":source_local[i].tolist(),
                                           "shape_key_delta":shape_delta[i].tolist(),
                                           "shape_key_delta_length":float(source_norm[i])}
                                          for i in source_top_ids],
         "diagnostic_only":True}
    report["characters"][role]=row
    if row["evaluated_world_delta"]["max"]<=TOL:
        report["problems"].append(role+" mouthClose has no measurable evaluated effect")
    if bool(key.mute)!=original_mute:
        report["problems"].append(role+" mouthClose mute state not restored")
    # Confirm the source animation values remain identical after the A/B test.
    for frame in range(1,186):
        update(frame)
        now={k.name:float(k.value) for k in keys.key_blocks if k.name.startswith("!ex-")}
        if max(abs(now[n]-v) for n,v in value_samples[frame].items())>TOL:
            report["problems"].append(role+" source animation changed at frame "+str(frame))
            break

update(13)
scene.render.resolution_x,scene.render.resolution_y=1280,720
render("lip-diagnostic-dual")
report["diagnostic_pass"]=not report["problems"]
(out/"report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
print("LIP_DIAGNOSTIC_REPORT",json.dumps(report))
if report["problems"]:
    raise RuntimeError("; ".join(report["problems"]))
