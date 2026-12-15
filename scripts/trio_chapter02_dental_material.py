"""Controlled enamel material diagnostic at measured speech poses.
No geometry edits, new scene save, or production acceptance.
"""
import bpy,json,hashlib,math
from mathutils.bvhtree import BVHTree
from pathlib import Path
import numpy as np
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
out=Path("output").resolve();out.mkdir(exist_ok=True)
def sha(p):
    with open(p,"rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def read(p):return json.loads(Path(p).read_text())
src=Path("bake/trio-independent-dental-diagnostic.blend")
bake=read("bake/report.json");t=read("story/timeline.json")
review=read("visual/report.json");audio=read("story/report.json")
assert review["diagnostic_pass"] and review["image_count"]==14 and review["source_sampled_new_oral_zero_pass"]
assert review["bake_report_sha256"]==sha("bake/report.json") and review["source_blend_sha256"]==bake["blend_sha256"]
assert review["story_id"]==bake["story_id"]==t["story_id"]==audio["story_id"]=="small_steps_trio_060_part2"
assert review["source_audio_report_sha256"]==bake["source_audio_report_sha256"]==sha("story/report.json")
assert audio["diagnostic_pass"] and audio["exact_pcm_verified"] and audio["timeline_sha256"]==bake["source_timeline_sha256"] and audio["audio_sha256"]==bake["source_audio_sha256"]
assert not any(x[k] for x in (review,bake) for k in ("ready_for_render","visual_acceptance","new_asset_accepted","original_rigidity_gate_pass","original_zero_overlap_gate_waived","original_raw_oral_zero_pass","motion_naturalness_approved","phoneme_sync_verified"))
assert bake["new_raw_oral_zero_pass"] and bake["original_oral_hash_checks"]==1439 and bake["cross_pair_checks"]==667696
images=[p[k] for p in review["pairs"] for k in ("old","new")]+[p["image"] for p in review["pip_controls"]]
assert len(images)==len({x["file"] for x in images})==14
assert all(sha(Path("visual")/x["file"])==x["sha256"] and (Path("visual")/x["file"]).stat().st_size==x["bytes"] for x in images)
assert all(p[k]["actual_render_frame"]==p["frame"] and p[k]["actual_render_camera"]==p["camera"] for p in review["pairs"] for k in ("old","new"))
assert sha(src)==sha(bpy.data.filepath)==bake["blend_sha256"]
assert bake["diagnostic_pass"] and bake["candidate_saved"] and bake["array_materialized"]
assert bake["new_asset_sampled_geometry_pass"] and bake["raw_oral_zero_pass"] and bake["sample_count"]==bake["reload_checks"]==1439
assert not any(bake[k] for k in ("ready_for_render","original_rigidity_gate_pass","original_zero_overlap_gate_waived","new_asset_accepted","visual_acceptance"))
assert sha("story/timeline.json")==bake["source_timeline_sha256"] and sha("story/dialogue.wav")==bake["source_audio_sha256"]
assert t["story_id"]=="small_steps_trio_060_part2" and t["frames"]==720 and t["fps"]==24 and len(t["shots"])==13
s=bpy.context.scene;scene=s;roles=("Alex","Emma")
old={r:bpy.data.objects[r+".story_teeth_rigid"] for r in roles}
new={r:bpy.data.objects[bake["roles"][r]["mesh_name"]] for r in roles}
assert all(o.hide_render for o in old.values()) and all(not o.hide_render for o in new.values())
report={"diagnostic_pass":False,"ready_for_render":False,"visual_acceptance":False,"new_asset_accepted":False,
 "original_rigidity_gate_pass":False,"original_zero_overlap_gate_waived":False,"source_blend_sha256":sha(src),
 "bake_report_sha256":sha("bake/report.json"),"timeline_sha256":sha("story/timeline.json"),"audio_sha256":sha("story/dialogue.wav"),
 "story_id":t["story_id"],"source_audio_report_sha256":sha("story/report.json"),"source_sampled_new_oral_zero_pass":True,"original_raw_oral_zero_pass":False,"motion_naturalness_approved":False,"phoneme_sync_verified":False,"continuous_collision_verified":False,
 "cases":[],"candidate_saved":False,"visual_report_sha256":sha("visual/report.json")}
def save():(out/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False))
save()
s.render.engine="CYCLES";s.cycles.device="CPU";s.cycles.samples=32;s.cycles.use_denoising=True
s.cycles.seed=173;s.cycles.use_animated_seed=False
s.render.resolution_x=960;s.render.resolution_y=540;s.render.resolution_percentage=100
s.render.image_settings.file_format="PNG";s.render.image_settings.color_mode="RGB";s.render.image_settings.color_depth="8"
s.render.film_transparent=False
# Keep production cameras, scene lighting, existing color management and
# animation. Only dental visibility differs between paired images.
report["render_settings"]={"width":960,"height":540,"samples":32,"seed":173,"engine":s.render.engine,"device":s.cycles.device,
 "view_transform":s.view_settings.view_transform,"look":s.view_settings.look,"exposure":s.view_settings.exposure,"gamma":s.view_settings.gamma}
def at(f):
    s.frame_set(f);bpy.context.view_layer.update()
    c=t["cues"][f-1];r=bake["samples"][2*f-2]
    assert c["frame"]==r["frame"]==f and s.camera.name==c["camera"]==r["camera"]
def points(o):
    ev=o.evaluated_get(bpy.context.evaluated_depsgraph_get());m=ev.to_mesh()
    try:
        p=np.array([tuple(ev.matrix_world@v.co) for v in m.vertices],dtype=np.float64)
        assert len(p) and np.isfinite(p).all()
        return p
    finally:ev.to_mesh_clear()
def geom(o):
    ev=o.evaluated_get(bpy.context.evaluated_depsgraph_get());m=ev.to_mesh()
    try:
        m.calc_loop_triangles()
        p=np.array([tuple(ev.matrix_world@v.co) for v in m.vertices],dtype=np.float64)
        f=np.array([tuple(x.vertices) for x in m.loop_triangles],dtype=np.int64)
        return hashlib.sha256(p.tobytes()+f.tobytes()).hexdigest()
    finally:ev.to_mesh_clear()
protected=sorted(o.name for o in s.objects if o.type=="MESH" and not o.hide_render and o not in new.values() and not o.name.startswith("Robot.Mouth."))
def signature():
    ns=set(protected)|{o.name for o in s.objects if o.type=="MESH" and o.name.startswith("Robot.Mouth.") and not o.hide_render}
    meshes={n:(geom(bpy.data.objects[n]),bool(bpy.data.objects[n].hide_render)) for n in sorted(ns)}
    camera={o.name:(tuple(tuple(row) for row in o.matrix_world),o.data.type,float(o.data.ortho_scale),float(o.data.shift_x),float(o.data.shift_y),float(o.data.clip_start),float(o.data.clip_end)) for o in s.objects if o.type=="CAMERA"}
    lights={o.name:(tuple(tuple(row) for row in o.matrix_world),o.data.type,float(o.data.energy),tuple(o.data.color),bool(o.hide_render)) for o in s.objects if o.type=="LIGHT"}
    return {"meshes":meshes,"camera":camera,"lights":lights}
def visibility(mode):
    assert mode in ("old","new")
    for r in roles:
        old[r].hide_render=mode!="old";old[r].hide_set(mode!="old")
        new[r].hide_render=mode!="new";new[r].hide_set(mode!="new")
    bpy.context.view_layer.update()
    actual={o.name for o in s.objects if o.type=="MESH" and not o.hide_render}
    expected=set(protected)|{o.name for o in s.objects if o.type=="MESH" and o.name.startswith("Robot.Mouth.") and not o.hide_render}|{o.name for o in (old if mode=="old" else new).values()}
    assert actual==expected,(mode,actual-expected,expected-actual)
def bounds(role):
    # Blender's image pixels are bottom-up; ROI coordinates use that convention.
    p=np.concatenate([points(o) for o in (old[role],new[role],bpy.data.objects[role+".story_tongue"])])
    q=np.array([tuple(world_to_camera_view(s,s.camera,Vector(v))) for v in p])
    assert np.isfinite(q).all() and (q[:,2]>0).all()
    x0=max(0,int(math.floor(q[:,0].min()*960))-12);x1=min(960,int(math.ceil(q[:,0].max()*960))+12)
    y0=max(0,int(math.floor(q[:,1].min()*540))-12);y1=min(540,int(math.ceil(q[:,1].max()*540))+12)
    assert x1>x0 and y1>y0
    return [x0,y0,x1,y1]
def render(f,mode,label):
    visibility(mode)
    path=out/f"{label}-{mode}.png";s.render.filepath=str(path)
    events=[]
    def pre(scene,*args):events.append((scene.frame_current,scene.camera.name))
    bpy.app.handlers.render_pre.append(pre)
    try:bpy.ops.render.render(write_still=True)
    finally:bpy.app.handlers.render_pre.remove(pre)
    assert events==[(f,t["cues"][f-1]["camera"])]
    assert path.is_file() and path.stat().st_size>0
    im=bpy.data.images.load(str(path),check_existing=False)
    try:
        assert tuple(im.size)==(960,540)
        pixels=np.empty(960*540*4,dtype=np.float32);im.pixels.foreach_get(pixels)
        pixels=pixels.reshape(540,960,4)[:,:,:3].copy()
        assert np.isfinite(pixels).all() and float(pixels.std())>0.005
    finally:bpy.data.images.remove(im)
    return {"file":path.name,"sha256":sha(path),"bytes":path.stat().st_size,"actual_render_frame":events[0][0],"actual_render_camera":events[0][1]},pixels

def geo(ob):
    ev=ob.evaluated_get(bpy.context.evaluated_depsgraph_get());m=ev.to_mesh()
    try:
        m.calc_loop_triangles()
        p=np.array([tuple(ev.matrix_world@v.co) for v in m.vertices],dtype=np.float64)
        tri=np.array([tuple(t.vertices) for t in m.loop_triangles],dtype=np.int64)
        assert len(p) and len(tri) and np.isfinite(p).all()
        return p,tri
    finally:ev.to_mesh_clear()
def components(mesh):
    adj=[[] for _ in mesh.vertices]
    for e in mesh.edges:
        a,b=e.vertices;adj[a].append(b);adj[b].append(a)
    seen=set();groups=[]
    for i in range(len(adj)):
        if i in seen:continue
        seen.add(i);stack=[i];g=[]
        while stack:
            a=stack.pop();g.append(a)
            for b in adj[a]:
                if b not in seen:seen.add(b);stack.append(b)
        groups.append(np.array(sorted(g),dtype=np.int64))
    return groups
def bvh(p,t):return BVHTree.FromPolygons([Vector(v) for v in p],t.tolist(),all_triangles=True,epsilon=0)
def tree(p,t):
    return (p.min(0),p.max(0),bvh(p,t))
def count(a,b):
    if np.any(a[1]<b[0]) or np.any(b[1]<a[0]):return 0
    return len(a[2].overlap(b[2]))


def ray_grid(cam,p):
    assert cam.data.type=="ORTHO" and abs(cam.data.shift_x)<1e-12 and abs(cam.data.shift_y)<1e-12
    assert (scene.render.resolution_x,scene.render.resolution_y,scene.render.resolution_percentage)==(960,540,100)
    b=np.array([tuple(cam.matrix_world.to_3x3().col[i].normalized()) for i in range(3)])
    c=np.array(cam.matrix_world.translation);w=float(cam.data.ortho_scale)
    q=(p-c)@b.T
    xy=np.column_stack((.5+q[:,0]/w,.5+q[:,1]/(w*9/16)))
    ref=world_to_camera_view(scene,cam,Vector(p[0]))
    assert abs(ref.x-xy[0,0])<1e-5 and abs(ref.y-xy[0,1])<1e-5
    assert (q[:,2]<-cam.data.clip_start).all() and (q[:,2]>-cam.data.clip_end).all()
    lo=np.maximum(0,np.floor(xy.min(0)*[960,540]).astype(int)-8);hi=np.minimum([960,540],np.ceil(xy.max(0)*[960,540]).astype(int)+8)
    assert np.all(hi>lo)
    origins=[Vector(c+b[0]*((x+.5)/960-.5)*w+b[1]*((y+.5)/540-.5)*w*9/16-b[2]*cam.data.clip_start)
             for y in range(lo[1],hi[1]) for x in range(lo[0],hi[0])]
    return origins,Vector(-b[2]),[int(x) for x in np.r_[lo,hi]]
def ray_distance(tree_,o,d):
    _,_,idx,dist=tree_.ray_cast(o,d)
    return (math.inf,None) if idx is None else (float(dist),int(idx))

# The baked replacement was assigned the source tooth material despite its
# different topology and lack of authored UVs. Record that material's shader
# graph/UV inventory, then try two explicit neutral nonemissive enamel shaders.
def material_info(m):
    data={"name":m.name,"use_nodes":bool(m.use_nodes),"diffuse_color":list(m.diffuse_color)}
    if m.use_nodes:
        data["nodes"]=[{"name":n.name,"type":n.type} for n in m.node_tree.nodes]
        data["links"]=[{"from":l.from_node.name+"."+l.from_socket.name,"to":l.to_node.name+"."+l.to_socket.name} for l in m.node_tree.links]
        data["principled"]=[]
        for n in m.node_tree.nodes:
            if n.type=="BSDF_PRINCIPLED":
                row={}
                for name in ("Base Color","Metallic","Roughness","IOR","Alpha","Transmission Weight","Subsurface Weight","Emission Color","Emission Strength"):
                    a=n.inputs.get(name)
                    if a:
                        value=a.default_value
                        row[name]={"linked":bool(a.is_linked),"default":float(value) if isinstance(value,(int,float)) else list(value)}
                data["principled"].append(row)
    return data
saved_slots={r:list(new[r].data.materials) for r in roles}
saved_indices={r:[p.material_index for p in new[r].data.polygons] for r in roles}
assert all(len(saved_slots[r]) and all(m is not None for m in saved_slots[r]) for r in roles)
labels={}
for r in roles:
    gg=components(new[r].data);assert len(gg)==34 and [len(x) for x in gg[-2:]]==[194,194]
    labels[r]=np.full(len(new[r].data.vertices),-1,dtype=int)
    for i,ids in enumerate(gg):labels[r][ids]=i
    assert all(len({labels[r][j] for j in p.vertices})==1 for p in new[r].data.polygons)
report["source_materials"]={r:{"new_uv_layers":[x.name for x in new[r].data.uv_layers],"old_uv_layers":[x.name for x in old[r].data.uv_layers],
    "new_materials":[material_info(m) for m in saved_slots[r]],"old_materials":[material_info(m) for m in old[r].data.materials if m]} for r in roles}
report["lighting"]=[{"name":o.name,"type":o.data.type,"energy":float(o.data.energy),"color":list(o.data.color)} for o in s.objects if o.type=="LIGHT" and not o.hide_render]
params={"ivory":{"color":[.72,.64,.49,1.],"roughness":.34},"light_enamel":{"color":[.90,.84,.72,1.],"roughness":.42}}
def make_material(name,color,rough):
    m=bpy.data.materials.new("Diagnostic."+name);m.use_nodes=True;m.diffuse_color=color
    n=m.node_tree.nodes.get("Principled BSDF");assert n is not None
    n.inputs["Base Color"].default_value=color;n.inputs["Metallic"].default_value=0
    n.inputs["Roughness"].default_value=rough;n.inputs["IOR"].default_value=1.46
    n.inputs["Alpha"].default_value=1;n.inputs["Transmission Weight"].default_value=0
    n.inputs["Subsurface Weight"].default_value=0;n.inputs["Emission Strength"].default_value=0
    return m
enamel={k:make_material(k,v["color"],v["roughness"]) for k,v in params.items()}
support=make_material("support",(.29,.085,.075,1.),.55)
report["material_trials"]={**params,"support":{"color":[.29,.085,.075,1.],"roughness":.55},"emission_strength":0.,"ior":1.46}
def assign(mode):
    for r in roles:
        m=new[r].data
        m.materials.clear()
        if mode=="baseline":
            for mat in saved_slots[r]:m.materials.append(mat)
            for p,i in zip(m.polygons,saved_indices[r]):p.material_index=i
        else:
            m.materials.append(enamel[mode]);m.materials.append(support)
            for p in m.polygons:p.material_index=int(labels[r][p.vertices[0]]>=32)
    bpy.context.view_layer.update()
def masks(r,f):
    # Fresh pixel-center ray mask for chapter two; no inherited counts.
    for o in old.values():o.hide_set(False)
    bpy.context.view_layer.update()
    p,tt=geo(new[r]);q,ot=geo(old[r]);og=components(old[r].data)
    assert [len(x) for x in og]==[1852]+[63]*32
    ol=np.full(len(q),-1,dtype=int)
    for i,ids in enumerate(og):ol[ids]=i
    origins,d,roi=ray_grid(s.camera,np.concatenate([q,p]))
    # Subject-only occlusion proxy; not a render coverage mask.
    occluders=[tree(*geo(bpy.data.objects[n]))[2] for n in (r,r+".story_tongue")]
    for o in s.objects:
        if o.type!="MESH" or o.hide_render or o in new.values() or o.name in (r,r+".story_tongue"):continue
        if o.name.startswith(r):occluders.append(tree(*geo(o))[2])
    depths=[min(ray_distance(a,o,d)[0] for a in occluders) for o in origins]
    x0,y0,x1,y1=roi;result={}
    for name,tr,mm in (("old",bvh(q,ot),ol[ot[:,0]]>0),("new",bvh(p,tt),labels[r][tt[:,0]]<32)):
        crown=np.zeros((540,960),dtype=bool);support_mask=crown.copy()
        for j,(o,depth) in enumerate(zip(origins,depths)):
            dist,i=ray_distance(tr,o,d)
            if i is not None and dist+1e-7<depth:
                target=crown if mm[i] else support_mask
                target[y0+j//(x1-x0),x0+j%(x1-x0)]=True
        result[name]=(crown,support_mask)
    visibility("new")
    return result,roi
def luminance(px,mask):
    n=int(mask.sum())
    if not n:return {"pixels":0,"mean":None,"median":None,"p90":None}
    values=px[mask]@np.array([.2126,.7152,.0722])
    return {"pixels":n,"mean":float(values.mean()),"median":float(np.median(values)),"p90":float(np.percentile(values,90))}
# Largest observed defect, actual jaw peaks for both people, and the two
# measured low-opening controls; no new shot or pose is authored.
cases=[(p["role"],p["frame"]) for p in review["pairs"] if p["role"] is not None]
assert cases==[("Alex",25),("Emma",151),("Alex",391),("Emma",507)]
def read_pixels(path):
    im=bpy.data.images.load(str(path),check_existing=False)
    try:
        assert tuple(im.size)==(960,540)
        px=np.empty(960*540*4,dtype=np.float32);im.pixels.foreach_get(px)
        return px.reshape(540,960,4)[:,:,:3].copy()
    finally:bpy.data.images.remove(im)
for r,f in cases:
    at(f);assert s.camera.name=="Layout."+r+"Solo"
    assign("baseline");visibility("new")
    before=signature()
    dental_before={q:geom(new[q]) for q in roles}
    mm,roi=masks(r,f);assert signature()==before
    row={"role":r,"frame":f,"camera":s.camera.name,"roi_bottom_up_xyxy":roi,
         "ray_counts":{n:{"crown":int(c.sum()),"support":int(u.sum())} for n,(c,u) in mm.items()},"images":{}}
    ref=next(p for p in review["pairs"] if p["frame"]==f)
    for mode in ("old","baseline","ivory","light_enamel"):
        assign("baseline" if mode in ("old","baseline") else mode)
        # Before hiding either version, verify its evaluated vertex/topology hash.
        visibility("new");assert {q:geom(new[q]) for q in roles}==dental_before
        image,px=render(f,"old" if mode=="old" else "new",f"{r}-{f:03d}-{mode}")
        assert signature()==before and s.camera.name==row["camera"]
        if mode in ("old","baseline"):
            prior=ref["old" if mode=="old" else "new"]
            prior_px=read_pixels(Path("visual")/prior["file"])
            error=float(np.abs(prior_px-px).mean());assert error<.002,(r,f,mode,error)
            image["prior_visual_mean_abs_rgb_error"]=error
        own=mm["old" if mode=="old" else "new"]
        row["images"][mode]={**image,"own_visible_crown_luminance":luminance(px,own[0]),
            "own_visible_support_luminance":luminance(px,own[1]),"new_visible_crown_luminance":luminance(px,mm["new"][0]),
            "old_visible_dental_luminance":luminance(px,mm["old"][0]|mm["old"][1]),
            "shared_visible_dental_luminance":luminance(px,mm["new"][0]&(mm["old"][0]|mm["old"][1]))}
    report["cases"].append(row);save();print("TRIO_DENTAL_MATERIAL_CASE",r,f,flush=True)
assign("baseline");visibility("new")
assert all(list(new[r].data.materials)==saved_slots[r] and [p.material_index for p in new[r].data.polygons]==saved_indices[r] for r in roles)
assert sha(src)==report["source_blend_sha256"] and sha("bake/report.json")==report["bake_report_sha256"] and sha("visual/report.json")==report["visual_report_sha256"] and sha("story/report.json")==report["source_audio_report_sha256"] and sha("story/timeline.json")==report["timeline_sha256"] and sha("story/dialogue.wav")==report["audio_sha256"]
assert len(report["cases"])==4 and len(list(out.glob("*.png")))==16
report["baseline_reproduction_checks"]=8
report["material_comparison_summary"]={mode:{"measured_cases":sum(x["images"][mode]["new_visible_crown_luminance"]["pixels"]>0 for x in report["cases"]),"brighter_cases":sum(x["images"][mode]["new_visible_crown_luminance"]["mean"] is not None and x["images"][mode]["new_visible_crown_luminance"]["mean"]>x["images"]["baseline"]["new_visible_crown_luminance"]["mean"] for x in report["cases"])} for mode in ("ivory","light_enamel")}
report.update({"diagnostic_pass":True,"image_count":16,"geometry_unchanged_at_review_frames":True,
 "limitations":"Four measured chapter-two speech poses, original old dental image plus three new-material variants. Original lighting/camera/exposure fixed; only material assignment or diagnostic old/new visibility differs. Fresh chapter-two pixel-center ray masks estimate visibility, rendered pixel RGB is not calibrated physical luminance, subject-only occluders and antialiasing/shadows can affect estimates. Material trials are opaque nonemissive engineering choices, not visual approval. No new asset saved, no production rendering or old rigidity waiver. Geometry checks at these frames supplement the unchanged round-41 full sample geometry, not a new full regression."})
save()
print("TRIO_DENTAL_MATERIAL_RESULT",json.dumps(report),flush=True)
