"""Test small residual mouthClose fractions at rest without changing source assets.

The corrective key is temporary, driven by the original mouthClose and jawOpen keys,
and removed after each floor value. The sweep is a visual candidate, not acceptance.
"""
import bpy
import numpy as np
import json
from pathlib import Path
from mathutils import Vector

out=Path("output").resolve()
out.mkdir(exist_ok=True)
scene=bpy.context.scene
roles=("Alex","Emma")
floors=(0.10,0.20,0.30,0.40)
TOL=1e-5
report={"blender":bpy.app.version_string,"frames":185,"residual_floors":list(floors),
        "visual_acceptance":False,"collision_test":False,"production_rig":False,
        "characters":{},"problems":[]}

def update(frame):
    scene.frame_set(frame)
    bpy.context.view_layer.update()

def points(obj):
    ev=obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return np.asarray([tuple(ev.matrix_world@v.co) for v in ev.data.vertices],dtype=np.float64)

def smooth(jaw):
    t=min(1.0,max(0.0,(jaw-.02)/.33))
    return t*t*(3.0-2.0*t)

def gate(jaw,floor):
    return floor+(1.0-floor)*smooth(jaw)

def render(name):
    scene.render.filepath=str(out/(name+".png"))
    bpy.ops.render.render(write_still=True)

camera=scene.camera
camera_matrix=camera.matrix_world.copy()
camera_scale=camera.data.ortho_scale
camera_lens=camera.data.lens
def portrait(role,name):
    p=points(bpy.data.objects[role])
    top=float(p[:,2].max())
    height=top-float(p[:,2].min())
    head=p[p[:,2]>top-.145*height]
    lo=head.min(axis=0);hi=head.max(axis=0)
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
scene.cycles.samples=16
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
    close=keys.key_blocks.get("!ex-mouthClose")
    jaw=keys.key_blocks.get("!ex-jawOpen")
    if close is None or jaw is None or close.mute:
        report["problems"].append(role+" source close/jaw keys missing or muted")
        continue
    original_mute=bool(close.mute)
    basis=close.relative_key
    if basis!=keys.key_blocks[0]:
        report["problems"].append(role+" mouthClose basis is not Basis")
        continue
    delta=np.asarray([tuple(close.data[i].co-basis.data[i].co)
                      for i in range(len(body.data.vertices))],dtype=np.float64)
    if not np.isfinite(delta).all():
        report["problems"].append(role+" non-finite source delta")
        continue
    samples={}
    before={}
    muted={}
    for frame in range(1,186):
        update(frame)
        samples[frame]={"close":float(close.value),"jaw":float(jaw.value)}
        before[frame]=points(body)
        try:
            close.mute=True
            bpy.context.view_layer.update()
            muted[frame]=points(body)
        finally:
            close.mute=original_mute
            bpy.context.view_layer.update()
        if before[frame].shape!=muted[frame].shape:
            report["problems"].append(role+" topology mismatch at frame "+str(frame))
            break
    if len(before)!=185:
        continue
    quiet=max(samples,key=lambda f:samples[f]["close"]*(1.0-smooth(samples[f]["jaw"])))
    peak=max(samples,key=lambda f:samples[f]["jaw"])
    original_effect=np.linalg.norm(before[quiet]-muted[quiet],axis=1)
    row={"quiet_frame":quiet,"jaw_peak_frame":peak,
         "quiet_expressions":samples[quiet],"peak_expressions":samples[peak],
         "original_quiet_delta":float(original_effect.max()),"candidates":{}}
    for floor in floors:
        corr=body.shape_key_add(name="__lipCloseFloor_"+str(int(floor*100)),from_mix=False)
        corr.relative_key=basis
        corr.slider_min=-1.0
        corr.slider_max=1.0
        for i,d in enumerate(delta):
            corr.data[i].co=basis.data[i].co+Vector(d.tolist())
        fc=corr.driver_add("value")
        driver=fc.driver
        driver.type="SCRIPTED"
        for name,key in (("close",close),("jaw",jaw)):
            v=driver.variables.new()
            v.name=name
            v.type="SINGLE_PROP"
            v.targets[0].id_type="KEY"
            v.targets[0].id=keys
            v.targets[0].data_path=key.path_from_id("value")
        t="min(1,max(0,(jaw-0.02)/0.33))"
        gate_expr=f"({floor:.8f}+(1-{floor:.8f})*(({t})**2*(3-2*({t}))))"
        driver.expression=f"-close*(1-{gate_expr})"
        max_geometry_error=0.0
        max_driver_error=0.0
        source_drift=0.0
        invalid=False
        for frame in range(1,186):
            update(frame)
            g=gate(samples[frame]["jaw"],floor)
            actual=points(body)
            expected=muted[frame]+g*(before[frame]-muted[frame])
            if actual.shape!=expected.shape or not np.isfinite(actual).all():
                report["problems"].append(role+" invalid corrected mesh "+str(floor))
                break
            max_geometry_error=max(max_geometry_error,float(np.linalg.norm(actual-expected,axis=1).max()))
            ev=keys.evaluated_get(bpy.context.evaluated_depsgraph_get()).key_blocks
            max_driver_error=max(max_driver_error,abs(float(ev[corr.name].value)+samples[frame]["close"]*(1-g)))
            now=float(close.value)
            source_drift=max(source_drift,abs(now-samples[frame]["close"]))
            invalid=invalid or not driver.is_valid
        update(quiet)
        corrected=points(body)
        residual=np.linalg.norm(corrected-muted[quiet],axis=1)
        ratio=residual/(original_effect+1e-12)
        metrics={"rest_residual_fraction":floor,
                 "quiet_gate":gate(samples[quiet]["jaw"],floor),
                 "quiet_residual_max":float(residual.max()),
                 "quiet_residual_p95":float(np.percentile(residual,95)),
                 "quiet_residual_ratio_median":float(np.median(ratio[original_effect>TOL])),
                 "quiet_residual_ratio_p95":float(np.percentile(ratio[original_effect>TOL],95)),
                 "max_geometry_error_185_frames":max_geometry_error,
                 "max_driver_error_185_frames":max_driver_error,
                 "source_animation_drift":source_drift,
                 "driver_valid":not invalid}
        row["candidates"][str(floor)]=metrics
        portrait(role,"lip-floor-"+str(int(floor*100))+"-"+role)
        body.shape_key_remove(corr)
        bpy.context.view_layer.update()
        if max(max_geometry_error,max_driver_error,source_drift)>TOL or invalid:
            report["problems"].append(role+" candidate regression "+str(floor))
    row["source_mute_restored"]=bool(close.mute)==original_mute
    if not row["source_mute_restored"]:
        report["problems"].append(role+" source mute state changed")
    report["characters"][role]=row

update(13)
scene.render.resolution_x,scene.render.resolution_y=1280,720
render("lip-floor-dual")
report["diagnostic_pass"]=not report["problems"]
(out/"report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
print("LIP_FLOOR_SWEEP",json.dumps(report))
if report["problems"]:
    raise RuntimeError("; ".join(report["problems"]))
