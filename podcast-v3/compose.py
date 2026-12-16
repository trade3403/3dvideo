"""Local square neural face crop/pasteback without scaling the full-resolution scene."""
from PIL import Image
def check(scene,box):
    if scene.mode!="RGB" or scene.width<1920 or scene.height<1080 or abs(scene.width/scene.height-16/9)>0.02:
        raise ValueError("Need native-size RGB 16:9 scene (native origin separately reviewed)")
    x,y,r,b=box
    if not (0<=x<r<=scene.width and 0<=y<b<=scene.height and r-x==b-y and r-x>=128):
        raise ValueError("Invalid square face ROI")
    return r-x
def extract(scene,box):
    check(scene,box)
    return scene.crop(box).resize((512,512),Image.Resampling.LANCZOS)
def restore(scene,box,generated,alpha):
    side=check(scene,box)
    if generated.mode!="RGB" or generated.size!=(512,512) or alpha.mode!="L" or alpha.size!=(512,512):
        raise ValueError("Need aligned RGB face patch and explicit grayscale alpha")
    # Zero border prevents hard crop edges; mask must be approved for facial alignment.
    if any(alpha.crop(r).getbbox() for r in [(0,0,512,4),(0,508,512,512),(0,0,4,512),(508,0,512,512)]):
        raise ValueError("Alpha must taper to zero at patch edge")
    dst=scene.copy()
    dst.paste(generated.resize((side,side),Image.Resampling.LANCZOS),box[:2],alpha.resize((side,side),Image.Resampling.BILINEAR))
    return dst
