import bpy
from bpy.props import BoolProperty, FloatProperty, FloatVectorProperty, IntProperty, PointerProperty, EnumProperty
from . import display


MODES = [
    ('CAMERA', 'Camera Background', 'Place the board behind the scene in camera view'),
    ('VIEWPORT', 'Viewport Overlay', 'Show the board over the 3D view at adjustable opacity'),
]


def storyboard_poll(_self,scene):
    return bool(scene.get('sb_document'))


def animation_poll(_self,scene):
    return not scene.get('sb_document') and not scene.get('sb_preview')


class SB_OT_build_reference(bpy.types.Operator):
    bl_idname = 'storyboard.build_reference'
    bl_label = 'Refresh Reference Images'
    bl_description = 'Build packed snapshots including ink; refresh after storyboard edits'
    launch: BoolProperty(default=False, options={'HIDDEN'})
    mode: EnumProperty(items=MODES, default='CAMERA', options={'HIDDEN'})

    @classmethod
    def description(cls, _context, properties):
        if not properties.launch:
            return cls.bl_description
        if properties.mode == 'CAMERA':
            return 'Show the storyboard behind the animation in camera view as you play or scrub'
        return 'Show the storyboard over the 3D view as you play or scrub, including while you orbit'

    def execute(self,context):
        source = context.scene if self.launch else context.scene.sb_ref_source
        target = context.scene.sb_ref_target if self.launch else context.scene
        try:
            if target is None:
                raise ValueError('Choose the animation scene first')
            rows = display.build(context, source, target, self.mode if self.launch else None)
            if self.launch and context.window:
                context.window.scene = target
                for area in context.screen.areas:
                    if area.type == 'VIEW_3D':
                        if target.sb_ref_mode == 'CAMERA':
                            area.spaces.active.region_3d.view_perspective = 'CAMERA'
                        area.spaces.active.show_region_ui = True
            self.report({'INFO'}, f'{len(rows)} reference boards ready to play or scrub')
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc)); return {'CANCELLED'}


class SB_OT_toggle_reference(bpy.types.Operator):
    bl_idname = 'storyboard.toggle_reference'
    bl_label = 'Enable / Disable References'

    def execute(self,context):
        scene = context.scene
        try:
            if scene.sb_ref_enabled:
                display.detach_camera(scene)
                scene.sb_ref_enabled = False
            else:
                message = display.problem(scene)
                if message:
                    raise ValueError(message)
                display.configure(scene)
                scene.sb_ref_enabled = True
            display.apply(scene); display.tag_redraw()
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc)); return {'CANCELLED'}


class SB_OT_reference_camera_view(bpy.types.Operator):
    bl_idname = 'storyboard.reference_camera_view'
    bl_label = 'Show Camera View'

    def execute(self,context):
        for area in context.screen.areas:
            if area.type == 'VIEW_3D':
                area.spaces.active.region_3d.view_perspective = 'CAMERA'
        return {'FINISHED'}


class SB_OT_reference_range(bpy.types.Operator):
    bl_idname = 'storyboard.reference_range'
    bl_label = 'Set Timeline Range to Boards'
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        scene = context.scene
        message = display.problem(scene)
        if message:
            self.report({'ERROR'}, message)
            return {'CANCELLED'}
        rows = display.cache(scene)['boards']
        start = max(0, scene.sb_ref_start)
        scene.frame_start = start
        scene.frame_end = max(start, rows[-1]['end'] + scene.sb_ref_start - 2)
        return {'FINISHED'}


PROPERTIES = {
    'sb_ref_source': lambda: PointerProperty(name='Storyboard',type=bpy.types.Scene,poll=storyboard_poll),
    'sb_ref_target': lambda: PointerProperty(
        name='Animation Scene', type=bpy.types.Scene, poll=animation_poll,
        description='Choose an existing Blender scene in this file for the timed storyboard reference'),
    'sb_ref_mode': lambda: EnumProperty(name='Display', items=MODES, default='CAMERA', update=display.mode_update),
    'sb_ref_enabled': lambda: BoolProperty(default=False),
    'sb_ref_start': lambda: IntProperty(name='Start Frame',default=1,update=display.settings_update),
    'sb_ref_opacity': lambda: FloatProperty(name='Opacity',default=.35,min=0,max=1,update=display.settings_update),
    'sb_ref_offset': lambda: FloatVectorProperty(name='Offset',size=2,default=(0,0),soft_min=-1,soft_max=1,update=display.settings_update),
    'sb_ref_scale': lambda: FloatProperty(name='Scale',default=1,min=.01,soft_max=3,update=display.settings_update),
    'sb_ref_thumbnails': lambda: BoolProperty(name='Timeline Thumbnails',default=True,update=display.settings_update),
    'sb_ref_camera': lambda: PointerProperty(type=bpy.types.Object),
    'sb_ref_original_show': lambda: BoolProperty(),
}
CLASSES = (SB_OT_build_reference, SB_OT_toggle_reference, SB_OT_reference_camera_view, SB_OT_reference_range)


def register():
    from .ui import SB_PT_reference
    for name, factory in PROPERTIES.items():
        setattr(bpy.types.Scene,name,factory())
    for cls in CLASSES+(SB_PT_reference,):
        bpy.utils.register_class(cls)
    display.register()
    from . import viewport
    viewport.register()


def unregister():
    from .ui import SB_PT_reference
    from . import viewport
    viewport.unregister()
    display.unregister()
    for cls in reversed(CLASSES+(SB_PT_reference,)):
        bpy.utils.unregister_class(cls)
    for name in PROPERTIES:
        delattr(bpy.types.Scene,name)
