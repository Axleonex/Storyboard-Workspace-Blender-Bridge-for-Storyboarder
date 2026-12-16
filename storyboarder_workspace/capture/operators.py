import bpy
from bpy.props import PointerProperty
from ..host.workspace import document
from .render import capture_board

class SB_OT_capture(bpy.types.Operator):
    bl_idname = 'storyboard.capture'
    bl_label = 'Capture Staging Camera'
    bl_description = 'Capture the chosen staging camera once; later scene edits do not change this board'
    bl_options = {'REGISTER','UNDO'}
    @classmethod
    def poll(cls, context):
        return bool(context.scene.get('sb_document'))
    def execute(self, context):
        try:
            scene = context.scene
            capture_board(context, scene, document(scene), scene.sb_source_scene, scene.sb_source_camera)
            self.report({'INFO'}, 'Camera captured and embedded')
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'}, str(exc)); return {'CANCELLED'}

def camera_poll(self, obj):
    return obj.type == 'CAMERA'

def register_properties():
    bpy.types.Scene.sb_source_scene = PointerProperty(name='Staging Scene', type=bpy.types.Scene)
    bpy.types.Scene.sb_source_camera = PointerProperty(name='Staging Camera', type=bpy.types.Object, poll=camera_poll)

def unregister_properties():
    del bpy.types.Scene.sb_source_camera
    del bpy.types.Scene.sb_source_scene
