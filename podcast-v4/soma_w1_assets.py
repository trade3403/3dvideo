import json, subprocess
from pathlib import Path
import bpy
files=subprocess.check_output(["git","ls-files"],text=True).splitlines()
ext={".blend",".fbx",".glb",".gltf",".obj",".usd",".usdz",".png",".jpg",".jpeg",".webp",".tif",".exr"}
assets=[]
for name in files:
    p=Path(name)
    if p.suffix.lower() not in ext: continue
    with p.open("rb") as f: header=f.read(128)
    assets.append(dict(path=name,bytes=p.stat().st_size,lfs_pointer=header.startswith(b"version https://git-lfs.github.com/spec/v1")))
bpy.ops.wm.open_mainfile(filepath=str(Path("v9-input/v9-shell.blend").resolve()))
meshes=[dict(name=o.name,vertices=len(o.data.vertices),materials=[m.name for m in o.data.materials if m],uv_layers=len(o.data.uv_layers)) for o in bpy.data.objects if o.type=="MESH"]
assert any(m["name"]=="V9 optimized shell" for m in meshes)
report=dict(assets=assets,alex_candidates=[a for a in assets if "alex" in a["path"].lower()],emma_candidates=[a for a in assets if "emma" in a["path"].lower()],source_meshes=meshes,hd_acceptance=False)
Path("w1-output").mkdir(exist_ok=True)
Path("w1-output/audit.json").write_text(json.dumps(report,indent=2))
print("W1 asset inventory",json.dumps(report))
