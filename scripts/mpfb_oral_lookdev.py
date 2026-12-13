"""Official oral lookdev; candidate, not collision or visual acceptance."""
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
A,C,L,H=service("AssetService"),service("ClothesService"),service("LocationService"),service("HumanService")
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

selections=(("teeth","teeth_base","Teeth"),("tongue","tongue01","Tongue"))
report["inventory"]={cat:sorted(str(p) for p in A.list_mhclo_assets(cat)) for cat,_,_ in selections}
report["license_source"]="https://static.makehumancommunity.org/assets/assetpacks/makehuman_system_assets.html"
peaks={r:max(samples[r],key=lambda f:samples[r][f]["!ex-jawOpen"]) for r in roles}
report["jaw_peaks"]=peaks
def existing():
    dg=bpy.context.evaluated_depsgraph_get()
    return {r+"."+a:{k.name:float(k.value) for k in evaluated_keys(bpy.data.objects[r+"."+a].data.shape_keys,dg)}
            for r in roles for a in ("eyebrow001","eyelashes01")}
baseline={}
for f in range(1,186):
    update(f)
    baseline[f]=existing()
for role in roles:
    update(peaks[role])
    portrait(role,"before-jaw-"+role)
for role in roles:
    update(13)
    body=bpy.data.objects[role]
    source=body.data.shape_keys
    row={"accessories":{},"imported":[],"geometry":{}}
    report["characters"][role]=row
    rig=next(m.object for m in body.modifiers if m.type=="ARMATURE")
    original_names=list(source.key_blocks.keys())
    values={k.name:k.value for k in source.key_blocks if k.name.startswith("!ex-")}
    try:
        for name in values:source.key_blocks[name].value=0
        bpy.context.view_layer.update()
        for category,asset,kind in selections:
            path=A.find_asset_absolute_path(asset+".mhclo",category)
            assert path,(category,asset,report["inventory"])
            bpy.ops.object.select_all(action="DESELECT")
            body.select_set(True)
            bpy.context.view_layer.objects.active=body
            ob=H.add_mhclo_asset(path,body,asset_type=kind,material_type="MAKESKIN",
                                  subdiv_levels=0,import_subrig=False)
            assert ob.name==role+"."+asset
            assert ob.type=="MESH" and len(ob.data.vertices)>20
            assert any(m.type=="ARMATURE" and m.object==rig for m in ob.modifiers)
            assert len(ob.data.materials)>0 and not ob.hide_render
            deform={b.name for b in rig.data.bones if b.use_deform}
            indices={g.index for g in ob.vertex_groups if g.name in deform}
            sums=[sum(g.weight for g in v.groups if g.group in indices) for v in ob.data.vertices]
            assert min(sums)>1e-8,(ob.name,"unweighted vertex")
            row["imported"].append({"name":ob.name,"vertices":len(sums),"weight_min":min(sums),
                                    "weight_max":max(sums),"license":"CC0"})
        assert list(source.key_blocks.keys())==original_names
    finally:
        for name,val in values.items():source.key_blocks[name].value=val
    update(13)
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
    for asset in ("teeth_base","tongue01"):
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
        row["accessories"][asset]["jaw_local_delta"]=metrics.get("!ex-jawOpen",0)
        if metrics.get("!ex-jawOpen",0)<=1e-6:
            report["problems"].append(role+" missing jaw deformation "+asset)
    bpy.data.objects.remove(ref,do_unlink=True)
    # Numeric driver checks on the entire dialogue and evaluated peak displacements.
    for asset in ("teeth_base","tongue01"):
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

    peak=peaks[role]
    quiet=min(samples[role],key=lambda f:samples[role][f]["!ex-jawOpen"])
    def bounds(p):
        assert p and all(math.isfinite(x) for v in p for x in v)
        return [[min(v[i] for v in p) for i in range(3)],
                [max(v[i] for v in p) for i in range(3)]]
    for _,asset,_ in selections:
        ob=bpy.data.objects[role+"."+asset]
        update(quiet)
        neutral=world_points(ob)
        update(peak)
        opened=world_points(ob)
        assert len(neutral)==len(opened)==len(ob.data.vertices)
        b=bounds(opened)
        bp=bounds(world_points(body))
        height=bp[1][2]-bp[0][2]
        assert max(b[1][i]-b[0][i] for i in range(3))<.16*height,(ob.name,b)
        assert b[0][2]>bp[1][2]-.23*height,(ob.name,b,bp)
        ratios=[]
        for e in ob.data.edges:
            i,j=e.vertices
            length=(neutral[i]-neutral[j]).length
            if length>1e-5:ratios.append((opened[i]-opened[j]).length/length)
        assert ratios and all(math.isfinite(x) for x in ratios)
        ratios.sort()
        row["geometry"][asset]={"quiet_frame":quiet,"jaw_peak_frame":peak,
            "quiet_bounds":bounds(neutral),"peak_bounds":b,
            "max_world_displacement":distance(neutral,opened),
            "edge_ratio_min":ratios[0],"edge_ratio_max":ratios[-1],
            "edge_ratio_p95":ratios[int(.95*(len(ratios)-1))],
            "note":"Includes head motion; edge strain is diagnostic only."}
    update(peak)
    portrait(role,"after-jaw-"+role)
    update(quiet)
    portrait(role,"after-quiet-"+role)
source_drift=0.0
previous_drift=0.0
for f in range(1,186):
    update(f)
    for role in roles:
        current=expression_values(bpy.data.objects[role].data.shape_keys,bpy.context.evaluated_depsgraph_get())
        source_drift=max(source_drift,max(abs(v-current[n]) for n,v in samples[role][f].items()))
    current=existing()
    for obj,vals in baseline[f].items():
        previous_drift=max(previous_drift,max(abs(v-current[obj][n]) for n,v in vals.items()))
report["source_animation_max_drift"]=source_drift
report["prior_accessory_max_drift"]=previous_drift
if max(source_drift,previous_drift)>DRIVER_TOLERANCE:
    report["problems"].append("original face animation or prior accessory changed")
bpy.ops.file.pack_all()
for role in roles:
    for _,asset,_ in selections:
        ob=bpy.data.objects[role+"."+asset]
        images={}
        seen=set()
        def walk(tree):
            if tree is None or tree.as_pointer() in seen:return
            seen.add(tree.as_pointer())
            for n in tree.nodes:
                if n.type=="GROUP":walk(n.node_tree)
                elif n.type=="TEX_IMAGE" and n.image:
                    im=n.image
                    images[im.name]={"source":im.source,"packed":bool(im.packed_files),"size":list(im.size)}
        for m in ob.data.materials:
            if m and m.use_nodes:walk(m.node_tree)
        for im in images.values():
            assert im["source"]!="FILE" or (im["packed"] and min(im["size"])>0)
        report["characters"][role]["geometry"][asset]["textures"]=images
update(13)
s.render.resolution_x,s.render.resolution_y=1280,720
render("oral-dual")
report["diagnostic_pass"]=not report["problems"]
(out/"report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
print("ORAL_LOOKDEV_REPORT",json.dumps(report))
if report["problems"]:
    raise RuntimeError("; ".join(report["problems"]))
bpy.ops.wm.save_as_mainfile(filepath=str(out/"oral-lookdev.blend"))
