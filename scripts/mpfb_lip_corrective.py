"""Jaw-dependent mouthClose corrective candidate; preserve source animation."""
import bpy
import numpy as np
import json
from pathlib import Path
from mathutils import Vector
out=Path("output");out.mkdir(exist_ok=True)
s=bpy.context.scene
roles=("Alex","Emma")
report={"visual_acceptance":False,"collision_test":False,"production_rig":False,"characters":{}}
def update(f):
    s.frame_set(f);bpy.context.view_layer.update()
def pts(o):
    e=o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return np.array([tuple(e.matrix_world@v.co) for v in e.data.vertices])
def vals(o):
    k=o.data.shape_keys.evaluated_get(bpy.context.evaluated_depsgraph_get()).key_blocks
    return {x.name:float(x.value) for x in k if x.name.startswith("!ex-")}
def gate(jaw):
    t=min(1.,max(0.,(jaw-.02)/.33))
    return t*t*(3.-2.*t)
cam=s.camera
matrix=cam.matrix_world.copy()
scale=cam.data.ortho_scale
def portrait(o,name):
    p=pts(o);top=p[:,2].max();height=top-p[:,2].min()
    head=p[p[:,2]>top-.145*height]
    lo=head.min(0);hi=head.max(0)
    center=Vector((lo+hi)/2)
    cam.location=center+Vector((0,-2,0))
    cam.rotation_euler=(center-cam.location).to_track_quat("-Z","Y").to_euler()
    cam.data.ortho_scale=max(hi[0]-lo[0],hi[2]-lo[2])*1.35
    s.render.resolution_x=s.render.resolution_y=768
    bpy.context.view_layer.update()
    s.render.filepath=str(out/(name+".png"))
    bpy.ops.render.render(write_still=True)
    cam.matrix_world=matrix;cam.data.ortho_scale=scale
    bpy.context.view_layer.update()
s.render.engine="CYCLES";s.cycles.device="CPU";s.cycles.samples=32
s.cycles.use_denoising=False;s.view_settings.exposure=-.65
s.render.resolution_percentage=100;s.render.image_settings.file_format="PNG"
for role in roles:
    body=bpy.data.objects[role];keys=body.data.shape_keys
    original=keys.key_blocks["!ex-mouthClose"]
    assert not original.mute and keys.use_relative
    ref=original.relative_key
    assert ref==keys.key_blocks[0]
    frames={};before={};muted={}
    for f in range(1,186):
        update(f);frames[f]=vals(body);before[f]=pts(body)
        try:
            original.mute=True;bpy.context.view_layer.update()
            muted[f]=pts(body)
        finally:
            original.mute=False;bpy.context.view_layer.update()
        assert before[f].shape==muted[f].shape
    quiet=max(frames,key=lambda f:frames[f]["!ex-mouthClose"]*(1-gate(frames[f]["!ex-jawOpen"])))
    peak=max(frames,key=lambda f:frames[f]["!ex-jawOpen"])
    update(quiet);portrait(body,"before-quiet-"+role)
    update(peak);portrait(body,"before-peak-"+role)
    delta=np.array([tuple(a.co-b.co) for a,b in zip(original.data,ref.data)])
    assert np.isfinite(delta).all()
    corr=body.shape_key_add(name="Corrective_mouthClose_jaw",from_mix=False)
    corr.relative_key=ref;corr.slider_min=-1.;corr.slider_max=1.
    for i,d in enumerate(delta):corr.data[i].co=ref.data[i].co+Vector(d)
    fc=corr.driver_add("value");driver=fc.driver;driver.type="SCRIPTED"
    for name,key in (("close",original),("jaw",keys.key_blocks["!ex-jawOpen"])):
        v=driver.variables.new();v.name=name;v.type="SINGLE_PROP"
        v.targets[0].id_type="KEY";v.targets[0].id=keys
        v.targets[0].data_path=key.path_from_id("value")
    # Smoothstep gate: suppress excessive closure near resting jaw, preserve at open jaw.
    t="min(1,max(0,(jaw-0.02)/0.33))"
    driver.expression=f"-close*(1-({t})**2*(3-2*({t})))"
    worst=0.;drift=0.;max_unchanged=0.;max_driver=0.;samples=[]
    for f in range(1,186):
        update(f);v=frames[f];g=gate(v["!ex-jawOpen"])
        actual=pts(body)
        expected=muted[f]+g*(before[f]-muted[f])
        assert actual.shape==expected.shape and np.isfinite(actual).all()
        err=float(np.linalg.norm(actual-expected,axis=1).max())
        worst=max(worst,err)
        now=vals(body);drift=max(drift,max(abs(now[n]-x) for n,x in v.items()))
        ev=keys.evaluated_get(bpy.context.evaluated_depsgraph_get()).key_blocks
        max_driver=max(max_driver,abs(float(ev[corr.name].value)+v["!ex-mouthClose"]*(1-g)))
        if abs(v["!ex-mouthClose"])<1e-8:
            max_unchanged=max(max_unchanged,float(np.linalg.norm(actual-before[f],axis=1).max()))
        samples.append({"frame":f,"gate":g,"original_delta":float(np.linalg.norm(before[f]-muted[f],axis=1).max()),"corrected_delta":float(np.linalg.norm(actual-muted[f],axis=1).max())})
    report["characters"][role]={"quiet":quiet,"peak":peak,"max_geometry_error":worst,"source_animation_drift":drift,"max_driver_error":max_driver,"zero_close_geometry_drift":max_unchanged,"driver_valid":bool(driver.is_valid),"frames":samples}
    update(quiet);portrait(body,"after-quiet-"+role)
    update(peak);portrait(body,"after-peak-"+role)
    assert worst<1e-4 and drift<1e-5 and max_unchanged<1e-5 and max_driver<1e-5 and driver.is_valid,report["characters"][role]
update(13);s.render.resolution_x=1280;s.render.resolution_y=720
s.render.filepath=str(out/"dual.png");bpy.ops.render.render(write_still=True)
report["diagnostic_pass"]=True
(out/"report.json").write_text(json.dumps(report,indent=2))
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str((out/"lip-corrective.blend").resolve()))
