"""Blender module. Project chosen faces of a rest mesh from calibrated cameras."""
import bpy
from bpy_extras.object_utils import world_to_camera_view

def project(obj, cameras, select, atlas_size, layer="Paint", *, overwrite=False):
    """cameras maps a key to (camera, (x, y, width, height)) in top-left atlas pixels.
    select(polygon) returns a key per face. Coordinates refer to the current rest pose.
    The active scene render aspect must match each tile's aspect. No saving or rendering.
    """
    scene = bpy.context.scene
    bpy.context.view_layer.update()
    mesh = obj.data
    if obj.type != "MESH" or obj.mode != "OBJECT" or mesh.users != 1:
        raise ValueError("Use an independent mesh in Object mode")
    if mesh.uv_layers.get(layer) and not overwrite:
        raise ValueError("UV layer exists. Select a new name or explicitly overwrite")
    W,H = atlas_size
    r = scene.render
    aspect = r.resolution_x*r.pixel_aspect_x/(r.resolution_y*r.pixel_aspect_y)
    out = {}
    counts = {}
    for p in mesh.polygons:
        key = select(p)
        camera,(x,y,w,h) = cameras[key]
        if camera.data.type not in ("ORTHO","PERSP") or min(w,h)<=0 or min(x,y)<0 or x+w>W or y+h>H or abs(w/h-aspect)>1e-5:
            raise ValueError(("Invalid camera, bounds or aspect",key))
        counts[key] = counts.get(key,0)+1
        for li in p.loop_indices:
            v = mesh.vertices[mesh.loops[li].vertex_index]
            u,t,depth = world_to_camera_view(scene,camera,obj.matrix_world @ v.co)
            if depth<=0 or not (0<=u<=1 and 0<=t<=1):
                raise ValueError(("Outside view",key,p.index))
            out[li]=((x+u*w)/W,1-(y+(1-t)*h)/H)
    uv = mesh.uv_layers.get(layer) or mesh.uv_layers.new(name=layer)
    for i,coords in out.items():
        uv.data[i].uv=coords
    return counts
