"""Read-only full-sample stage placement and ground-contact diagnostic.
Virtual translations are conservative screening, not scene edits or collision approval.
"""
import bpy,json,hashlib,math,itertools
from mathutils import Matrix,Vector
from mathutils.bvhtree import BVHTree
from pathlib import Path
import numpy as np
out=Path("output").resolve();out.mkdir(exist_ok=True)
bounds_cache={}; vertices_cache={}
def sha(p):
    with open(p,"rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def read(p):return json.loads(Path(p).read_text())
source=Path("ivory/trio-ivory-dental-diagnostic.blend")
ivory=read("ivory/report.json")
bake=read("bake/report.json")
t=read("story/timeline.json")
audio=read("story/report.json")
assert ivory["story_id"]==bake["story_id"]==t["story_id"]==audio["story_id"]=="small_steps_trio_060_part2"
assert audio["diagnostic_pass"] and audio["exact_pcm_verified"] and sha("story/report.json")==ivory["source_audio_report_sha256"]==bake["source_audio_report_sha256"]
assert audio["timeline_sha256"]==ivory["timeline_sha256"] and audio["audio_sha256"]==ivory["audio_sha256"]
assert not any(d[k] for d in (ivory,bake) for k in ("ready_for_render","visual_acceptance","new_asset_accepted","original_rigidity_gate_pass","original_zero_overlap_gate_waived","original_raw_oral_zero_pass","motion_naturalness_approved","phoneme_sync_verified","continuous_collision_verified"))
assert bake["new_raw_oral_zero_pass"] and bake["cross_pair_checks"]==667696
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
        if o.name.startswith(("Alex","Emma","Robot.")) and not o.hide_render:vertices_cache[o.name]=p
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


camera_report=read("camera_review/report.json")
assert camera_report["diagnostic_pass"] and camera_report["sample_count"]==camera_report["protected_state_matches"]==camera_report["source_reopen_exact_state_matches"]==1439
assert camera_report["selected_camera_count"]==2 and camera_report["image_count"]==8
assert camera_report["source_blend_sha256"]==sha(source) and camera_report["ivory_report_sha256"]==sha("ivory/report.json")
assert camera_report["story_id"]==t["story_id"] and camera_report["bake_report_sha256"]==sha("bake/report.json")
assert camera_report["source_audio_report_sha256"]==sha("story/report.json")
assert camera_report["inherited_sampled_geometry_pass"] and camera_report["inherited_raw_oral_zero_pass"]
assert camera_report["timeline_sha256"]==sha("story/timeline.json") and camera_report["audio_sha256"]==sha("story/dialogue.wav")
assert all(x["selected_angle"]==4 for x in camera_report["cameras"].values())
assert all(x["original_frozen_state_match"] for x in camera_report["images"])
assert sorted(x["frame"] for x in camera_report["images"])==[1,262,640,720]
assert all(x["pitched"]["bottom_dark_fraction_lt_0_15"]<.005 and x["original"]["bottom_dark_fraction_lt_0_15"]>.8 for x in camera_report["images"])
assert all(im["actual_render_frame"]==x["frame"] and im["actual_render_camera"]==x["camera"] for x in camera_report["images"] for im in (x["original"],x["pitched"]))
assert all(all(v["pass"] for v in x["selected_camera_gates"].values()) and len(x["selected_camera_gates"])==2 for x in camera_report["samples"])
for row in camera_report["images"]:
    for k in ("original","pitched"):
        im=row[k];p=Path("camera_review")/im["file"]
        assert p.stat().st_size==im["bytes"] and sha(p)==im["sha256"]
assert not any(camera_report[k] for k in ("candidate_saved","ready_for_render","visual_acceptance","new_asset_accepted","original_rigidity_gate_pass","original_zero_overlap_gate_waived"))
report={"diagnostic_pass":False,"candidate_saved":False,"ready_for_render":False,"visual_acceptance":False,
        "new_asset_accepted":False,"original_rigidity_gate_pass":False,"original_zero_overlap_gate_waived":False,
        "source_blend_sha256":sha(source),"camera_report_sha256":sha("camera_review/report.json"),"ivory_report_sha256":sha("ivory/report.json"),"bake_report_sha256":sha("bake/report.json"),"source_audio_report_sha256":sha("story/report.json"),"story_id":t["story_id"],
        "original_raw_oral_zero_pass":False,"motion_naturalness_approved":False,"phoneme_sync_verified":False,"continuous_collision_verified":False,"inherited_sampled_geometry_pass":True,"inherited_raw_oral_zero_pass":True,
        "timeline_sha256":sha("story/timeline.json"),"audio_sha256":sha("story/dialogue.wav"),"samples":[]}
def save():(out/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False))
save()
labels=("Alex","Emma","Pip")
def group(n):
    return "Pip" if n.startswith("Robot.") else next((r for r in roles if n.startswith(r)),None)
def floor_bvh():
    o=bpy.data.objects["Trio.StudioFloor"].evaluated_get(bpy.context.evaluated_depsgraph_get());m=o.to_mesh()
    try:
        m.calc_loop_triangles()
        p=[o.matrix_world@v.co for v in m.vertices]
        return BVHTree.FromPolygons(p,[tuple(f.vertices) for f in m.loop_triangles],all_triangles=True,epsilon=0),max(v.z for v in p)
    finally:o.to_mesh_clear()
def floor_height(tree,x,y,top):
    p,n,i,d=tree.ray_cast(Vector((float(x),float(y),top+1)),Vector((0,0,-1)),2)
    assert i is not None and n.z>.99 and abs(p.z-top)<1e-5,(x,y,top,"no planar support")
    return float(p.z)
def bounds(p):
    return {"min":p.min(0).tolist(),"max":p.max(0).tolist()}
def contacts(p,tree,top):
    # Geometry proxy: lowest actual visible vertex per lateral half, not
    # a labeled foot bone or an anatomical contact/pressure measurement.
    mid=float((p[:,0].min()+p[:,0].max())/2)
    result={}
    for name,mask in (("low_x",p[:,0]<mid),("high_x",p[:,0]>=mid)):
        q=p[mask];assert len(q)
        v=q[np.argmin(q[:,2])]
        floor=floor_height(tree,v[0],v[1],top)
        result[name]={"vertex":v.tolist(),"floor_z":floor,"clearance":float(v[2]-floor)}
    return result
def gap(a,b):
    return b["min"][0]-a["max"][0]
report["hierarchy"]={}
s.frame_set(1);bpy.context.view_layer.update()
for label in labels:
    objects=[o for o in s.objects if group(o.name)==label]
    report["hierarchy"][label]=[{"name":o.name,"type":o.type,"parent":o.parent.name if o.parent else None,
        "parent_type":o.parent_type,"constraints":[c.type for c in o.constraints],
        "animated":bool(o.animation_data and (o.animation_data.action or len(o.animation_data.drivers)))} for o in sorted(objects,key=lambda o:o.name)]
for tick in range(2,1441):
    vertices_cache.clear()
    state=full_state(tick)
    assert state_hash(state)==ivory["samples"][tick-2]["scene_hash"],(tick,"frozen drift")
    tree,top=floor_bvh()
    row={"frame":tick/2,"camera":s.camera.name,"floor_top":top,"actors":{}}
    for label in labels:
        names=[n for n in state["visible"] if group(n)==label]
        assert len(names)==(25 if label=="Pip" else 8),(tick,label,names)
        p=np.concatenate([vertices_cache[n] for n in names])
        row["actors"][label]={"bounds":bounds(p),"contacts":contacts(p,tree,top)}
    a=row["actors"]
    row["x_gaps"]={"Alex_Emma":gap(a["Alex"]["bounds"],a["Emma"]["bounds"]),"Emma_Pip":gap(a["Emma"]["bounds"],a["Pip"]["bounds"])}
    report["samples"].append(row)
    if tick%240==0:save();print("TRIO_STAGE_BASELINE",tick/2,flush=True)
assert len(report["samples"])==1439 and material_signature()==material_before
rows=report["samples"]
report["summary"]={}
for label in labels:
    # Constant vertical offset, with a 2 mm maximum penetration screen.
    # Report both sides independently, including possible asymmetry.
    values=np.array([[x["actors"][label]["contacts"][side]["clearance"] for side in ("low_x","high_x")] for x in rows])
    low=values.min(1)
    dz=-float(low.min())
    after=values+dz
    report["summary"][label]={"side_clearance_min":values.min(0).tolist(),"side_clearance_max":values.max(0).tolist(),
        "lowest_contact_min":float(low.min()),"lowest_contact_max":float(low.max()),
        "virtual_z_offset":dz,"virtual_lowest_contact_min":float(after.min(1).min()),
        "virtual_lowest_contact_max":float(after.min(1).max()),
        "virtual_both_sides_max":float(after.max()),
        "virtual_constant_ground_screen":bool(after.min()>=-.002 and after.min(1).max()<=.01),
        "max_clearance_asymmetry":float(np.abs(values[:,0]-values[:,1]).max()),
        "virtual_z_offset_for_1mm":dz+.001,"virtual_1mm_both_sides_max":float((after+.001).max()),
        "virtual_1mm_both_sides_screen":bool((after+.001).min()>=0 and (after+.001).max()<=.002)}
# Screen moving Pip left on the horizontal axis only. A positive interval
# gap is sufficient to separate actor AABBs on x, not an exact collision
# test, nor evidence of floor support at translated coordinates.
report["spacing_trials"]=[]
base=np.array([x["x_gaps"]["Emma_Pip"] for x in rows])
alex=np.array([x["x_gaps"]["Alex_Emma"] for x in rows])
for dx in (0,-.05,-.10,-.15,-.20,-.25,-.30,-.40,-.50):
    new_gap=base+dx
    report["spacing_trials"].append({"virtual_pip_dx":dx,"min_emma_pip_x_gap":float(new_gap.min()),
        "median_emma_pip_x_gap":float(np.median(new_gap)),"min_alex_pip_x_gap":float(min(
          x["actors"]["Pip"]["bounds"]["min"][0]+dx-x["actors"]["Alex"]["bounds"]["max"][0] for x in rows)),
        "emma_pip_x_gap_screen":bool(new_gap.min()>=.06)})
report["alex_emma_min_x_gap"]=float(alex.min())
eligible=[x for x in report["spacing_trials"] if x["emma_pip_x_gap_screen"] and x["min_alex_pip_x_gap"]>=.06 and x["virtual_pip_dx"]<0]
report["largest_screened_pip_dx"]=eligible[-1]["virtual_pip_dx"] if eligible else None
assert sha(source)==report["source_blend_sha256"] and sha("ivory/report.json")==report["ivory_report_sha256"] and sha("bake/report.json")==report["bake_report_sha256"] and sha("camera_review/report.json")==report["camera_report_sha256"] and sha("story/report.json")==report["source_audio_report_sha256"] and sha("story/timeline.json")==report["timeline_sha256"] and sha("story/dialogue.wav")==report["audio_sha256"]
report.update({"diagnostic_pass":True,"sample_count":1439,"exact_frozen_state_matches":1439,
 "limitations":"Chapter two read-only measurement of evaluated vertices and planar floor rays. Lowest vertex per lateral half is a proxy, not anatomical foot assignment, planted-foot IK, or motion quality. Virtual constant z and Pip x offsets are not applied, do not prove translated floor support, collision, camera framing or naturalness. No new blend or render; original geometry and all gates unchanged."})
save()
print("TRIO_STAGE_CONTACT_RESULT",json.dumps({k:v for k,v in report.items() if k not in ("samples","hierarchy")}),flush=True)
