"""Clean single-speaker coverage without hiding the other character or editing motion."""
import bpy,json,hashlib,math
import numpy as np
from pathlib import Path
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
s=bpy.context.scene
out=Path("output").resolve();out.mkdir(exist_ok=True)
source=json.loads(Path("previous/report.json").read_text())
assert source["diagnostic_pass"] and source["reload_camera_checks"]==185
assert len(source["frames"])==185
roles=("Alex","Emma")
views={r:bpy.data.objects["Dialogue_CU_"+r] for r in roles}
visible={r:[o for o in s.objects if o.type=="MESH" and not o.hide_render and o.name.startswith(r)] for r in roles}
assert sum(map(len,visible.values()))==16
report={"diagnostic_pass":False,"visual_acceptance":False,"frames":[],"renders":[],"candidates":{},"geometry_checks":[]}
def save():
    (out/"report.json").write_text(json.dumps(report,indent=2))
save()
def update(f):
    s.frame_set(f);bpy.context.view_layer.update()
def geometry(o,triangles=False):
    e=o.evaluated_get(bpy.context.evaluated_depsgraph_get());m=e.to_mesh()
    try:
        p=np.array([tuple(e.matrix_world@v.co) for v in m.vertices],dtype=np.float64)
        assert len(p) and np.isfinite(p).all(),o.name
        if triangles:
            m.calc_loop_triangles()
            t=np.array([tuple(v.vertices) for v in m.loop_triangles],dtype=np.int64)
            assert len(t),o.name
            return p,t
        return p
    finally:e.to_mesh_clear()
def geom_hash():
    return {o.name:hashlib.sha256(geometry(o).tobytes()).hexdigest() for obs in visible.values() for o in obs}
def expr():
    dg=bpy.context.evaluated_depsgraph_get()
    return {r:{k.name:float(k.value) for k in bpy.data.objects[r].data.shape_keys.evaluated_get(dg).key_blocks if k.name.startswith("!ex-")} for r in roles}
def regions(r):
    body=geometry(bpy.data.objects[r]);top=body[:,2].max();h=top-body[:,2].min()
    assert h>0
    hair=geometry(bpy.data.objects[r+(".short01" if r=="Alex" else ".long01")])
    cutoff=top-.16*h
    head=np.concatenate([body[body[:,2]>=cutoff],hair[hair[:,2]>=cutoff]])
    assert len(head)>100
    return head,body,top,h
def active(f):
    row=source["frames"][f-1];assert row["frame"]==f
    assert s.camera and s.camera.name==row["camera"],(f,row,s.camera.name)
    return row["view"]
s.render.engine="CYCLES";s.cycles.device="CPU";s.cycles.samples=24;s.cycles.use_denoising=True;s.cycles.seed=19
s.render.resolution_x=1280;s.render.resolution_y=720;s.render.resolution_percentage=100
s.render.image_settings.file_format="PNG";s.render.image_settings.color_mode="RGB";s.render.use_file_extension=True
assert s.render.pixel_aspect_x==s.render.pixel_aspect_y
aspect=16/9
check_frames=(1,35,65,93,130,150,185)
baseline={}
for f in check_frames:
    update(f);active(f);baseline[f]=(geom_hash(),expr())
def render(label,f):
    update(f);r=active(f)
    path=out/f"{label}-{f:03d}-{r}.png";s.render.filepath=str(path)
    bpy.ops.render.render(write_still=True);assert path.stat().st_size>0
    report["renders"].append({"frame":f,"view":r,"variant":label});save()
for f in (35,65,130,150):render("before",f)
# Work in each unchanged camera basis. A triangle whose projected AABB
# overlaps the image is conservatively treated as a possible intrusion.
basis={};orig={};measure={r:[] for r in roles}
for r,cam in views.items():
    update(next(x["frame"] for x in source["frames"] if x["view"]==r))
    assert cam.data.type=="ORTHO" and cam.parent is None
    assert abs(cam.data.shift_x)+abs(cam.data.shift_y)<1e-8
    basis[r]=np.array([tuple(cam.matrix_world.to_3x3().col[i].normalized()) for i in range(3)])
    orig[r]={"center":(basis[r]@np.array(cam.matrix_world.translation)).tolist(),
             "scale":float(cam.data.ortho_scale)}
def bounds_other(r,B):
    other=next(x for x in roles if x!=r)
    blocks=[]
    for o in visible[other]:
        p,t=geometry(o,True)
        tri=(p@B.T)[t]
        lo=tri.min(1);hi=tri.max(1)
        blocks.append(np.column_stack((lo[:,0],hi[:,0],lo[:,1],hi[:,1])))
    return np.concatenate(blocks)
def intrusion(boxes,cx,cy,w):
    hh=w/aspect/2
    return int(np.count_nonzero((boxes[:,0]<=cx+w/2)&(boxes[:,1]>=cx-w/2)&
                                (boxes[:,2]<=cy+hh)&(boxes[:,3]>=cy-hh)))
for f in range(1,186):
    update(f);r=active(f)
    if r=="dual":continue
    B=basis[r];head,body,top,h=regions(r)
    hp=head@B.T
    chest={str(v):(body[body[:,2]>=top-v*h]@B.T)[:,1].min() for v in (.22,.20,.18)}
    b= bounds_other(r,B)
    measure[r].append({"frame":f,"head_lo":hp.min(0),"head_hi":hp.max(0),"chest":chest,"other":b})
    if f%30==0:print("CLEAN_COVERAGE_MEASURE",f,flush=True)
for r,rows in measure.items():
    assert rows
    lo=np.min([x["head_lo"] for x in rows],axis=0);hi=np.max([x["head_hi"] for x in rows],axis=0)
    old=orig[r];oldx,oldy,oldz=old["center"];oldw=old["scale"]
    other=next(x for x in roles if x!=r)
    # Determine which side the other actor occupies using the measured head centers.
    other_x=orig[other]["center"][0]
    other_right=other_x>oldx
    assert abs(other_x-oldx)>.1
    before=[intrusion(x["other"],oldx,oldy,oldw) for x in rows]
    attempts=[];chosen=None
    # Prefer the least aggressive crop, with a fixed camera and no actor visibility edits.
    # Keep the complete head in a 5% margin; progressively allow a tighter chest crop.
    for chest in (.22,.20,.18):
        low_y=min(float(lo[1]),min(float(x["chest"][str(chest)]) for x in rows))
        cy=(low_y+float(hi[1]))/2
        for ratio in (.95,.90,.85,.80,.75,.70,.65,.60):
            w=oldw*ratio;half=w/2;hh=w/aspect/2
            if low_y<cy-.94*hh or hi[1]>cy+.90*hh or lo[1]<cy-.90*hh:continue
            xmin=float(hi[0])-.90*half;xmax=float(lo[0])+.90*half
            for row in rows:
                boxes=row["other"]
                band=boxes[(boxes[:,2]<=cy+hh)&(boxes[:,3]>=cy-hh)]
                if len(band):
                    if other_right:xmax=min(xmax,float(band[:,0].min())-half-.01*w)
                    else:xmin=max(xmin,float(band[:,1].max())+half+.01*w)
            attempts.append({"chest_fraction":chest,"scale":w,"center_x_min":xmin,"center_x_max":xmax})
            if xmin>xmax:continue
            # Bias toward the partner's side for modest look room, within strict bounds.
            desired=(float(lo[0])+float(hi[0]))/2+(.025*w if other_right else -.025*w)
            cx=min(xmax,max(xmin,desired))
            assert all(intrusion(x["other"],cx,cy,w)==0 for x in rows)
            chosen={"center":[cx,cy,oldz],"scale":w,"chest_fraction":chest,"ratio":ratio}
            break
        if chosen:break
    report["candidates"][r]={"original":old,"before_max_possible_intruding_triangles":max(before),
        "before_frames_with_possible_intrusion":sum(v>0 for v in before),"attempts":attempts,"chosen":chosen}
    save()
    assert chosen is not None,(r,"no clean crop satisfies head framing")
    camera=views[r];camera.location=Vector(tuple(basis[r].T@np.array(chosen["center"])))
    camera.data.ortho_scale=chosen["scale"]
    bpy.context.view_layer.update()
    print("CLEAN_COVERAGE_CHOICE",r,json.dumps(report["candidates"][r]),flush=True)
# Validate all 185 switches and head framing; independently recompute other-actor
# triangle AABBs at all 113 close-up frames from actual resulting camera state.
for f in range(1,186):
    update(f);r=active(f);cam=s.camera
    row={"frame":f,"view":r,"camera":cam.name}
    for who in roles if r=="dual" else (r,):
        hp=regions(who)[0]
        ndc=np.array([tuple(world_to_camera_view(s,cam,Vector(tuple(v)))) for v in hp])
        lo,hi=ndc.min(0),ndc.max(0)
        margin=.015 if r=="dual" else .045
        assert lo[0]>margin and lo[1]>margin and hi[0]<1-margin and hi[1]<1-margin and lo[2]>0,(f,who,lo,hi)
        row.setdefault("head_bounds",{})[who]={"min":lo.tolist(),"max":hi.tolist()}
    if r!="dual":
        B=np.array([tuple(cam.matrix_world.to_3x3().col[i].normalized()) for i in range(3)])
        center=B@np.array(cam.matrix_world.translation)
        count=intrusion(bounds_other(r,B),float(center[0]),float(center[1]),float(cam.data.ortho_scale))
        row["possible_other_triangle_intrusions"]=count
        assert count==0,(f,r,count)
    if f in baseline:
        assert (geom_hash(),expr())==baseline[f],(f,"character drift")
        report["geometry_checks"].append(f)
    report["frames"].append(row)
    if f%30==0:save()
assert len(report["frames"])==185 and len(report["geometry_checks"])==7
assert sum(x["view"]!="dual" for x in report["frames"])==113
for f in (35,65,130,150):render("clean",f)
update(1);bpy.ops.file.pack_all()
path=out/"clean-coverage.blend";bpy.ops.wm.save_as_mainfile(filepath=str(path))
# Verify that camera transforms and shot boundaries survive reloading.
bpy.ops.wm.open_mainfile(filepath=str(path));s=bpy.context.scene
for row in report["frames"]:
    update(row["frame"]);assert active(row["frame"])==row["view"]
    if row["view"]!="dual":
        r=row["view"];cam=s.camera;choice=report["candidates"][r]["chosen"]
        B=np.array([tuple(cam.matrix_world.to_3x3().col[i].normalized()) for i in range(3)])
        assert np.max(np.abs(B@np.array(cam.matrix_world.translation)-choice["center"]))<1e-5
        assert abs(cam.data.ortho_scale-choice["scale"])<1e-5
report["reload_camera_checks"]=185
report["limitations"]="Fixed orthographic crop only. Conservative projected triangle AABB overlap excludes other visible actor geometry at integer close-up frames, not a full render segmentation or motion-blur test. No actor hidden or changed. Four before/after still pairs; visual and audio acceptance pending."
report["diagnostic_pass"]=True;save()
print("CLEAN_COVERAGE_RESULT",json.dumps({k:v for k,v in report.items() if k!="frames"}),flush=True)
