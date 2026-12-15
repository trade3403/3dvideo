"""Camera-only stage floor diagnostic on the frozen ivory animation.
Conservative all-sample framing plus matched visual stills. No scene saved.
"""
import bpy,json,hashlib,math,itertools
from mathutils import Matrix,Vector
from mathutils.bvhtree import BVHTree
from pathlib import Path
import numpy as np
out=Path("output").resolve();out.mkdir(exist_ok=True)
bounds_cache={}
def sha(p):
    with open(p,"rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def read(p):return json.loads(Path(p).read_text())
source=Path("ivory/trio-ivory-dental-diagnostic.blend")
ivory=read("ivory/report.json")
bake=read("bake/report.json")
t=read("story/timeline.json")
audio=read("story/report.json");visual=read("visual/report.json")
assert ivory["story_id"]==bake["story_id"]==t["story_id"]==audio["story_id"]==visual["story_id"]=="small_steps_trio_060_part2"
assert visual["diagnostic_pass"] and visual["image_count"]==14 and visual["source_sampled_new_oral_zero_pass"]
assert sha("visual/report.json")==ivory["visual_report_sha256"] and visual["bake_report_sha256"]==sha("bake/report.json")
assert audio["diagnostic_pass"] and audio["exact_pcm_verified"] and sha("story/report.json")==ivory["source_audio_report_sha256"]==bake["source_audio_report_sha256"]
assert audio["timeline_sha256"]==ivory["timeline_sha256"] and audio["audio_sha256"]==ivory["audio_sha256"]
assert not any(d[k] for d in (ivory,bake,visual) for k in ("ready_for_render","visual_acceptance","new_asset_accepted","original_rigidity_gate_pass","original_zero_overlap_gate_waived","original_raw_oral_zero_pass","motion_naturalness_approved","phoneme_sync_verified","continuous_collision_verified"))
assert ivory["image_count"]==5 and ivory["reference_render_checks"]==4
assert all(sha(Path("ivory")/x["image"]["file"])==x["image"]["sha256"] and (Path("ivory")/x["image"]["file"]).stat().st_size==x["image"]["bytes"] for x in ivory["cases"])
assert all(x["reference_comparison"]["mean_absolute_rgb_difference"]<.002 and x["reference_comparison"]["crown_luminance_difference"]<.03 for x in ivory["cases"] if "reference_comparison" in x)
assert sha(source)==sha(bpy.data.filepath)==ivory["blend_sha256"]
assert ivory["diagnostic_pass"] and ivory["candidate_saved"] and ivory["selected_material"]=="ivory"
assert ivory["sample_count"]==ivory["reload_checks"]==ivory["exact_geometry_state_matches"]==ivory["exact_reloaded_state_matches"]==1439
assert ivory["inherited_sampled_geometry_pass"] and ivory["inherited_raw_oral_zero_pass"]
assert not any(ivory[k] for k in ("ready_for_render","visual_acceptance","new_asset_accepted","original_rigidity_gate_pass","original_zero_overlap_gate_waived"))
assert sha("bake/report.json")==ivory["bake_report_sha256"]
assert bake["diagnostic_pass"] and bake["raw_oral_zero_pass"] and bake["new_asset_sampled_geometry_pass"] and bake["sample_count"]==1439
assert sha("story/timeline.json")==ivory["timeline_sha256"]==bake["source_timeline_sha256"]
assert sha("story/dialogue.wav")==ivory["audio_sha256"]==bake["source_audio_sha256"]
assert t["story_id"]=="small_steps_trio_060_part2" and t["fps"]==24 and t["frames"]==720 and t["sample_rate"]==24000
s=bpy.context.scene;roles=("Alex","Emma")
old={r:bpy.data.objects[r+".story_teeth_rigid"] for r in roles}
new={r:bpy.data.objects[bake["roles"][r]["mesh_name"]] for r in roles}
assert all(o.hide_render for o in old.values()) and all(not o.hide_render for o in new.values())
def geom(o):
    ev=o.evaluated_get(bpy.context.evaluated_depsgraph_get());m=ev.to_mesh()
    try:
        m.calc_loop_triangles()
        p=np.array([tuple(ev.matrix_world@v.co) for v in m.vertices],dtype=np.float64)
        f=np.array([tuple(x.vertices) for x in m.loop_triangles],dtype=np.int64)
        bounds_cache[o.name]=(p.min(0),p.max(0))
        return hashlib.sha256(p.tobytes()+f.tobytes()).hexdigest()
    finally:ev.to_mesh_clear()

camera_names=("Layout.TrioWide","Layout.AlexSolo","Layout.EmmaSolo","Layout.PipSolo")
mesh_names=sorted(o.name for o in s.objects if o.type=="MESH" and (not o.hide_render or o.name.startswith("Robot.") or o in old.values()))
assert len(mesh_names)==47,(len(mesh_names),mesh_names)
light_names=sorted(o.name for o in s.objects if o.type=="LIGHT")
assert light_names
def mat_slots(o):
    return [m.name if m else None for m in o.data.materials]
def matrix(o):
    return np.array(o.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world).tolist()
def full_state(tick):
    f,h=divmod(tick,2);s.frame_set(f,subframe=.5*h);bpy.context.view_layer.update()
    expected=bake["samples"][tick-2]
    assert expected["frame"]==tick/2 and s.camera.name==expected["camera"]==t["cues"][f-1]["camera"]
    meshes={}
    for n in mesh_names:
        o=bpy.data.objects[n]
        # Source teeth are hidden backups. Their unchanged data and transform
        # are checked; render-visible geometry and all robot meshes use the
        # actual evaluated coordinates. Hidden backups remain render-hidden.
        if n in {x.name for x in old.values()}:
            assert o.hide_render
        row={"hash":geom(o),"matrix":matrix(o),"hide_render":bool(o.hide_render),"hide_view":bool(o.hide_get())}
        if n not in {x.name for x in new.values()}:
            row["materials"]=mat_slots(o)
            row["face_material_hash"]=hashlib.sha256(np.array([p.material_index for p in o.data.polygons],dtype=np.int32).tobytes()).hexdigest()
        meshes[n]=row
    cameras={n:{"matrix":matrix(bpy.data.objects[n]),"type":bpy.data.objects[n].data.type,
        "ortho_scale":float(bpy.data.objects[n].data.ortho_scale),"shift":[float(bpy.data.objects[n].data.shift_x),float(bpy.data.objects[n].data.shift_y)],
        "clip":[float(bpy.data.objects[n].data.clip_start),float(bpy.data.objects[n].data.clip_end)]} for n in camera_names}
    lights={n:{"matrix":matrix(bpy.data.objects[n]),"energy":float(bpy.data.objects[n].data.energy),"color":list(bpy.data.objects[n].data.color),
        "type":bpy.data.objects[n].data.type,"hide_render":bool(bpy.data.objects[n].hide_render)} for n in light_names}
    visible_names=sorted(o.name for o in s.objects if o.type=="MESH" and not o.hide_render)
    assert len(visible_names)==43 and [n for n in visible_names if n.startswith("Robot.Mouth.")]==["Robot.Mouth."+t["cues"][f-1]["robot_state"]]
    return {"meshes":meshes,"cameras":cameras,"lights":lights,"visible":visible_names,"camera":s.camera.name}
def state_hash(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()

def material_signature():
    result={}
    for r in roles:
        o=new[r];assert [m.name for m in o.data.materials]==["Diagnostic.ivory","Diagnostic.support"]
        row=[]
        for m,expected in zip(o.data.materials,ivory["candidate_materials"][r]["materials"]):
            n=next(n for n in m.node_tree.nodes if n.type=="BSDF_PRINCIPLED")
            for name,ref in expected["principled"][0].items():
                v=n.inputs[name];assert v.is_linked==ref["linked"]
                assert np.allclose(np.array(v.default_value),np.array(ref["default"]),rtol=0,atol=1e-6)
            row.append(m.name)
        crown=sum(p.material_index==0 for p in o.data.polygons);support=sum(p.material_index==1 for p in o.data.polygons)
        assert crown==ivory["candidate_materials"][r]["crown_faces"]==3224 and support==ivory["candidate_materials"][r]["support_faces"]==768
        result[r]={"slots":row,"face_material_hash":hashlib.sha256(np.array([p.material_index for p in o.data.polygons],dtype=np.int32).tobytes()).hexdigest()}
    return result
material_before=material_signature()

targets=("Layout.TrioWide","Layout.PipSolo")
cams={n:bpy.data.objects[n] for n in camera_names}
original={n:(o.matrix_world.copy(),float(o.data.ortho_scale)) for n,o in cams.items()}
assert all(cams[n].data.type=="ORTHO" and abs(cams[n].data.shift_x)<1e-12 and abs(cams[n].data.shift_y)<1e-12 for n in targets)
report={"diagnostic_pass":False,"candidate_saved":False,"ready_for_render":False,"visual_acceptance":False,"new_asset_accepted":False,
 "original_rigidity_gate_pass":False,"original_zero_overlap_gate_waived":False,"source_blend_sha256":sha(source),
 "ivory_report_sha256":sha("ivory/report.json"),"visual_report_sha256":sha("visual/report.json"),"bake_report_sha256":sha("bake/report.json"),"source_audio_report_sha256":sha("story/report.json"),"story_id":t["story_id"],
 "original_raw_oral_zero_pass":False,"motion_naturalness_approved":False,"phoneme_sync_verified":False,"continuous_collision_verified":False,"inherited_sampled_geometry_pass":True,"inherited_raw_oral_zero_pass":True,
 "timeline_sha256":sha("story/timeline.json"),"audio_sha256":sha("story/dialogue.wav"),"cameras":{},"samples":[],"images":[]}
def save():(out/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False))
save()
def corners(lo,hi):
    return np.array(list(itertools.product(*zip(lo,hi))),dtype=float)
def boxes(state):
    vis=state["visible"]
    human=[bounds_cache[n] for n in vis if n.startswith(roles)]
    robot=[bounds_cache[n] for n in vis if n.startswith("Robot.")]
    assert len(human)==16 and len(robot)==25
    def group(rows):return np.concatenate([corners(lo,hi) for lo,hi in rows])
    return group(human),group(robot)
def protected(state):
    state=dict(state);state["cameras"]={n:v for n,v in state["cameras"].items() if n not in targets}
    return state_hash(state)
baseline=[];all_boxes=[]
for tick in range(2,1441):
    state=full_state(tick)
    assert state_hash(state)==ivory["samples"][tick-2]["scene_hash"],(tick,"frozen drift")
    baseline.append(protected(state));all_boxes.append(boxes(state))
    if tick%240==0:print("TRIO_CAMERA_BASELINE",tick/2,flush=True)
assert len(baseline)==1439
human=np.concatenate([h for h,r in all_boxes]);robot=np.concatenate([r for h,r in all_boxes])
union=np.concatenate([human,robot])
s.frame_set(1);bpy.context.view_layer.update()
def env_tree(n):
    o=bpy.data.objects[n].evaluated_get(bpy.context.evaluated_depsgraph_get());m=o.to_mesh()
    try:
        m.calc_loop_triangles()
        return BVHTree.FromPolygons([o.matrix_world@v.co for v in m.vertices],[tuple(f.vertices) for f in m.loop_triangles],all_triangles=True,epsilon=0)
    finally:o.to_mesh_clear()
env={n:env_tree(n) for n in ("Trio.StudioFloor","Trio.StudioBackdrop")}
def config(cam):
    return {"matrix":np.array(cam.matrix_world).tolist(),"ortho_scale":float(cam.data.ortho_scale)}
def apply(n,c):
    cam=cams[n];cam.matrix_world=Matrix(c["matrix"]);cam.data.ortho_scale=c["ortho_scale"];bpy.context.view_layer.update()
def project(p,c):
    M=np.array(c["matrix"]);q=(p-M[:3,3])@M[:3,:3];w=c["ortho_scale"]
    return np.column_stack((.5+q[:,0]/w,.5+q[:,1]/(w*9/16),-q[:,2]))
def fit(n,p,angle):
    M=np.array(original[n][0]);R,U,B=M[:3,0],M[:3,1],M[:3,2]
    assert np.allclose(M[:3,:3].T@M[:3,:3],np.eye(3),atol=1e-6)
    a=math.radians(angle);u=math.cos(a)*U-math.sin(a)*B;b=math.cos(a)*B+math.sin(a)*U
    basis=np.column_stack((R,u,b));q=p@basis;lo=q.min(0);hi=q.max(0)
    # Preserve a conservative 9% safe area and original camera-to-nearest
    # actor clearance. No zoom/crop below full actor extents.
    w=max((hi[0]-lo[0])/.82,(hi[1]-lo[1])*16/9/.82)
    distance=float(M[:3,3]@B-(p@B).max());assert distance>0
    mid=(lo+hi)/2;mid[2]=hi[2]+distance
    X=np.eye(4);X[:3,:3]=basis;X[:3,3]=basis@mid
    return {"matrix":X.tolist(),"ortho_scale":float(w)}
def floor_rays(n,c):
    M=np.array(c["matrix"]);w=c["ortho_scale"];cam=cams[n]
    counts={"floor_top":0,"floor_other":0,"backdrop":0,"miss":0}
    for y,x in itertools.product((.01,.03,.05,.07,.09),np.linspace(.025,.975,39)):
        o=Vector(M[:3,3]+M[:3,0]*(x-.5)*w+M[:3,1]*(y-.5)*w*9/16-M[:3,2]*cam.data.clip_start)
        d=Vector(-M[:3,2]);hits=[]
        for name,tree in env.items():
            _,normal,idx,dist=tree.ray_cast(o,d,cam.data.clip_end-cam.data.clip_start)
            if idx is not None:hits.append((dist,name,normal))
        if not hits:counts["miss"]+=1
        else:
            _,name,normal=min(hits,key=lambda x:x[0])
            counts["backdrop" if name.endswith("Backdrop") else "floor_top" if normal.z>.9 else "floor_other"]+=1
    assert sum(counts.values())==195
    return counts
def gate(n,c,h,r):
    p=np.concatenate([h,r]) if n==targets[0] else r
    q=project(p,c);cam=cams[n]
    margin=float(min(q[:,:2].min(),1-q[:,:2].max()))
    clip=bool((q[:,2]>cam.data.clip_start).all() and (q[:,2]<cam.data.clip_end).all())
    human_x=None if n==targets[0] else float(project(h,c)[:,0].max())
    return {"margin":margin,"clip_pass":clip,"human_max_x":human_x,"pass":bool(margin>.035 and clip and (human_x is None or human_x<-.01))}
selected={}
for n in targets:
    cam=cams[n];base=config(cam);p=union if n==targets[0] else robot
    trials=[]
    for a in (0,4,8,12):
        c=base if a==0 else fit(n,p,a)
        g=gate(n,c,human,robot);r=floor_rays(n,c)
        trials.append({"angle_delta_degrees":a,"camera":c,"conservative_union_gate":g,"bottom_ray_counts":r})
    # First prefer a clean top-facing floor at the bottom of the picture,
    # then the smallest pitch. No choice if geometry proxy is not improved.
    eligible=[x for x in trials[1:] if x["conservative_union_gate"]["pass"] and x["bottom_ray_counts"]["floor_top"]>=185 and x["bottom_ray_counts"]["floor_top"]>trials[0]["bottom_ray_counts"]["floor_top"]]
    selected[n]=eligible[0] if eligible else None
    report["cameras"][n]={"trials":trials,"selected_angle":None if selected[n] is None else selected[n]["angle_delta_degrees"]}
    if selected[n]:apply(n,selected[n]["camera"])
    save()
# Test selected view(s) on conservative per-mesh AABB corners at every
# original sample; every unaffected mesh, light and human camera hash
# must stay unchanged. Old human closeup gates inherited exactly.
for tick in range(2,1441):
    state=full_state(tick);assert protected(state)==baseline[tick-2],(tick,"non-target drift")
    row={"frame":tick/2,"camera":s.camera.name,"protected_hash":baseline[tick-2],"selected_camera_gates":{}}
    h,r=boxes(state)
    for n,x in selected.items():
        if x is None:continue
        c=config(cams[n])
        assert np.allclose(c["matrix"],x["camera"]["matrix"],rtol=0,atol=1e-5) and abs(c["ortho_scale"]-x["camera"]["ortho_scale"])<1e-5
        g=gate(n,c,h,r);assert g["pass"],(tick,n,g)
        row["selected_camera_gates"][n]=g
    report["samples"].append(row)
    if tick%240==0:save();print("TRIO_CAMERA_GATE",tick/2,flush=True)
assert material_signature()==material_before
def configure_render():
    s.render.engine="CYCLES";s.cycles.device="CPU";s.cycles.samples=32;s.cycles.use_denoising=True
    s.cycles.seed=173;s.cycles.use_animated_seed=False
    s.render.resolution_x=960;s.render.resolution_y=540;s.render.resolution_percentage=100
    s.render.image_settings.file_format="PNG";s.render.image_settings.color_mode="RGB";s.render.image_settings.color_depth="8";s.render.film_transparent=False
def reopen_frozen():
    # Assigning matrix_world decomposes into transform channels and can
    # round the original values. Reload immutable source instead of
    # attempting a floating-point matrix round trip.
    global s,old,new,cams
    assert sha(source)==report["source_blend_sha256"]
    bpy.ops.wm.open_mainfile(filepath=str(source.resolve()))
    s=bpy.context.scene
    old={r:bpy.data.objects[r+".story_teeth_rigid"] for r in roles}
    new={r:bpy.data.objects[bake["roles"][r]["mesh_name"]] for r in roles}
    cams={n:bpy.data.objects[n] for n in camera_names}
    assert material_signature()==material_before
    assert state_hash(full_state(2))==ivory["samples"][0]["scene_hash"]
reopen_frozen()
configure_render()
def still(f,n,mode):
    state=full_state(2*f);assert protected(state)==baseline[2*f-2] and s.camera.name==n
    path=out/f"{n.split('.')[-1]}-{f:03d}-{mode}.png";s.render.filepath=str(path)
    events=[]
    def pre(scene,*args):events.append((scene.frame_current,scene.camera.name))
    bpy.app.handlers.render_pre.append(pre)
    try:bpy.ops.render.render(write_still=True)
    finally:bpy.app.handlers.render_pre.remove(pre)
    assert events==[(f,n)]
    im=bpy.data.images.load(str(path),check_existing=False)
    try:
        assert tuple(im.size)==(960,540);px=np.empty(960*540*4,dtype=np.float32);im.pixels.foreach_get(px)
        lum=px.reshape(540,960,4)[:,:,:3]@np.array([.2126,.7152,.0722])
        assert np.isfinite(lum).all() and lum.std()>.005
        # Fixed bottom strips are an objective dark-band proxy, not a gate.
        info={"file":path.name,"sha256":sha(path),"bytes":path.stat().st_size,"bottom_5pct_luma":float(lum[:27].mean()),
            "next_5pct_luma":float(lum[27:54].mean()),"bottom_dark_fraction_lt_0_15":float((lum[:54]<.15).mean()),"actual_render_frame":events[0][0],"actual_render_camera":events[0][1]}
    finally:bpy.data.images.remove(im)
    assert protected(full_state(2*f))==baseline[2*f-2]
    return info
review_cases=[(n,f) for n,fs in ((targets[0],(1,720)),(targets[1],(262,640))) if selected[n] is not None for f in fs]
# All originals are rendered directly from the reopened untouched source.
# Match the entire original hash, not merely the protected subset.
for n,f in review_cases:
    assert state_hash(full_state(2*f))==ivory["samples"][2*f-2]["scene_hash"]
    a=still(f,n,"original")
    assert state_hash(full_state(2*f))==ivory["samples"][2*f-2]["scene_hash"]
    row={"frame":f,"camera":n,"original":a,"original_frozen_state_match":True}
    if f==1:
        ref=next(x["image"] for x in ivory["cases"] if x["frame"]==1)
        def pixels(path):
            im=bpy.data.images.load(str(path),check_existing=False)
            try:
                assert tuple(im.size)==(960,540)
                px=np.empty(960*540*4,dtype=np.float32);im.pixels.foreach_get(px)
                return px.reshape(540,960,4)[:,:,:3].copy()
            finally:bpy.data.images.remove(im)
        err=float(np.abs(pixels(out/a["file"])-pixels(Path("ivory")/ref["file"])).mean())
        assert err<.002,(f,err)
        row["ivory_source_render_mean_abs_rgb_error"]=err
    report["images"].append(row)
    save()
for n,x in selected.items():
    if x is not None:apply(n,x["camera"])
for row in report["images"]:
    n,f=row["camera"],row["frame"];state=full_state(2*f)
    assert protected(state)==baseline[2*f-2]
    c=config(cams[n]);x=selected[n]
    assert np.allclose(c["matrix"],x["camera"]["matrix"],rtol=0,atol=1e-5) and abs(c["ortho_scale"]-x["camera"]["ortho_scale"])<1e-5
    assert gate(n,c,*boxes(state))["pass"]
    row["pitched"]=still(f,n,"pitched")
    save()
# No save to disk: reopen the original and compare all exact sample hashes.
reopen_frozen()
restored=0
for tick in range(2,1441):
    assert state_hash(full_state(tick))==ivory["samples"][tick-2]["scene_hash"],(tick,"reopened frozen state mismatch")
    restored+=1
    if tick%240==0:print("TRIO_CAMERA_SOURCE_REOPEN",tick/2,flush=True)
assert restored==1439 and material_signature()==material_before
report["source_reopen_exact_state_matches"]=restored
report["original_frozen_render_checks"]=len(review_cases)
assert sha(source)==report["source_blend_sha256"] and sha("ivory/report.json")==report["ivory_report_sha256"] and sha("bake/report.json")==report["bake_report_sha256"] and sha("visual/report.json")==report["visual_report_sha256"] and sha("story/report.json")==report["source_audio_report_sha256"] and sha("story/timeline.json")==report["timeline_sha256"] and sha("story/dialogue.wav")==report["audio_sha256"]
assert len(report["samples"])==1439 and len(list(out.glob("*.png")))==2*len(report["images"])
report.update({"diagnostic_pass":True,"sample_count":1439,"protected_state_matches":1439,"image_count":2*len(report["images"]),
 "selected_camera_count":sum(x is not None for x in selected.values()),
 "limitations":"Chapter two camera-only comparison, fixed downward pitches 4/8/12 degrees and conservative full-actor fit. Environment-only bottom rays identify floor top versus side/backdrop, not shaded image or visual approval. Selected views require conservative sampled framing and Pip isolation, exact protected mesh/light/human-camera hashes. No new actor placement, no changes to collision geometry, no new collision computation, no continuous proof. Original stills rendered from freshly reopened frozen scene with full hash checks; final source reload all 1439 exact hashes. No saved blend or full video; actual still review needed, visual/asset/production gates remain false."})
save()
print("TRIO_CAMERA_FLOOR_RESULT",json.dumps({k:v for k,v in report.items() if k!="samples"}),flush=True)
