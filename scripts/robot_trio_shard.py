"""Render a bounded shard of the accepted six-second trio prototype."""
import bpy,json,hashlib,os,time,struct
from pathlib import Path
import numpy as np
out=Path("frames").resolve();out.mkdir(exist_ok=True)
src=Path("collision/trio-collision-candidate.blend")
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
gate=json.loads(Path("collision/report.json").read_text())
timeline=json.loads(Path("voice/output/timeline.json").read_text())
assert sha(src)==gate["blend_sha256"]=="1ef1b55ad8b6295910702304acabfa9118783a6211a5dbb6ea3c26ee75e4d4a1"
assert sha(bpy.data.filepath)==sha(src)
assert gate["diagnostic_pass"] and gate["sampled_cross_surface_gate_pass"] and gate["sampled_robot_nonattachment_gate_pass"]
assert gate["sample_count"]==287 and gate["nonattachment_failure_samples"]==0
assert gate["elbow_repair"]["action_curve_unchanged"] and gate["elbow_repair"]["reload_action_curve_unchanged"]
assert sha("voice/output/timeline.json")=="5f6c1f7d5bdb25eb62bca90d85cdf3c2f6473fa986832bbb9e5b0311a1d332c5"
assert sha("voice/output/dialogue.wav")=="d896fd3307d38d868dbba5f812d559221084f1c27ea58f4362bb92cb05478f2d"
s=bpy.context.scene
assert (s.frame_start,s.frame_end,s.render.fps,s.render.fps_base)==(1,144,24,1)
assert (s.render.resolution_x,s.render.resolution_y,s.render.resolution_percentage)==(960,540,100)
assert s.render.engine=="CYCLES" and s.cycles.device=="CPU" and s.cycles.samples==16
s.render.image_settings.file_format="PNG";s.render.image_settings.color_mode="RGB";s.render.use_file_extension=True
i=int(os.environ["SHARD"]);start,end=int(os.environ["START"]),int(os.environ["END"])
assert 0<=i<4 and (start,end)==(36*i+1,36*(i+1))
robot=sorted([o for o in s.objects if o.type=="MESH" and o.name.startswith("Robot.")],key=lambda x:x.name)
humans=[o for o in s.objects if o.type=="MESH" and o.name.startswith(("Layout.Alex","Layout.Emma"))]
assert len(robot)==27 and len(humans)==16
observed=[]
def handler(scene,*args):observed.append((scene.frame_current,scene.camera.name))
bpy.app.handlers.render_pre.append(handler)
rows=[];beg=time.time()
try:
    for f in range(start,end+1):
        s.frame_set(f);bpy.context.view_layer.update()
        expected=gate["samples"][2*(f-1)];cue=timeline["cues"][f-1]
        assert expected["frame"]==cue["frame"]==f and s.camera.name==expected["camera"]
        assert not expected["unexpected"] and expected["cross_hits"]==expected["environment_hits"]==0
        visible=[o for o in robot if not o.hide_render]
        active=[o.name for o in visible if o.name.startswith("Robot.Mouth.")]
        assert len(visible)==25 and active==[expected["state"]]==["Robot.Mouth."+cue["state"]]
        assert {o.name for o in s.objects if o.type=="MESH" and not o.hide_render}=={o.name for o in visible+humans}|{"Layout.StudioFloor","Layout.StudioBackdrop"}
        dg=bpy.context.evaluated_depsgraph_get()
        matrices={o.name:np.array(o.evaluated_get(dg).matrix_world).tolist() for o in robot}
        digest=hashlib.sha256(json.dumps(matrices,sort_keys=True).encode()).hexdigest()
        assert digest==expected["robot_matrix_hash"],(f,"robot matrix")
        p=out/f"frame_{f:04d}.png";s.render.filepath=str(p)
        observed.clear();t=time.monotonic();bpy.ops.render.render(write_still=True);elapsed=time.monotonic()-t
        assert observed and all(x==(f,expected["camera"]) for x in observed)
        raw=p.read_bytes();assert raw[:8]==b"\x89PNG\r\n\x1a\n" and raw[12:16]==b"IHDR" and struct.unpack(">II",raw[16:24])==(960,540)
        rows.append({"frame":f,"camera":s.camera.name,"state":active[0],"robot_matrix_hash":digest,
                     "sha256":hashlib.sha256(raw).hexdigest(),"render_pre_checks":len(observed),"render_seconds":elapsed})
        print("TRIO_FRAME",f,elapsed,flush=True)
finally:bpy.app.handlers.render_pre.remove(handler)
assert sha(src)==gate["blend_sha256"]
(out/f"shard{i}.json").write_text(json.dumps({"shard":i,"first":start,"last":end,"elapsed":time.time()-beg,"frames":rows},indent=2))
