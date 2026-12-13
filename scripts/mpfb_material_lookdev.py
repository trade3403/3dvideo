"""Conservative skin and hair shader lookdev on the reviewed studio scene."""
import bpy, json, math, time
import numpy as np
from pathlib import Path
from mathutils import Vector
s=bpy.context.scene
out=Path("output").resolve();out.mkdir(exist_ok=True)
source=json.loads(Path("previous/report.json").read_text())
assert source["diagnostic_pass"] and len(source["renders"])==6
roles=("Alex","Emma")
targets={"Alex":"skin","Emma":"skin","Alex.short01":"hair","Emma.long01":"hair"}
report={"diagnostic_pass":False,"visual_acceptance":False,"collision_acceptance":False,
        "material_audit":{},"changes":[],"renders":[],"geometry_checks":[]}
def save():
    (out/"report.json").write_text(json.dumps(report,indent=2))
save()
def update(f):
    s.frame_set(f);bpy.context.view_layer.update()
def points(o):
    ev=o.evaluated_get(bpy.context.evaluated_depsgraph_get());m=ev.to_mesh()
    try:
        p=np.array([tuple(ev.matrix_world@v.co) for v in m.vertices],dtype=np.float64)
        assert len(p) and np.isfinite(p).all(),o.name
        return p
    finally:ev.to_mesh_clear()
def expressions(r):
    keys=bpy.data.objects[r].data.shape_keys.evaluated_get(bpy.context.evaluated_depsgraph_get()).key_blocks
    return {k.name:float(k.value) for k in keys if k.name.startswith("!ex-")}
visible=[o for o in s.objects if o.type=="MESH" and not o.hide_render and o.name.startswith(roles)]
assert set(o.name for o in visible)==set(source["visible_meshes"])
objects={n:bpy.data.objects[n] for n in targets}
assert all(o in visible for o in objects.values())
def snapshot():
    return {o.name:points(o) for o in visible},{r:expressions(r) for r in roles}
def material_slots(o):
    return tuple(slot.material for slot in o.material_slots)
protected={o.name:material_slots(o) for o in s.objects if o.type=="MESH" and o.name not in targets}
original={n:material_slots(o) for n,o in objects.items()}
frames=(13,60,140)
base={}
for f in frames:
    update(f);base[f]=snapshot()
cam=s.camera
assert cam and cam.type=="CAMERA" and cam.data.type=="ORTHO"
update(13)
cam_matrix=cam.matrix_world.copy();cam_scale=cam.data.ortho_scale
cam_basis=cam.matrix_world.to_3x3()
toward=cam_basis.col[2].normalized()
up=cam_basis.col[1].normalized()
# Derive reproducible portraits from measured upper head bounds; restore original camera.
views={}
for r in roles:
    p=base[13][0][r];height=p[:,2].max()-p[:,2].min()
    head=p[p[:,2]>p[:,2].max()-.145*height]
    assert len(head)>100
    lo,hi=head.min(0),head.max(0)
    center=Vector(tuple((lo+hi)/2))
    views[r]=(center,max(float(hi[0]-lo[0]),float(hi[2]-lo[2]))*1.5)
s.render.engine="CYCLES";s.cycles.device="CPU";s.cycles.samples=24
s.cycles.use_denoising=True;s.cycles.seed=19
s.render.resolution_percentage=100
s.render.image_settings.file_format="PNG";s.render.image_settings.color_mode="RGB"
s.render.use_file_extension=True
def render(label,view,frame):
    update(frame)
    try:
        if view=="dual":
            s.render.resolution_x=1280;s.render.resolution_y=720
        else:
            center,scale=views[view]
            cam.location=center+toward*2
            cam.rotation_euler=(center-cam.location).to_track_quat("-Z","Y").to_euler()
            cam.data.ortho_scale=scale
            s.render.resolution_x=s.render.resolution_y=768
        bpy.context.view_layer.update()
        path=out/f"{label}-{view}-{frame:03d}.png"
        s.render.filepath=str(path)
        t=time.monotonic();bpy.ops.render.render(write_still=True)
        assert path.stat().st_size>0
        row={"variant":label,"view":view,"frame":frame,"seconds":time.monotonic()-t}
        report["renders"].append(row);save()
        print("MATERIAL_RENDER",json.dumps(row),flush=True)
    finally:
        cam.matrix_world=cam_matrix;cam.data.ortho_scale=cam_scale
        s.render.resolution_x=1280;s.render.resolution_y=720
        bpy.context.view_layer.update()
def active_principled(mat):
    assert mat and mat.use_nodes and mat.node_tree, "Missing node material"
    nt=mat.node_tree
    outputs=[n for n in nt.nodes if n.type=="OUTPUT_MATERIAL" and n.is_active_output]
    assert len(outputs)==1,(mat.name,"active material output")
    # Traverse shader links only: linked texture/normal graphs stay intact.
    stack=[l.from_node for l in outputs[0].inputs["Surface"].links]
    seen=set();found=[]
    while stack:
        n=stack.pop()
        if n.as_pointer() in seen:continue
        seen.add(n.as_pointer())
        if n.type=="BSDF_PRINCIPLED":found.append(n);continue
        assert n.type!="GROUP",(mat.name,"unsupported nested surface shader")
        for sock in n.inputs:
            if sock.type=="SHADER":stack.extend(l.from_node for l in sock.links)
    assert len(found)==1,(mat.name,"expected exactly one reachable Principled",len(found))
    return found[0]
def socket_info(sock):
    val=sock.default_value
    return {"linked":sock.is_linked,"value":list(val) if hasattr(val,"__len__") else float(val),
            "sources":[l.from_node.name+":"+l.from_socket.name for l in sock.links]}
def images(mat):
    seen=set();result=set()
    def walk(nt):
        if nt is None or nt.as_pointer() in seen:return
        seen.add(nt.as_pointer())
        for n in nt.nodes:
            if n.type=="TEX_IMAGE" and n.image:result.add(n.image.name)
            if n.type=="GROUP":walk(n.node_tree)
    walk(mat.node_tree);return sorted(result)
plan={}
for name,kind in targets.items():
    o=objects[name]
    counts=[0]*len(o.material_slots)
    for p in o.data.polygons:
        assert p.material_index<len(counts)
        counts[p.material_index]+=1
    used=[i for i,count in enumerate(counts) if count and o.material_slots[i].material]
    report["material_audit"][name]={"kind":kind,"slots":[{"index":i,"name":slot.material.name if slot.material else None,
        "polygons":counts[i],"nodes":[n.type for n in slot.material.node_tree.nodes] if slot.material and slot.material.node_tree else []}
        for i,slot in enumerate(o.material_slots)]}
    save()
    if kind=="skin":
        chosen=[i for i in used if "skin" in o.material_slots[i].material.name.lower()]
        if not chosen:
            assert len(used)==1,(name,"ambiguous skin material")
            chosen=used
    else:chosen=used
    assert chosen,name
    for i in chosen:active_principled(o.material_slots[i].material)
    plan[name]=chosen
for view,f in (("dual",140),("Alex",13),("Emma",13)):render("baseline",view,f)
def scalar(nt,sock,operation,value):
    if sock.is_linked:
        link=sock.links[0];src=link.from_socket
        nt.links.remove(link)
        n=nt.nodes.new("ShaderNodeMath");n.operation=operation;n.label="Lookdev "+operation
        nt.links.new(src,n.inputs[0]);n.inputs[1].default_value=value
        nt.links.new(n.outputs[0],sock)
    else:
        old=float(sock.default_value)
        sock.default_value=max(old,value) if operation=="MAXIMUM" else old*value
def tint(nt,sock,factor):
    if sock.is_linked:
        link=sock.links[0];src=link.from_socket
        nt.links.remove(link)
        n=nt.nodes.new("ShaderNodeMixRGB");n.blend_type="MULTIPLY";n.label="Lookdev neutral skin attenuation"
        n.inputs[0].default_value=1
        nt.links.new(src,n.inputs[1]);n.inputs[2].default_value=(factor,factor,factor,1)
        nt.links.new(n.outputs[0],sock)
    else:
        c=list(sock.default_value);sock.default_value=(*[v*factor for v in c[:3]],c[3])
for name,indices in plan.items():
    o=objects[name];kind=targets[name]
    for i in indices:
        slot=o.material_slots[i];old=slot.material
        mat=old.copy();mat.name=f"{old.name}.Lookdev.{name}.{i}"
        nt=mat.node_tree;n=active_principled(mat)
        keys=("Base Color","Roughness","Specular IOR Level","Alpha","Normal","Subsurface Weight")
        before={k:socket_info(n.inputs[k]) for k in keys}
        preserved={k:before[k] for k in ("Alpha","Normal","Subsurface Weight")}
        rough=.48 if kind=="skin" else .55
        spec=.8 if kind=="skin" else .75
        if kind=="skin":tint(nt,n.inputs["Base Color"],.88)
        scalar(nt,n.inputs["Roughness"],"MAXIMUM",rough)
        scalar(nt,n.inputs["Specular IOR Level"],"MULTIPLY",spec)
        after={k:socket_info(n.inputs[k]) for k in keys}
        assert all(after[k]==v for k,v in preserved.items())
        assert images(mat)==images(old)
        slot.link="OBJECT";slot.material=mat
        assert slot.material==mat and old!=mat
        report["changes"].append({"object":name,"slot":i,"source":old.name,"candidate":mat.name,
            "roughness_floor":rough,"specular_multiplier":spec,
            "base_color_multiplier":.88 if kind=="skin" else 1.0,
            "before":before,"after":after,"textures":images(mat)})
        save()
        print("MATERIAL_CHANGE",json.dumps(report["changes"][-1]),flush=True)
for o in s.objects:
    if o.type=="MESH" and o.name in protected:assert material_slots(o)==protected[o.name],o.name
for name,o in objects.items():
    assert all(slot.material==original[name][i] for i,slot in enumerate(o.material_slots) if i not in plan[name])
assert set(x["object"] for x in report["changes"])==set(targets)
for f in frames:
    update(f);now,ex=snapshot();old,oldex=base[f]
    assert now.keys()==old.keys()
    delta=max(float(np.linalg.norm(now[k]-old[k],axis=1).max()) for k in now)
    drift=max(abs(ex[r][k]-v) for r in roles for k,v in oldex[r].items())
    row={"frame":f,"mesh_drift":delta,"expression_drift":drift}
    report["geometry_checks"].append(row);save()
    assert max(delta,drift)<1e-5,row
for view,f in (("dual",140),("Alex",13),("Emma",13)):render("material",view,f)
update(13)
assert max(abs(cam.matrix_world[i][j]-cam_matrix[i][j]) for i in range(4) for j in range(4))<1e-5
assert abs(cam.data.ortho_scale-cam_scale)<1e-5
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(out/"material-candidate.blend"))
report["limitations"]="Conservative shader-only trial; neutral skin attenuation and roughness/specular adjustment are engineering choices, not physical calibration. Existing textures, alpha, normal and subsurface inputs retained. No new pores, hair geometry, animation or production/visual acceptance. Only selected stills checked."
report["diagnostic_pass"]=True;save()
print("MATERIAL_SUMMARY",json.dumps({"changes":len(report["changes"]),"geometry_checks":report["geometry_checks"],"renders":report["renders"]}),flush=True)
