"""Official face-asset lookdev: controlled stills and animation diagnostics."""
import addon_utils
import bpy
import importlib
import json
import math
import os
import shutil
import stat
import zipfile
from pathlib import Path, PurePosixPath
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

out = Path("output").resolve()
out.mkdir(exist_ok=True)
s = bpy.context.scene
roles = ("Alex", "Emma")
report = {"visual_acceptance": False, "collision_test": False,
          "source": "https://static.makehumancommunity.org/assets/assetpacks/makehuman_system_assets.html",
          "characters": {}, "sampled_frames": [], "blender": bpy.app.version_string}
def update(frame):
    s.frame_set(frame)
    bpy.context.view_layer.update()
def points(o):
    e = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return [e.matrix_world @ v.co for v in e.data.vertices]
def bounds(p):
    assert p and all(math.isfinite(x) for v in p for x in v)
    return [[min(v[i] for v in p) for i in range(3)],
            [max(v[i] for v in p) for i in range(3)]]
def texture_info(o):
    result = {}
    visited = set()
    def walk(tree):
        if tree is None or tree.as_pointer() in visited:
            return
        visited.add(tree.as_pointer())
        for n in tree.nodes:
            if n.type == "GROUP":
                walk(n.node_tree)
            elif n.type == "TEX_IMAGE" and n.image:
                im = n.image
                result[im.name] = {"size": list(im.size), "source": im.source,
                                   "packed": bool(im.packed_files)}
    for m in o.data.materials:
        if m and m.use_nodes:
            walk(m.node_tree)
    return result
def weights(o, rig):
    deform = {b.name for b in rig.data.bones if b.use_deform}
    all_bones = {b.name for b in rig.data.bones}
    def totals(names):
        idx = {g.index for g in o.vertex_groups if g.name in names}
        w = [sum(g.weight for g in v.groups if g.group in idx) for v in o.data.vertices]
        return dict(min=min(w), max=max(w), zero=sum(x <= 1e-8 for x in w),
                    above_005=sum(abs(x-1)>.05 for x in w))
    return {"deform": totals(deform), "all_bones": totals(all_bones),
            "nondeform_bone_groups": sorted(g.name for g in o.vertex_groups
                                          if g.name in all_bones-deform)}
def render(name):
    s.render.filepath = str(out / (name + ".png"))
    bpy.ops.render.render(write_still=True)
s.render.engine = "CYCLES"
s.cycles.device = "CPU"
s.cycles.samples = 32
s.cycles.use_denoising = False
s.view_settings.exposure = -.65
s.render.resolution_x = 1280
s.render.resolution_y = 720
s.render.resolution_percentage = 100
s.render.image_settings.file_format = "PNG"
update(13)
render("before-dual")
cam = s.camera
camera_matrix = cam.matrix_world.copy()
camera_scale = cam.data.ortho_scale
def portrait(role, name):
    body = bpy.data.objects[role]
    p = points(body)
    lo, hi = bounds(p)
    h = hi[2]-lo[2]
    head = [v for v in p if v.z > hi[2]-.145*h]
    low, high = bounds(head)
    center = Vector([(a+b)/2 for a,b in zip(low,high)])
    cam.location = center+Vector((0,-2,0))
    cam.rotation_euler = (center-cam.location).to_track_quat("-Z","Y").to_euler()
    cam.data.ortho_scale = max(high[0]-low[0],high[2]-low[2])*1.35
    s.render.resolution_x = s.render.resolution_y = 768
    bpy.context.view_layer.update()
    render(name)
    cam.matrix_world = camera_matrix
    cam.data.ortho_scale = camera_scale
    s.render.resolution_x, s.render.resolution_y = 1280,720
    bpy.context.view_layer.update()
for role in roles:
    portrait(role, "before-"+role)

# Reuse the pinned, previously validated MPFB installation and official asset pack.
repo = bpy.context.preferences.extensions.repos.get("user_default")
if repo is None:
    repo = next(r for r in bpy.context.preferences.extensions.repos if not r.remote_url)
os.makedirs(repo.directory, exist_ok=True)
shutil.copytree(os.path.abspath("mpfb2/src/mpfb"), os.path.join(repo.directory,"mpfb"), dirs_exist_ok=True)
bpy.ops.extensions.repo_refresh_all()
module = "bl_ext."+repo.module+".mpfb"
assert addon_utils.enable(module, default_set=True) is not None
def service(name):
    return getattr(importlib.import_module(module+".services."+name.lower()), name)
A,H,L = service("AssetService"),service("HumanService"),service("LocationService")
with zipfile.ZipFile("assets.zip") as z:
    assert sum(i.file_size for i in z.infolist()) < 2_000_000_000
    for i in z.infolist():
        p=PurePosixPath(i.filename.replace(chr(92),"/"))
        assert not p.is_absolute() and ".." not in p.parts and ":" not in str(p)
        assert not stat.S_ISLNK(i.external_attr>>16)
ok,error,_,details=A.install_asset_pack_zip(os.path.abspath("assets.zip"),L.get_user_data(),"BLOCK")
assert ok,(error,details)
A.update_all_asset_lists()
report["inventory"]={cat:[Path(x).name for x in A.list_mhclo_assets(cat)]
                     for cat in ("eyes","eyebrows","eyelashes")}
selections = (("eyes","high-poly","Eyes","PROCEDURAL_EYES"),
              ("eyebrows","eyebrow001","Eyebrows","MAKESKIN"),
              ("eyelashes","eyelashes01","Eyelashes","MAKESKIN"))
added = {}
for role in roles:
    update(13)
    body=bpy.data.objects[role]
    rig=next(m.object for m in body.modifiers if m.type=="ARMATURE")
    keys=body.data.shape_keys
    original=list(keys.key_blocks.keys())
    values={k.name:k.value for k in keys.key_blocks if k.name.startswith("!ex-")}
    report["characters"][role]={"assets":[],"old_hidden":[]}
    row=report["characters"][role]
    if role=="Emma":
        row["hair_weight_diagnostic"]=weights(bpy.data.objects["Emma.long01"],rig)
    added[role]=[]
    try:
        for name in values:
            keys.key_blocks[name].value=0
        bpy.context.view_layer.update()
        for category,name,kind,material in selections:
            path=A.find_asset_absolute_path(name+".mhclo",category)
            assert path,(category,name,report["inventory"])
            bpy.ops.object.select_all(action="DESELECT")
            body.select_set(True)
            bpy.context.view_layer.objects.active=body
            ob=H.add_mhclo_asset(path,body,asset_type=kind,material_type=material,
                                 subdiv_levels=0,import_subrig=False)
            assert ob and len(ob.data.vertices)>0 and len(ob.data.materials)>0
            assert any(m.type=="ARMATURE" and m.object==rig for m in ob.modifiers),ob.name
            added[role].append(ob)
            bpy.context.view_layer.update()
            p=points(ob)
            b=bounds(p)
            # Guard against the historic giant-eye / misplaced accessory regression.
            body_bounds=bounds(points(body))
            h=body_bounds[1][2]-body_bounds[0][2]
            assert max(b[1][i]-b[0][i] for i in range(3))<.25*h,(ob.name,b,h)
            assert b[0][2]>body_bounds[1][2]-.23*h,(ob.name,b,body_bounds)
            row["assets"].append(dict(name=ob.name,kind=kind,vertices=len(ob.data.vertices),
                                      bounds=b,weights=weights(ob,rig),license="CC0"))
        assert list(keys.key_blocks.keys())==original
    finally:
        for name,val in values.items():
            keys.key_blocks[name].value=val
    for ob in s.objects:
        if ob.name.startswith(role+"_") and any(k in ob.name.lower() for k in ("sclera","iris","pupil","brow","lash")):
            ob.hide_render=True
            ob.hide_viewport=True
            row["old_hidden"].append(ob.name)
    assert len([n for n in row["old_hidden"] if any(k in n.lower() for k in ("sclera","iris","pupil"))])==6
    bpy.context.view_layer.update()
bpy.ops.file.pack_all()
for role,objects in added.items():
    for row,ob in zip(report["characters"][role]["assets"],objects):
        row["textures"]=texture_info(ob)
        for im in row["textures"].values():
            assert im["source"]!="FILE" or (im["packed"] and min(im["size"])>0)
update(13)
render("after-dual")
for role in roles:
    portrait(role,"after-"+role)
# Sample all dialogue frames; render peaks rather than only arbitrary neutral frames.
for f in range(1,186):
    update(f)
    row={"frame":f}
    for role in roles:
        k=bpy.data.objects[role].data.shape_keys.key_blocks
        row[role]={name:float(k[name].value) for name in ("!ex-jawOpen","!ex-eyeBlinkLeft","!ex-eyeBlinkRight")}
    report["sampled_frames"].append(row)
for role in roles:
    peak=max(report["sampled_frames"],key=lambda r:r[role]["!ex-jawOpen"])
    blink=max(report["sampled_frames"],key=lambda r:max(r[role]["!ex-eyeBlinkLeft"],r[role]["!ex-eyeBlinkRight"]))
    report["characters"][role]["jaw_peak"]=peak
    report["characters"][role]["blink_peak"]=blink
    assert peak[role]["!ex-jawOpen"]>.1,(role,peak)
    update(peak["frame"])
    portrait(role,"jaw-peak-"+role)
    update(blink["frame"])
    portrait(role,"blink-peak-"+role)
update(13)
# Candidate, not visually accepted; lashes/brows may need morph transfer.
report["morph_sync_verified"]=False
(out/"report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
bpy.ops.wm.save_as_mainfile(filepath=str(out/"face-lookdev.blend"))
print("FACE_LOOKDEV_REPORT",json.dumps({k:v for k,v in report.items() if k!="sampled_frames"}))
