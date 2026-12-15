"""Paired stills of original and independent dental assets in the same scene.
Visual review evidence only. No production rendering authorization.
"""
import bpy,json,hashlib,math
from pathlib import Path
import numpy as np
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
out=Path("output").resolve();out.mkdir(exist_ok=True)
def sha(p):
    with open(p,"rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def read(p):return json.loads(Path(p).read_text())
src=Path("bake/trio-independent-dental-diagnostic.blend")
bake=read("bake/report.json");t=read("story/timeline.json");audio=read("story/report.json")
assert sha(src)==sha(bpy.data.filepath)==bake["blend_sha256"]
assert bake["diagnostic_pass"] and bake["candidate_saved"] and bake["array_materialized"]
assert bake["new_asset_sampled_geometry_pass"] and bake["raw_oral_zero_pass"] and bake["sample_count"]==bake["reload_checks"]==1439
assert not any(bake[k] for k in ("ready_for_render","original_rigidity_gate_pass","original_zero_overlap_gate_waived","new_asset_accepted","visual_acceptance"))
assert sha("story/timeline.json")==bake["source_timeline_sha256"] and sha("story/dialogue.wav")==bake["source_audio_sha256"]
assert bake["story_id"]==t["story_id"]==audio["story_id"]=="small_steps_trio_060_part2" and t["frames"]==720 and t["fps"]==24 and len(t["shots"])==13
assert bake["new_raw_oral_zero_pass"] and bake["original_oral_hash_checks"]==1439 and bake["cross_pair_checks"]==667696
assert not bake["original_raw_oral_zero_pass"] and not bake["motion_naturalness_approved"] and not bake["phoneme_sync_verified"]
assert audio["diagnostic_pass"] and audio["exact_pcm_verified"] and sha("story/report.json")==bake["source_audio_report_sha256"]
assert audio["timeline_sha256"]==bake["source_timeline_sha256"] and audio["audio_sha256"]==bake["source_audio_sha256"]
s=bpy.context.scene;roles=("Alex","Emma")
old={r:bpy.data.objects[r+".story_teeth_rigid"] for r in roles}
new={r:bpy.data.objects[bake["roles"][r]["mesh_name"]] for r in roles}
assert all(o.hide_render for o in old.values()) and all(not o.hide_render for o in new.values())
report={"diagnostic_pass":False,"ready_for_render":False,"visual_acceptance":False,"new_asset_accepted":False,
 "original_rigidity_gate_pass":False,"original_zero_overlap_gate_waived":False,"source_blend_sha256":sha(src),
 "bake_report_sha256":sha("bake/report.json"),"timeline_sha256":sha("story/timeline.json"),"audio_sha256":sha("story/dialogue.wav"),
 "story_id":t["story_id"],"source_audio_report_sha256":sha("story/report.json"),"source_sampled_new_oral_zero_pass":True,"original_raw_oral_zero_pass":False,"motion_naturalness_approved":False,"phoneme_sync_verified":False,"continuous_collision_verified":False,"pairs":[],"pip_controls":[]}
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
    assert events==[(f,t["cues"][f-1]["camera"])],(f,events)
    assert path.is_file() and path.stat().st_size>0
    im=bpy.data.images.load(str(path),check_existing=False)
    try:
        assert tuple(im.size)==(960,540)
        pixels=np.empty(960*540*4,dtype=np.float32);im.pixels.foreach_get(pixels)
        pixels=pixels.reshape(540,960,4)[:,:,:3].copy()
        assert np.isfinite(pixels).all() and float(pixels.std())>0.005
    finally:bpy.data.images.remove(im)
    return {"file":path.name,"sha256":sha(path),"bytes":path.stat().st_size,"actual_render_frame":events[0][0],"actual_render_camera":events[0][1]},pixels
def compare(a,b,roi):
    delta=np.abs(a-b);px=delta.max(2)
    result={"mean_absolute_rgb_difference":float(delta.mean()),"changed_pixels_gt_0_01":int((px>.01).sum()),
      "max_absolute_rgb_difference":float(delta.max())}
    if roi is not None:
        x0,y0,x1,y1=roi;mask=np.zeros(px.shape,dtype=bool);mask[y0:y1,x0:x1]=True
        result.update(roi_mean_absolute_rgb_difference=float(delta[mask].mean()),outside_roi_mean_absolute_rgb_difference=float(delta[~mask].mean()),
            roi_changed_pixels_gt_0_01=int((px[mask]>.01).sum()),outside_roi_changed_pixels_gt_0_01=int((px[~mask]>.01).sum()))
    return result
cases=[(1,None,"wide-start"),(720,None,"wide-end")]
pipcases=[]
for i,line in enumerate(t["lines"]):
    role=line["role"]
    eligible=[c for c in t["cues"] if c["line"]==i and c["speaker"]==role and c["camera"]=="Layout."+role+"Solo"]
    assert eligible
    # Strongest PCM energy within the scheduled closeup; not a phoneme label.
    c=max(eligible,key=lambda c:(c["rms"],-c["frame"]))
    if role=="Pip":
        eligible=[x for x in eligible if x["robot_state"]=="open"];assert eligible
        c=max(eligible,key=lambda c:(c["rms"],-c["frame"]));pipcases.append((c["frame"],f"line-{i+1:02d}-Pip"))
    else:cases.append((c["frame"],role,f"line-{i+1:02d}-{role}"))
assert len(cases)==6 and len(pipcases)==2
assert sorted(f for f,_,_ in cases)==[1,25,151,391,507,720]
assert sorted(f for f,_ in pipcases)==[262,640]
for f,role,label in sorted(cases):
    at(f);before=signature();cam=s.camera.name
    assert cam==("Layout.TrioWide" if role is None else "Layout."+role+"Solo")
    # Temporarily unhide both dental objects for evaluated ROI projection.
    for r in roles:old[r].hide_set(False);new[r].hide_set(False)
    bpy.context.view_layer.update()
    roi=bounds(role) if role else None
    a,pa=render(f,"old",label);assert signature()==before and s.camera.name==cam
    b,pb=render(f,"new",label);assert signature()==before and s.camera.name==cam
    report["pairs"].append({"frame":f,"role":role,"camera":cam,"rms":t["cues"][f-1]["rms"],"roi_bottom_up_xyxy":roi,
        "old":a,"new":b,"difference":compare(pa,pb,roi)})
    save();print("TRIO_DENTAL_VISUAL_PAIR",f,label,flush=True)
for f,label in pipcases:
    at(f);assert s.camera.name=="Layout.PipSolo" and t["cues"][f-1]["robot_state"]=="open"
    before=signature();a,_=render(f,"new",label);assert signature()==before
    report["pip_controls"].append({"frame":f,"camera":s.camera.name,"image":a})
    save()
visibility("new")
assert sha(src)==report["source_blend_sha256"] and sha("bake/report.json")==report["bake_report_sha256"] and sha("story/report.json")==report["source_audio_report_sha256"] and sha("story/timeline.json")==report["timeline_sha256"] and sha("story/dialogue.wav")==report["audio_sha256"]
assert len(report["pairs"])==6 and len(report["pip_controls"])==2 and len(list(out.glob("*.png")))==14
report.update({"diagnostic_pass":True,"image_count":14,"paired_frame_count":6,"limitations":"Second chapter matched camera and lighting stills with only dental visibility swapped. Actual render_pre frame and camera captured for each PNG. Source sampled new oral zero is not a visual or continuous collision acceptance. PCM peak is not a phoneme or actual maximum jaw opening. RGB differences are diagnostics, not a subjective visual gate; shadows and reflections may differ outside the mouth ROI. No saved scene changes, no video, no listening, no old rigidity waiver or new asset acceptance."})
save()
print("TRIO_DENTAL_VISUAL_RESULT",json.dumps(report),flush=True)
