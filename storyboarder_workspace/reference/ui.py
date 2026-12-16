import bpy
from . import display, viewport


def draw_launch(layout,scene):
    box = layout.box()
    box.label(text='Reference While Animating')
    box.label(text='Blender scene to animate in')
    box.prop(scene, 'sb_ref_target', text='')
    for label, icon, mode in (('Set Camera Background', 'CAMERA_DATA', 'CAMERA'),
                              ('Set Viewport Overlay', 'IMAGE_DATA', 'VIEWPORT')):
        operation = box.operator('storyboard.build_reference', text=label, icon=icon)
        operation.launch = True
        operation.mode = mode


class SB_PT_reference(bpy.types.Panel):
    bl_label = 'Storyboard Reference'
    bl_idname = 'SB_PT_reference'
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'Storyboard'

    @classmethod
    def poll(cls,context):
        return not context.scene.get('sb_document') and not context.scene.get('sb_preview')

    def draw(self,context):
        layout = self.layout; scene = context.scene
        layout.prop(scene,'sb_ref_source')
        layout.prop(scene,'sb_ref_mode')
        layout.operator('storyboard.build_reference',icon='FILE_REFRESH')
        data = display.cache(scene)
        if not data:
            layout.label(text='Choose a storyboard to use as reference.')
            return
        layout.operator('storyboard.toggle_reference',text='Disable References' if scene.sb_ref_enabled else 'Enable References')
        message = display.problem(scene)
        if message:
            layout.label(text=message,icon='ERROR')
        elif scene.sb_ref_enabled:
            row = display.current(scene)
            layout.label(text=f'Reference: {row["name"]}' if row else 'Outside storyboard frame range',icon='IMAGE_DATA')
        else:
            layout.label(text='References disabled',icon='HIDE_ON')
        if scene.sb_ref_enabled and scene.sb_ref_mode == 'CAMERA' and not display.camera_slot(scene):
            layout.label(text='Choose a local camera and refresh.', icon='ERROR')
        layout.prop(scene,'sb_ref_start')
        if not message:
            layout.operator('storyboard.reference_range')
        layout.prop(scene,'sb_ref_opacity',slider=True)
        layout.prop(scene,'sb_ref_scale')
        layout.prop(scene,'sb_ref_offset')
        layout.prop(scene,'sb_ref_thumbnails')
        if scene.sb_ref_mode == 'CAMERA':
            layout.operator('storyboard.reference_camera_view')
        if scene.sb_ref_mode == 'VIEWPORT' and viewport.ERRORS.get(scene.name):
            layout.label(text='Viewport overlay could not draw', icon='ERROR')
        layout.label(text='Refresh after storyboard artwork edits.')
        if display.DRAW_ERRORS.get(scene.name):
            layout.label(text='Timeline display error: '+display.DRAW_ERRORS[scene.name],icon='ERROR')
