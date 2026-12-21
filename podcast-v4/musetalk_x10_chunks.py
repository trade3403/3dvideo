"""X10 bounded chunk blending with global turn boundaries."""
import numpy as np
from musetalk_x4_blend import blend
def chunks(base,generated,mask,chunk=8,ramp=3):
    if base.shape!=generated.shape or base.ndim!=4 or base.shape[-1]!=3 or base.dtype!=np.uint8 or generated.dtype!=np.uint8:raise ValueError("invalid RGB sequences")
    n,h,w,_=base.shape
    if mask.shape!=(n,h,w) or n<1 or type(chunk) is not int or chunk<1 or type(ramp) is not int or ramp<1:raise ValueError("invalid shape or chunk")
    for start in range(0,n,chunk):
        end=min(start+chunk,n)
        a=np.asarray(mask[start:end],dtype=np.float32)
        if not np.isfinite(a).all() or np.any(a<0) or np.any(a>1):raise ValueError("invalid mask")
        t=np.arange(start,end)
        alpha=a[...,None]*np.minimum(1,np.minimum(t,n-1-t)/ramp)[:,None,None,None]
        yield np.rint(base[start:end].astype(np.float32)*(1-alpha)+generated[start:end].astype(np.float32)*alpha).astype(np.uint8)
