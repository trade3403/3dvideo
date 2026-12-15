"""Full story diagnostic: one 90-frame shard from the frozen coordinated-arm scene.
No scene changes or production approval.
"""
import bpy,json,hashlib,math,wave,subprocess,os
from pathlib import Path
import numpy as np
out=Path("output").resolve();out.mkdir(exist_ok=True)
frames=out/"frames";frames.mkdir(exist_ok=True)
def sha(p):
    with open(p,"rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def read(p):return json.loads(Path(p).read_text())
source=Path("coordinated/trio-arm-coordinated-diagnostic.blend")
coordinated=read("coordinated/report.json")
ivory=read("ivory/report.json")
prior=read("prior-preview/report.json")
t=read("story/timeline.json")
assert sha(source)==sha(bpy.data.filepath)==coordinated["blend_sha256"]
assert coordinated["diagnostic_pass"] and coordinated["candidate_saved"] and coordinated["explicit_target_key_write"]
assert coordinated["sample_count"]==coordinated["exact_trial_matches"]==coordinated["exact_keyed_matches"]==coordinated["exact_reloaded_state_matches"]==len(coordinated["samples"])==1439
assert coordinated["selected_bones"]=={"Alex":"upperarm01.R","Emma":"lowerarm01.R"} and coordinated["selected_degrees"]=={"Alex":.75,"Emma":1.5}
assert all(x["pass"] and x["protected_mesh_pass"] and x["cross_pair_checks"]==464 and x["cross_triangle_pairs"]==x["environment_triangle_pairs"]==0 and all(v==[0,0,0] for v in x["raw_oral"].values()) and x["own_contact_pass"] and x["closeup_pass"] for x in coordinated["samples"])
assert not any(coordinated[k] for k in ("ready_for_render","visual_acceptance","motion_naturalness_approved","new_asset_accepted","original_rigidity_gate_pass","original_zero_overlap_gate_waived"))
assert len(coordinated["images"])==4
for im in coordinated["images"]:
    p=Path("coordinated")/im["file"];assert p.stat().st_size==im["bytes"] and sha(p)==im["sha256"] and im["camera"]=="Layout.TrioWide"
assert ivory["diagnostic_pass"] and ivory["selected_material"]=="ivory" and prior["diagnostic_pass"] and prior["frame_count"]==144 and prior["duration_seconds"]==6
assert sha("ivory/report.json")==prior["ivory_report_sha256"]
assert sha("story/timeline.json")==coordinated["timeline_sha256"]==ivory["timeline_sha256"]==prior["timeline_sha256"]
assert sha("story/dialogue.wav")==coordinated["audio_sha256"]==ivory["audio_sha256"]==prior["audio_sha256"]
for row in (prior["video"],prior["exact_pcm"]):
    assert sha(Path("prior-preview")/row["file"])==row["sha256"]
assert t["story_id"]=="small_steps_trio_030" and t["fps"]==24 and t["frames"]==720 and t["sample_rate"]==24000
s=bpy.context.scene;roles=("Alex","Emma")
old={r:bpy.data.objects[r+".story_teeth_rigid"] for r in roles}
new={r:bpy.data.objects[r+".independent_dental_diagnostic"] for r in roles}
assert all(o.hide_render for o in old.values()) and all(not o.hide_render for o in new.values())
def geom(o):
    ev=o.evaluated_get(bpy.context.evaluated_depsgraph_get());m=ev.to_mesh()
    try:
        m.calc_loop_triangles()
        p=np.array([tuple(ev.matrix_world@v.co) for v in m.vertices],dtype=np.float64)
        f=np.array([tuple(x.vertices) for x in m.loop_triangles],dtype=np.int64)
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
    expected=coordinated["samples"][tick-2]
    assert expected["frame"]==tick/2 and s.camera.name==t["cues"][f-1]["camera"]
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

short=read("short-preview/report.json")
assert short["diagnostic_pass"] and short["prior_pcm_byte_identical"] and short["frame_count"]==144
assert short["source_blend_sha256"]==sha(source) and short["coordinated_report_sha256"]==sha("coordinated/report.json")
assert short["timeline_sha256"]==sha("story/timeline.json") and short["audio_sha256"]==sha("story/dialogue.wav")
assert all(sha(Path("short-preview")/short[k]["file"])==short[k]["sha256"] for k in ("video","exact_pcm"))
short_rows={x["source_frame"]:x for x in short["frames"]};assert len(short_rows)==144
shard=int(os.environ["TRIO_SHARD"]);assert 0<=shard<8
start=1+90*shard;end=start+89
report={"diagnostic_pass":False,"ready_for_render":False,"visual_acceptance":False,"motion_naturalness_approved":False,
 "new_asset_accepted":False,"original_rigidity_gate_pass":False,"original_zero_overlap_gate_waived":False,"candidate_saved":False,
 "shard":shard,"start":start,"end":end,"source_blend_sha256":sha(source),"coordinated_report_sha256":sha("coordinated/report.json"),
 "short_report_sha256":sha("short-preview/report.json"),"timeline_sha256":sha("story/timeline.json"),"audio_sha256":sha("story/dialogue.wav"),
 "fps":24,"width":640,"height":360,"cycles_samples":12,"frames":[]}
def save():(out/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False))
save()
s.render.engine="CYCLES";s.cycles.device="CPU";s.cycles.samples=12;s.cycles.use_denoising=True
s.cycles.seed=173;s.cycles.use_animated_seed=False
s.render.resolution_x=640;s.render.resolution_y=360;s.render.resolution_percentage=100
s.render.fps=24;s.render.fps_base=1
s.render.image_settings.file_format="PNG";s.render.image_settings.color_mode="RGB";s.render.image_settings.color_depth="8"
s.render.film_transparent=False
assert not s.render.use_border
events=[]
def render_pre(scene):events.append((scene.frame_current,scene.camera.name if scene.camera else None))
bpy.app.handlers.render_pre.append(render_pre)
try:
    for f in range(start,end+1):
        tick=2*f;cue=t["cues"][f-1];expected=coordinated["samples"][tick-2]
        actual=state_hash(full_state(tick))
        assert actual==expected["candidate_hash"] and expected["frame"]==f and material_signature()==material_before
        if f in short_rows:
            q=short_rows[f];assert actual==q["scene_hash"] and cue["camera"]==q["camera"]==q["render_camera"] and cue["speaker"]==q["speaker"] and cue["robot_state"]==q["robot_state"]
        path=frames/f"{f:04d}.png";s.render.filepath=str(path);events.clear()
        bpy.ops.render.render(write_still=True)
        assert events==[(f,cue["camera"])] and path.stat().st_size>0
        im=bpy.data.images.load(str(path),check_existing=False)
        try:assert tuple(im.size)==(640,360)
        finally:bpy.data.images.remove(im)
        assert state_hash(full_state(tick))==actual and material_signature()==material_before
        digest=sha(path)
        report["frames"].append({"frame":f,"file":path.name,"sha256":digest,"bytes":path.stat().st_size,"scene_hash":actual,
          "camera":cue["camera"],"render_camera":events[0][1],"speaker":cue["speaker"],"robot_state":cue["robot_state"],
          "short_overlap":f in short_rows,"short_png_hash_equal":digest==short_rows[f]["frame_sha256"] if f in short_rows else None})
        if f%10==0:save();print("TRIO_FULL_SHARD",shard,f,flush=True)
finally:bpy.app.handlers.render_pre.remove(render_pre)
assert len(report["frames"])==len(list(frames.glob("*.png")))==90
assert sha(source)==report["source_blend_sha256"] and sha("story/timeline.json")==report["timeline_sha256"] and sha("story/dialogue.wav")==report["audio_sha256"]
report.update(diagnostic_pass=True,frame_count=90,exact_scene_state_matches=90)
save()
