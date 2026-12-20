import bpy
from pathlib import Path
import tempfile
from mathutils import Vector
if not bpy.app.background or bpy.data.filepath:
    raise RuntimeError("Run in a fresh background Blender process without a project file.")

def bounds(obj):
    corners=[obj.matrix_world@Vector(p) for p in obj.bound_box]
    return [round(max(p[i] for p in corners)-min(p[i] for p in corners),6) for i in range(3)]
with tempfile.TemporaryDirectory() as tmp:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_cube_add(size=1)
    obj=bpy.context.object
    obj.scale=(0.020,0.010,0.003)
    bpy.context.view_layer.update()
    path=str(Path(tmp)/'coupon.glb')
    assert bpy.ops.export_scene.gltf(filepath=path,export_format='GLB',use_selection=True)=={'FINISHED'}
    bpy.ops.wm.read_factory_settings(use_empty=True)
    assert bpy.ops.import_scene.gltf(filepath=path)=={'FINISHED'}
    meshes=[o for o in bpy.context.scene.objects if o.type=='MESH']
    assert len(meshes)==1 and bounds(meshes[0])==[.02,.01,.003]
    print("Verified synthetic GLB extent in scene units:",bounds(meshes[0]),bpy.app.version_string)
