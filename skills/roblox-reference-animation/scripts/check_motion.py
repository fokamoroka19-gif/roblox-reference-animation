"""Blender background audit for rigid attachment and floor clearance. Never saves the scene."""
import argparse
import json
import math
import sys
import bpy

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--frames", type=int, nargs=2, required=True)
    parser.add_argument("--attach", nargs=2, action="append", default=[])
    parser.add_argument("--floor", type=float)
    parser.add_argument("--mesh", action="append", default=[])
    parser.add_argument("--tolerance", type=float, default=0.0001)
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    lo, hi = args.frames
    scene = bpy.context.scene
    if not scene.frame_start <= lo <= hi <= scene.frame_end:
        parser.error("Use an inclusive range inside scene playback")
    if bool(args.mesh) != (args.floor is not None) or not (args.attach or args.mesh):
        parser.error("Supply --attach ROOT CHILD or --floor Z with --mesh NAME")
    if not math.isfinite(args.tolerance) or args.tolerance < 0 or (args.mesh and not math.isfinite(args.floor)):
        parser.error("Invalid numeric threshold")
    for a,b in args.attach:
        if a == b:
            parser.error("Attachment requires two distinct objects")
    saved = scene.frame_current, scene.frame_subframe
    base = {}
    errors = []
    peak = 0.0
    clearance = math.inf
    try:
        for frame in range(lo, hi+1):
            scene.frame_set(frame)
            graph = bpy.context.evaluated_depsgraph_get()
            def get(name):
                return scene.objects[name].evaluated_get(graph)
            for a,b in args.attach:
                m = get(a).matrix_world.inverted() @ get(b).matrix_world
                if not all(math.isfinite(x) for row in m for x in row):
                    raise ValueError((frame,a,b,"non-finite transform"))
                ref = base.setdefault((a,b),m.copy())
                diff = max(abs(x-y) for r,s in zip(m,ref) for x,y in zip(r,s))
                peak = max(peak,diff)
                if diff > args.tolerance:
                    errors.append([frame,b,"relative_matrix",diff])
            for name in args.mesh:
                o = get(name)
                mesh = o.to_mesh()
                try:
                    world = o.matrix_world.copy()
                    z = min((world @ v.co).z for v in mesh.vertices) - args.floor
                finally:
                    o.to_mesh_clear()
                if not math.isfinite(z):
                    raise ValueError((frame,name,"invalid height"))
                clearance = min(clearance,z)
                if z < -args.tolerance:
                    errors.append([frame,name,"floor",z])
    finally:
        scene.frame_set(saved[0],subframe=saved[1])
    print(json.dumps(dict(frames=hi-lo+1,peak=peak,clearance=clearance if args.mesh else None,
                          violations=len(errors), examples=errors[:5])))
    if errors:
        raise RuntimeError("Motion audit failed")
if __name__ == "__main__":
    main()
