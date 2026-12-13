"""Measure garment/hair surface contact across the existing dialogue motion.
Read-only diagnostic; contact counts are not penetration depth.
"""
import bpy,json
import numpy as np
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
s=bpy.context.scene;out=Path("output");out.mkdir(exist_ok=True)
source=json.loads(Path("previous/report.json").read_text())
assert source["diagnostic_pass"]
def update(f):
    s.frame_set(f);bpy.context.view_layer.update()
def geom(o, topology=False):
    evaluated=o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh=evaluated.to_mesh()
    try:
        mesh.calc_loop_triangles()
        p=np.array([tuple(evaluated.matrix_world@v.co) for v in mesh.vertices])
        t=np.array([tuple(x.vertices) for x in mesh.loop_triangles],dtype=np.int64)
        assert len(p) and len(t) and np.isfinite(p).all()
        if topology:
            polygons=tuple(tuple(poly.vertices) for poly in mesh.polygons)
            tri_poly=np.array([tri.polygon_index for tri in mesh.loop_triangles],dtype=np.int64)
            mesh_edges=np.array([tuple(edge.vertices) for edge in mesh.edges],dtype=np.int64)
            assert mesh_edges.ndim==2 and mesh_edges.shape[1]==2 and len(mesh_edges)
            mesh_edges=np.unique(np.sort(mesh_edges,axis=1),axis=0)
            return p,t,polygons,tri_poly,mesh_edges
        return p,t
    finally:
        evaluated.to_mesh_clear()
def tree(p,t):
    return BVHTree.FromPolygons([Vector(v) for v in p],t.tolist(),all_triangles=True,epsilon=0)
def tri_keys(t,tri_poly):
    return {(int(poly),*sorted(map(int,tri))) for poly,tri in zip(tri_poly,t)}
roles={"Alex":("short01","male_casualsuit01"),"Emma":("long01","female_casualsuit01")}
report={"diagnostic_pass":False,"visual_acceptance":False,"collision_acceptance":False,"production_rig":False,"characters":{}}
review={1,185}
def save_report():
    (out/"report.json").write_text(json.dumps(report,indent=2))
save_report()
for role,names in roles.items():
    body=bpy.data.objects[role]
    rig=next(m.object for m in body.modifiers if m.type=="ARMATURE")
    assets=[bpy.data.objects[role+"."+n] for n in names]
    assert all(not o.hide_render and any(m.type=="ARMATURE" and m.object==rig for m in o.modifiers) for o in assets)
    update(1)
    refs={};samples={o.name:[] for o in assets};hist={};tri_hist={};max_motion={}
    for o in assets:
        p,t,polys,tri_poly,e=geom(o,True);l=np.linalg.norm(p[e[:,0]]-p[e[:,1]],axis=1)
        refs[o.name]=(p,polys,e,l,tri_keys(t,tri_poly))
        hist[o.name]=np.zeros(len(polys),dtype=np.int64)
        tri_hist[o.name]={}
        max_motion[o.name]=0.
    for f in range(1,186):
        update(f);bp,bt=geom(body);bb=tree(bp,bt)
        for o in assets:
            p,t,polys,tri_poly,current_edges=geom(o,True);ref,ref_polys,e,l,ref_keys=refs[o.name]
            if p.shape!=ref.shape or polys!=ref_polys or not np.array_equal(current_edges,e):
                report["topology_failure"]={"role":role,"object":o.name,"frame":f,"vertex_count":len(p),"reference_vertices":len(ref),"polygon_count":len(polys),"reference_polygons":len(ref_polys),"polygon_order_equal":polys==ref_polys,"edges_equal":bool(np.array_equal(current_edges,e))}
                save_report()
                print("GARMENT_HAIR_TOPOLOGY_FAILURE",json.dumps(report["topology_failure"]),flush=True)
                raise AssertionError("Evaluated mesh topology changed")
            keys=tri_keys(t,tri_poly)
            pairs=tree(p,t).overlap(bb)
            affected=np.unique([i for i,j in pairs]).astype(np.int64)
            affected_polys=np.unique(tri_poly[affected])
            hist[o.name][affected_polys]+=1
            # Identify a triangle by its polygon and vertex set, never its transient index.
            for key in tri_keys(t[affected],tri_poly[affected]):
                tri_hist[o.name][key]=tri_hist[o.name].get(key,0)+1
            length=np.linalg.norm(p[e[:,0]]-p[e[:,1]],axis=1)
            valid=l>1e-5
            assert valid.any()
            ratio=length[valid]/l[valid]
            max_motion[o.name]=max(max_motion[o.name],float(np.linalg.norm(p-ref,axis=1).max()))
            samples[o.name].append({"frame":f,"pairs":len(pairs),"asset_triangles":len(affected),"asset_polygons":len(affected_polys),"triangulation_changed":keys!=ref_keys,"edge_ratio_p95":float(np.percentile(ratio,95)),"edge_ratio_max":float(ratio.max()),"edge_ratio_min":float(ratio.min())})
    rows={}
    for o in assets:
        a=samples[o.name];peak=max(a,key=lambda r:r["pairs"]);review.add(peak["frame"])
        counts=hist[o.name];top=np.argsort(-counts,kind="stable")[:20]
        rows[o.name]={"vertices":len(refs[o.name][0]),"polygons":len(counts),"reference_triangles":len(refs[o.name][4]),"triangulation_changed_frames":sum(r["triangulation_changed"] for r in a),"total_pairs":sum(r["pairs"] for r in a),"peak_pairs":peak["pairs"],"peak_frame":peak["frame"],"frames_with_contacts":sum(r["pairs"]>0 for r in a),"baseline_frame1_pairs":a[0]["pairs"],"persistent_polygons":int(np.sum(counts==185)),"persistent_triangles":sum(v==185 for v in tri_hist[o.name].values()),"max_motion":max_motion[o.name],"max_edge_ratio":max(r["edge_ratio_max"] for r in a),"worst_persistent_polygons":[{"polygon":int(i),"frames":int(counts[i])} for i in top if counts[i]>0],"samples":a}
    report["characters"][role]=rows
    save_report()
    print("GARMENT_HAIR_ROLE",role,json.dumps({n:{k:v for k,v in r.items() if k!="samples"} for n,r in rows.items()}))
report["diagnostic_pass"]=True
report["limitations"]="Visible evaluated body versus official hair and clothing only; triangle contact may be intentional and is not signed penetration. Frame 1 is a reference, not a matched no-motion control. BVH uses native per-frame tessellation; counts can change due to tessellation alone. Persistent polygons use validated polygon order; persistent triangles use polygon and vertex identities. Edge ratios use actual mesh edges, excluding tessellation diagonals. No source mesh, action or weights modified. Visual review required."
save_report()
s.render.engine="CYCLES";s.cycles.device="CPU";s.cycles.samples=24;s.cycles.use_denoising=True
s.render.resolution_x=1280;s.render.resolution_y=720;s.render.resolution_percentage=100
s.render.image_settings.file_format="PNG"
for f in sorted(review):
    update(f);s.render.filepath=str(out/f"asset-review-{f:03d}.png");bpy.ops.render.render(write_still=True)
print("GARMENT_HAIR_REVIEW_FRAMES",json.dumps(sorted(review)))
