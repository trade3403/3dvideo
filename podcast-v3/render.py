"""Independent face patches for the single or shared native studio camera."""
from PIL import ImageChops
from compose import check, restore
from intake import overlap
def render_frame(scene, faces, patches, active_speaker):
    if active_speaker not in {"Alex","Emma"}:
        raise ValueError("Invalid active speaker")
    if not faces or set(faces)!=set(patches) or not set(faces)<= {"Alex","Emma"}:
        raise ValueError("Every visible host needs its own motion patch")
    boxes=list(faces.values())
    for box in boxes:check(scene,box)
    if len(boxes)==2 and overlap(*boxes):
        raise ValueError("Overlapping ROIs")
    out=scene.copy()
    for host,box in faces.items():
        p=patches[host]
        expected="speaking" if host==active_speaker else "listening"
        if p["role"]!=expected:
            raise ValueError("Incorrect speaking/listening motion stream")
        out=restore(out,box,p["image"],p["alpha"])
    # Verify complete pixel preservation outside the union of face regions.
    diff=ImageChops.difference(scene,out)
    for box in boxes:
        x,y,r,b=box
        diff.paste((0,0,0),(x,y,r,b))
    if diff.getbbox():
        raise AssertionError("Scene pixels changed outside face ROIs")
    return out
