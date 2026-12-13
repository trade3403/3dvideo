"""Transfer official MHCLO facial fitting deltas; isolate the hairline artifact."""
import addon_utils
import bpy
import importlib
import json
import math
import os
import re
import shutil
import stat
import zipfile
from pathlib import Path, PurePosixPath
from mathutils import Vector

out = Path("output").resolve()
out.mkdir(exist_ok=True)
s = bpy.context.scene
roles = ("Alex", "Emma")
report = {"blender": bpy.app.version_string, "visual_acceptance": False,
          "collision_test": False, "characters": {}, "problems": []}
def update(f):
    s.frame_set(f)
    bpy.context.view_layer.update()
def world_points(o):
    ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return [ev.matrix_world @ v.co for v in ev.data.vertices]
def distance(a,b):
    assert len(a)==len(b)
    return max((x-y).length for x,y in zip(a,b))
def coords(o):
    return [v.co.copy() for v in o.data.vertices]
def evaluated_keys(key_data, depsgraph):
    return key_data.evaluated_get(depsgraph).key_blocks
def expression_values(key_data, depsgraph):
    return {k.name:float(k.value) for k in evaluated_keys(key_data,depsgraph)
            if k.name.startswith("!ex-")}
DRIVER_TOLERANCE = 1e-5
def render(name):
    s.render.filepath=str(out/(name+".png"))
    bpy.ops.render.render(write_still=True)
cam=s.camera
matrix=cam.matrix_world.copy()
scale=cam.data.ortho_scale
def portrait(role,name):
    p=world_points(bpy.data.objects[role])
    top=max(v.z for v in p)
    h=top-min(v.z for v in p)
    p=[v for v in p if v.z>top-.145*h]
    lo=Vector([min(v[i] for v in p) for i in range(3)])
    hi=Vector([max(v[i] for v in p) for i in range(3)])
    center=(lo+hi)/2
    cam.location=center+Vector((0,-2,0))
    cam.rotation_euler=(center-cam.location).to_track_quat("-Z","Y").to_euler()
    cam.data.ortho_scale=max(hi.x-lo.x,hi.z-lo.z)*1.35
    s.render.resolution_x=s.render.resolution_y=768
    bpy.context.view_layer.update()
    render(name)
    cam.matrix_world=matrix
    cam.data.ortho_scale=scale
    s.render.resolution_x,s.render.resolution_y=1280,720
    bpy.context.view_layer.update()
update(13)
s.render.engine="CYCLES"
s.cycles.device="CPU"
s.cycles.samples=32
s.cycles.use_denoising=False
s.view_settings.exposure=-.65
s.render.resolution_percentage=100
s.render.image_settings.file_format="PNG"
# Inventory all actual renderable objects, including names without character prefixes.
report["object_inventory"]=[{"name":o.name,"type":o.type,"hidden":bool(o.hide_render),
    "parent":o.parent.name if o.parent else None,
    "materials":[m.name for m in getattr(o.data,"materials",[]) if m]}
    for o in s.objects if o.type in {"MESH","CURVE","SURFACE","FONT","CURVES"}]
allowed={"Alex.short01","Emma.long01","Alex.high-poly","Emma.high-poly",
         "Alex.eyebrow001","Emma.eyebrow001","Alex.eyelashes01","Emma.eyelashes01"}
# Only explicitly recognized legacy procedural attachments, never arbitrary geometry.
legacy=[]
for o in s.objects:
    if o.name in allowed or o.hide_render or o.type not in {"MESH","CURVE","CURVES"}:
        continue
    if re.search(r"(?:HairCap|SweptHair|Brow_|HairStrands)",o.name,re.I):
        legacy.append(o)
report["legacy_hidden"]=[o.name for o in legacy]
for role in roles:
    portrait(role,"hair-before-"+role)
for o in legacy:
    o.hide_render=True
    o.hide_viewport=True
for role in roles:
    portrait(role,"hair-clean-"+role)
    hair=bpy.data.objects[role+("."+"short01" if role=="Alex" else ".long01")]
    old=hair.hide_render
    try:
        hair.hide_render=True
        portrait(role,"hair-off-"+role)
    finally:
        hair.hide_render=old
# Reuse MPFB's precise MHCLO fitting service, including its scale/offset handling.
repo=bpy.context.preferences.extensions.repos.get("user_default")
if repo is None:
    repo=next(r for r in bpy.context.preferences.extensions.repos if not r.remote_url)
os.makedirs(repo.directory,exist_ok=True)
shutil.copytree(os.path.abspath("mpfb2/src/mpfb"),os.path.join(repo.directory,"mpfb"),dirs_exist_ok=True)
bpy.ops.extensions.repo_refresh_all()
module="bl_ext."+repo.module+".mpfb"
assert addon_utils.enable(module,default_set=True) is not None
def service(name):
    return getattr(importlib.import_module(module+".services."+name.lower()),name)
A,C,L=service("AssetService"),service("ClothesService"),service("LocationService")
with zipfile.ZipFile("assets.zip") as z:
    assert sum(i.file_size for i in z.infolist())<2_000_000_000
    for i in z.infolist():
        p=PurePosixPath(i.filename.replace(chr(92),"/"))
        assert not p.is_absolute() and ".." not in p.parts and ":" not in str(p)
        assert not stat.S_ISLNK(i.external_attr>>16)
ok,error,_,details=A.install_asset_pack_zip(os.path.abspath("assets.zip"),L.get_user_data(),"BLOCK")
assert ok,(error,details)
A.update_all_asset_lists()
# Sample source animation, do not mutate original facial actions.
samples={}
for role in roles:
    samples[role]={}
for f in range(1,186):
    update(f)
    for role in roles:
        source=bpy.data.objects[role].data.shape_keys
        samples[role][f]=expression_values(source,bpy.context.evaluated_depsgraph_get())
for role in roles:
    update(13)
    body=bpy.data.objects[role]
    source=body.data.shape_keys
    row={"accessories":{},"blink_frames":{}}
    report["characters"][role]=row
    # Isolated mesh with the original character's metadata, targets and no animation.
    ref=body.copy()
    ref.data=body.data.copy()
    ref.name=role+".FitReference"
    s.collection.objects.link(ref)
    ref.hide_render=True
    assert ref.data.shape_keys!=source
    ref.data.shape_keys.animation_data_clear()
    rk=ref.data.shape_keys.key_blocks
    active=[k.name for k in source.key_blocks if k.name.startswith("!ex-")
            and max(abs(v[k.name]) for v in samples[role].values())>.01]
    for k in rk:
        if k.name.startswith("!ex-"):
            k.value=0
    bpy.context.view_layer.update()
    for asset in ("eyebrow001","eyelashes01"):
        ob=bpy.data.objects[role+"."+asset]
        assert ob.data.shape_keys is None,ob.name
        scratch=ob.copy()
        scratch.data=ob.data.copy()
        scratch.name=ob.name+".FitScratch"
        s.collection.objects.link(scratch)
        scratch.hide_render=True
        # Refit neutral and each isolated expression before constructing any keys.
        C.fit_clothes_to_human(scratch,ref,set_parent=False)
        neutral=coords(scratch)
        original=coords(ob)
        neutral_error=distance(neutral,original)
        deltas={}
        for name in active:
            rk[name].value=1
            bpy.context.view_layer.update()
            C.fit_clothes_to_human(scratch,ref,set_parent=False)
            fitted=coords(scratch)
            delta=[a-b for a,b in zip(fitted,neutral)]
            assert all(math.isfinite(x) for v in delta for x in v)
            maximum=max(v.length for v in delta)
            if maximum>1e-6:
                deltas[name]=(delta,maximum)
            rk[name].value=0
        bpy.data.objects.remove(scratch,do_unlink=True)
        basis=ob.shape_key_add(name="Basis")
        metrics={}
        gains={}
        for name,(delta,maximum) in deltas.items():
            k=ob.shape_key_add(name=name)
            # Encode the expression at a higher amplitude to avoid small-value
            # suppression in Blender's driver evaluation. Inverse-scale the
            # displacement so the physical deformation is unchanged.
            observed=[v[name] for v in samples[role].values()]
            src=source.key_blocks[name]
            low=min(src.slider_min,min(observed),0.0)
            high=max(src.slider_max,max(observed),1.0)
            gain=min(8.0,9.0/max(abs(low),abs(high),1.0))
            assert gain>=1.0
            k.slider_min=low*gain
            k.slider_max=high*gain
            assert k.slider_min<=min(observed)*gain+1e-6
            assert k.slider_max>=max(observed)*gain-1e-6
            encoding_error=0.0
            for i,v in enumerate(delta):
                k.data[i].co=basis.data[i].co+v/gain
                encoding_error=max(encoding_error,((k.data[i].co-basis.data[i].co)*gain-v).length)
            assert encoding_error<1e-6,(ob.name,name,encoding_error)
            gains[name]=gain
            fc=k.driver_add("value")
            d=fc.driver
            d.type="SCRIPTED"
            d.expression=f"expression * {gain:.17g}"
            v=d.variables.new()
            v.name="expression"
            v.type="SINGLE_PROP"
            v.targets[0].id_type="KEY"
            v.targets[0].id=source
            v.targets[0].data_path=source.key_blocks[name].path_from_id("value")
            metrics[name]=maximum
        row["accessories"][asset]={"neutral_refit_delta":neutral_error,
                                  "max_local_delta_by_key":metrics,
                                  "driver_gain_by_key":gains}
        if asset=="eyelashes01":
            for name in ("!ex-eyeBlinkLeft","!ex-eyeBlinkRight"):
                if metrics.get(name,0)<=1e-6:
                    report["problems"].append(role+" missing lash "+name)
    bpy.data.objects.remove(ref,do_unlink=True)
    # Numeric driver checks on the entire dialogue and evaluated peak displacements.
    for asset in ("eyebrow001","eyelashes01"):
        ob=bpy.data.objects[role+"."+asset]
        target=ob.data.shape_keys
        names=[k.name for k in list(target.key_blocks)[1:]]
        gains=row["accessories"][asset]["driver_gain_by_key"]
        assert names and set(names)==set(gains),ob.name
        worst={"error":0.0}
        drift={"error":0.0}
        raw_worst={"error":0.0}
        invalid=set()
        for f,values in samples[role].items():
            update(f)
            depsgraph=bpy.context.evaluated_depsgraph_get()
            src_eval=evaluated_keys(source,depsgraph)
            dst_eval=evaluated_keys(target,depsgraph)
            for name in names:
                expected=float(src_eval[name].value)
                gain=gains[name]
                encoded_target=float(dst_eval[name].value)
                actual=encoded_target/gain
                raw_source=float(source.key_blocks[name].value)
                raw_target=float(target.key_blocks[name].value)/gain
                err=abs(actual-expected)
                assert all(math.isfinite(x) for x in (expected,actual,raw_source,raw_target))
                details=dict(frame=f,key=name,source=expected,target=actual,
                             source_raw=raw_source,target_raw=raw_target,
                             baseline=values[name],gain=gain,encoded_target=encoded_target,
                             slider_min=float(target.key_blocks[name].slider_min),
                             slider_max=float(target.key_blocks[name].slider_max))
                if err>worst["error"]:
                    worst=dict(details,error=err)
                raw_err=abs(raw_target-raw_source)
                if raw_err>raw_worst["error"]:
                    raw_worst=dict(details,error=raw_err)
                source_err=abs(expected-values[name])
                if source_err>drift["error"]:
                    drift=dict(details,error=source_err)
            for fc in target.animation_data.drivers:
                if not fc.driver.is_valid:
                    invalid.add(fc.data_path)
        metrics=row["accessories"][asset]
        metrics["max_driver_error"]=worst["error"]
        metrics["worst_evaluated_driver_sample"]=worst
        metrics["worst_raw_driver_sample"]=raw_worst
        metrics["worst_source_animation_drift"]=drift
        metrics["invalid_drivers"]=sorted(invalid)
        metrics["driver_tolerance"]=DRIVER_TOLERANCE
        if worst["error"]>DRIVER_TOLERANCE or invalid:
            report["problems"].append(ob.name+" evaluated driver mismatch or invalid driver")
        if drift["error"]>DRIVER_TOLERANCE:
            report["problems"].append(ob.name+" source animation changed")
    peak=max(samples[role],key=lambda f:max(samples[role][f]["!ex-eyeBlinkLeft"],samples[role][f]["!ex-eyeBlinkRight"]))
    row["blink_frames"]["peak"]=peak
    update(peak)
    lash=bpy.data.objects[role+".eyelashes01"]
    animated=world_points(lash)
    ks=list(lash.data.shape_keys.key_blocks)[1:]
    try:
        for k in ks:k.mute=True
        bpy.context.view_layer.update()
        unmorphed=world_points(lash)
    finally:
        for k in ks:k.mute=False
        bpy.context.view_layer.update()
    row["blink_frames"]["evaluated_lash_delta_world"]=distance(animated,unmorphed)
    if row["blink_frames"]["evaluated_lash_delta_world"]<=1e-6:
        report["problems"].append(role+" no evaluated lash motion")
    portrait(role,"blink-follow-"+role)
    update(13)
    portrait(role,"neutral-follow-"+role)
update(13)
s.render.resolution_x,s.render.resolution_y=1280,720
render("dual-follow")
report["diagnostic_pass"]=not report["problems"]
(out/"report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
print("MORPH_FOLLOW_REPORT",json.dumps(report))
if report["problems"]:
    raise RuntimeError("; ".join(report["problems"]))
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(out/"face-follow.blend"))
