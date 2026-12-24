"""Packed world-space reference snapshots and independent native tracing ink."""
from pathlib import Path
import tempfile
import uuid

import bpy
from bpy.app.handlers import persistent
from ..drawing.adapter import LEGACY_INK, PAINT_MODE, ink_data_blocks
from bpy.props import BoolProperty, FloatProperty, PointerProperty, StringProperty
from mathutils import Quaternion
from . import transform

from ..host.workspace import document, packed_image, show_board
from ..capture.render import render_boards


def _target_poll(_self, scene):
    return not scene.library and not scene.get('sb_document') and not scene.get('sb_preview')


def _source_poll(_self, scene):
    return bool(scene.get('sb_document'))


def _reference_settings(scene, _context):
    source = transform.source_for(scene)
    for obj in scene.objects:
        if source and obj.get('sb_project') != source.get('sb_project'):
            continue
        if obj.get('sb_role') == 'reference' and obj.get('sb_desk_transfer'):
            obj.color[3] = scene.sb_desk_reference_opacity
            obj.empty_display_size = obj.get('sb_base_display_size', 8) * scene.sb_desk_reference_scale
        elif obj.get('sb_role') == 'trace' and obj.get('sb_desk_transfer'):
            obj.scale = (scene.sb_desk_reference_scale,) * 3


def _canvas_areas(context):
    return [a for a in context.screen.areas if a.type == 'VIEW_3D'] if context.screen else []


def _front_view(context, location=(0, 0, 0), distance=10, rotation=None):
    # Identity view rotation looks down -Z, matching the native board XY plane.
    for area in _canvas_areas(context):
        space = area.spaces.active
        space.show_region_ui = True
        space.region_3d.view_perspective = 'ORTHO'
        space.region_3d.view_rotation = rotation or Quaternion((1, 0, 0, 0))
        space.region_3d.view_location = location
        space.region_3d.view_distance = distance
        area.tag_redraw()


def _exit_mode(context):
    if context.object and context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')


def send(context, all_boards=False, target=None, *, use_target_settings=False):
    """Create a new snapshot collection; never replace a source or target object."""
    source = context.scene
    project = document(source)
    if project.active is None:
        raise ValueError('Add a storyboard board before sending references')
    target = target or source.sb_desk_target
    if target is not None and not _target_poll(None, target):
        raise ValueError('Choose a separate editable 3D scene, or clear Target to create one')
    if context.window is None:
        raise ValueError('Open a Blender window before sending references')
    selected = project.active_id
    frame, subframe = source.frame_current, source.frame_subframe
    original_mode = context.object.mode if context.object else 'OBJECT'
    chosen = project.boards if all_boards else [project.active]
    images, objects = [], []
    collection = None
    new_target = False
    target_source = target.sb_desk_source if target else None
    try:
        # Rendering stays in source context. render_boards restores the active ID
        # in its finally block, including when a board render fails.
        with tempfile.TemporaryDirectory(prefix='storyboard-reference-') as folder:
            paths = render_boards(context, source, project, Path(folder), width=960,
                                  board_id=None if all_boards else selected)
            if (source.frame_current, source.frame_subframe) != (frame, subframe):
                source.frame_set(frame, subframe=subframe)
                from .playhead import clear_scrub
                clear_scrub(source)
            for board in chosen:
                image = packed_image(paths[board.id])
                image.name = 'Reference · ' + board.name
                images.append(image)
        if target is None:
            target = bpy.data.scenes.new('Storyboard References · ' + project.title)
            new_target = True
        owner = uuid.uuid4().hex
        collection = bpy.data.collections.new('Storyboard References · ' + project.title)
        collection['sb_desk_transfer'] = owner
        collection['sb_source_project'] = project.id
        target.collection.children.link(collection)
        settings = target if use_target_settings else source
        opacity = settings.sb_desk_reference_opacity
        scale = settings.sb_desk_reference_scale
        for i, (board, image) in enumerate(zip(chosen, images)):
            card = bpy.data.objects.new('Reference · ' + board.name, None)
            objects.append(card)
            card.empty_display_type = 'IMAGE'
            card.data = image
            card['sb_role'] = 'reference'
            card['sb_desk_transfer'] = owner
            card['sb_project'] = project.id
            card['sb_board'] = board.id
            card['sb_source_scene'] = source.name
            card['sb_reference_index'] = i
            card['sb_base_display_size'] = 8 * max(1, 1 / project.aspect)
            card.empty_display_size = card['sb_base_display_size'] * scale
            card.location = (i * (8 * scale + 1), 0, 0)
            card.color = (1, 1, 1, opacity)
            card.empty_image_depth = 'BACK'
            card.empty_image_side = 'DOUBLE_SIDED'
            card.show_empty_image_perspective = True
            card.show_empty_image_orthographic = True
            card.show_empty_image_only_axis_aligned = False
            collection.objects.link(card)
        target.sb_desk_source = source
        # Existing target reference settings are user-owned. A new scene starts
        # with the sending choices; this does not alter an existing collection.
        if new_target:
            target.sb_desk_reference_opacity = opacity
            target.sb_desk_reference_scale = scale
        _exit_mode(context)
        context.window.scene = target
        for obj in context.view_layer.objects:
            if obj.select_get():
                obj.select_set(False)
        objects[0].select_set(True)
        context.view_layer.objects.active = objects[0]
        _front_view(context, objects[0].location, 10)
        return collection
    except Exception:
        # Roll back only data created by this call, never a prior snapshot.
        if context.window.scene != source:
            _exit_mode(context)
            context.window.scene = source
        for obj in objects:
            bpy.data.objects.remove(obj, do_unlink=True)
        if collection is not None:
            bpy.data.collections.remove(collection)
        for image in images:
            bpy.data.images.remove(image)
        if new_target and target is not None:
            bpy.data.scenes.remove(target)
        elif target is not None:
            target.sb_desk_source = target_source
        show_board(context, source, document(source), selected)
        if original_mode == PAINT_MODE and context.object.mode != original_mode:
            bpy.ops.object.mode_set(mode=original_mode)
        raise


def _reference(context, board_id=''):
    scene = context.scene
    selected = context.view_layer.objects.active
    if selected and selected.get('sb_role') == 'trace':
        selected = scene.objects.get(selected.get('sb_reference', ''))
    if selected and selected.get('sb_role') == 'reference' and selected.get('sb_desk_transfer'):
        if scene.sb_desk_source and not transform.is_reference(scene.sb_desk_source, selected):
            raise ValueError('Select a board image from the linked storyboard')
        if not board_id or selected.get('sb_board') == board_id:
            return selected
    source = scene.sb_desk_source
    if source is None:
        raise ValueError('Select a storyboard reference card, or send a board from the Desk first')
    project = document(source)
    wanted = board_id or project.active_id
    candidates = [obj for obj in scene.objects if obj.get('sb_role') == 'reference'
                  and obj.get('sb_board') == wanted and obj.get('sb_project') == project.id]
    if not candidates:
        raise ValueError('That board has no reference card here; send it to this scene first')
    return candidates[-1]


def _paint_state(scene):
    paint = scene.tool_settings.gpencil_paint
    if LEGACY_INK:
        return paint.brush if paint else None
    reference = paint.brush_asset_reference if paint else None
    return ({name: getattr(reference, name) for name in (
        'asset_library_type', 'asset_library_identifier', 'relative_asset_identifier')}
        if reference and paint.brush else None)


def _restore_paint(context, state, tool=''):
    if context.mode != PAINT_MODE:
        return
    areas = _canvas_areas(context)
    if not areas:
        return
    area = max(areas, key=lambda item: item.width * item.height)
    region = next((item for item in area.regions if item.type == 'WINDOW'), None)
    if region is None:
        return
    with context.temp_override(area=area, region=region):
        if tool:
            bpy.ops.wm.tool_set_by_id(name=tool)
        if LEGACY_INK:
            context.scene.tool_settings.gpencil_paint.brush = state
        elif state and _paint_state(context.scene) != state:
            bpy.ops.brush.asset_activate(**state)


def _scene_state(scene, view_layer):
    settings = scene.tool_settings
    return {'scene': scene, 'layer': view_layer, 'active': view_layer.objects.active,
            'selected': [obj for obj in view_layer.objects if obj.select_get(view_layer=view_layer)],
            'frame': scene.frame_current, 'subframe': scene.frame_subframe,
            'placement': settings.gpencil_stroke_placement_view3d,
            'axis': settings.gpencil_sculpt.lock_axis, 'source': scene.sb_desk_source,
            'paint': _paint_state(scene)}


def _restore_scene_state(state):
    scene, layer = state['scene'], state['layer']
    scene.frame_set(state['frame'], subframe=state['subframe'])
    scene.tool_settings.gpencil_stroke_placement_view3d = state['placement']
    scene.tool_settings.gpencil_sculpt.lock_axis = state['axis']
    scene.sb_desk_source = state['source']
    for obj in layer.objects:
        obj.select_set(obj in state['selected'], view_layer=layer)
    layer.objects.active = state['active']


def _trace_card(context, board_id, created):
    card = _reference(context, board_id)
    _exit_mode(context)
    store = ink_data_blocks()
    data = store.new('Storyboard Trace')
    created['drawing'] = data
    layer = data.layers.new('Trace', set_active=True)
    layer.frames.new(1)
    if LEGACY_INK:
        layer.use_lights = False
    obj = bpy.data.objects.new('Trace · ' + card.name.removeprefix('Reference · '), data)
    collection = card.users_collection[0]
    created['object'] = obj
    collection.objects.link(obj)
    obj['sb_role'] = 'trace'
    obj['sb_desk_transfer'] = card['sb_desk_transfer']
    obj['sb_project'] = card['sb_project']
    obj['sb_board'] = card['sb_board']
    obj['sb_reference'] = card.name
    obj.parent = card
    obj.location = (0, 0, .05)
    scale = card.empty_display_size / card.get('sb_base_display_size', 8)
    obj.scale = (scale,) * 3
    material = bpy.data.materials.new('Storyboard Trace Ink')
    created['material'] = material
    bpy.data.materials.create_gpencil_data(material)
    material.grease_pencil.color = (.025, .025, .025, 1)
    data.materials.append(material)
    for other in context.view_layer.objects:
        if other.select_get():
            other.select_set(False)
    obj.select_set(True)
    context.view_layer.objects.active = obj
    context.scene.frame_set(1)
    context.view_layer.update()
    context.scene.tool_settings.gpencil_stroke_placement_view3d = 'ORIGIN'
    context.scene.tool_settings.gpencil_sculpt.lock_axis = 'AXIS_Z'
    _front_view(context, card.matrix_world.translation, 10 * scale,
                card.matrix_world.to_quaternion())
    # Native ink remains useful in background qualification and when no canvas
    # is open. Enter paint only with a proper VIEW_3D window region.
    areas = _canvas_areas(context)
    if areas:
        area = max(areas, key=lambda a: a.width * a.height)
        region = next((r for r in area.regions if r.type == 'WINDOW'), None)
        if region:
            from .operators import activate_tool
            with context.temp_override(area=area, region=region):
                activate_tool(context, 'DRAW')
    return obj


def trace(context, board_id=''):
    """Publish reference and independent ink together, or restore the caller."""
    if context.window is None:
        raise ValueError('Open a Blender window before tracing a reference')
    origin = _scene_state(context.scene, context.view_layer)
    mode = context.object.mode if context.object else 'OBJECT'
    tool = context.workspace.tools.from_space_view3d_mode(PAINT_MODE, create=False)
    original_tool = tool.idname if tool else ''
    target = context.scene.sb_desk_target if context.scene.get('sb_document') else None
    # A successful internal send also changes selection and the source binding
    # on an existing destination. Those changes are part of this transaction.
    destinations = [_scene_state(target, layer) for layer in target.view_layers] if target else []
    views = [(area.spaces.active, area.spaces.active.region_3d.view_perspective,
              area.spaces.active.region_3d.view_rotation.copy(),
              area.spaces.active.region_3d.view_location.copy(),
              area.spaces.active.region_3d.view_distance, area.spaces.active.show_region_ui)
             for area in _canvas_areas(context)]
    created = {}
    sent = None
    sent_scene = None
    sent_objects, sent_images = [], []
    try:
        if context.scene.get('sb_document'):
            sent = send(context)
            sent_scene = context.scene
            sent_objects = list(sent.objects)
            sent_images = [obj.data for obj in sent_objects]
        return _trace_card(context, board_id, created)
    except Exception as failure:
        # Restore an existing destination's brush while its temporary trace
        # still supplies native paint context, before removing that object.
        brush_errors = []
        if destinations and context.scene == target:
            try:
                _restore_paint(context, destinations[0]['paint'])
            except Exception as exc:
                brush_errors.append(str(exc))
        _exit_mode(context)
        # Journal only resources allocated by this operation. Never infer
        # ownership from a global before/after datablock difference.
        if created.get('object') is not None:
            bpy.data.objects.remove(created['object'], do_unlink=True)
        if created.get('drawing') is not None:
            store = ink_data_blocks()
            store.remove(created['drawing'])
        if created.get('material') is not None:
            bpy.data.materials.remove(created['material'])
        if sent is not None:
            for obj in sent_objects:
                bpy.data.objects.remove(obj, do_unlink=True)
            bpy.data.collections.remove(sent)
            for image in sent_images:
                bpy.data.images.remove(image)
            if target is None:
                context.window.scene = origin['scene']
                bpy.data.scenes.remove(sent_scene)
        for destination in destinations:
            _restore_scene_state(destination)
        context.window.scene = origin['scene']
        context.window.view_layer = origin['layer']
        _restore_scene_state(origin)
        if mode != 'OBJECT' and context.object:
            bpy.ops.object.mode_set(mode=mode)
        try:
            _restore_paint(context, origin['paint'], original_tool)
        except Exception as exc:
            brush_errors.append(str(exc))
        for space, perspective, rotation, location, distance, show_ui in views:
            space.region_3d.view_perspective = perspective
            space.region_3d.view_rotation = rotation
            space.region_3d.view_location = location
            space.region_3d.view_distance = distance
            space.show_region_ui = show_ui
        if brush_errors:
            raise RuntimeError(str(failure) + '; brush restoration failed: ' + '; '.join(brush_errors)) from failure
        raise


class SB_OT_desk_send(bpy.types.Operator):
    bl_idname = 'storyboard.desk_send'
    bl_label = 'Add Board Images to Scene'
    bl_options = {'REGISTER', 'UNDO'}
    all_boards: BoolProperty(name='All boards', default=False, options={'HIDDEN', 'SKIP_SAVE'})

    @classmethod
    def description(cls, _context, properties):
        if properties.all_boards:
            return 'Place separate still copies side by side in the 3D scene. Moving them leaves the Desk unchanged'
        return 'Add a separate still copy to the 3D scene. Moving it leaves the Desk unchanged'

    @classmethod
    def poll(cls, context):
        return transform.SB_OT_transform.poll(context)

    def execute(self, context):
        current = context.scene
        source = transform.source_for(current)
        try:
            if current == source:
                send(context, self.all_boards)
            else:
                if current.library or context.mode != 'OBJECT':
                    raise ValueError('Switch to Object Mode in a local 3D scene before adding board images')
                # Render from the original scene, then return to the current viewport.
                try:
                    context.window.scene = source
                    send(context, self.all_boards, target=current, use_target_settings=True)
                finally:
                    if context.window.scene != current:
                        context.window.scene = current
            self.report({'INFO'}, f'Board images added to {context.scene.name}')
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}


def trace_on_board(context):
    """Use the same board resolution, drawing recovery and pen as Desk Draw."""
    from .operators import activate_board_tool
    from ..host.workspace import assert_target

    activate_board_tool(context, 'DRAW', follow_timeline=True)
    scene = context.scene
    ink = assert_target(context, scene, document(scene))
    layers = ink.data.layers
    layer = layers.get('Trace')
    if layer is not None and (layer.hide or layer.lock):
        raise ValueError('Show and unlock the Trace layer before tracing')
    if layer is None:
        layer = layers.new('Trace', set_active=True)
        if LEGACY_INK:
            layer.use_lights = False
    if not layer.frames:
        layer.frames.new(1)
    layers.active = layer
    ink.data.update_tag()
    return ink


class SB_OT_desk_trace(bpy.types.Operator):
    bl_idname = 'storyboard.desk_trace'
    bl_label = 'Trace with Grease Pencil'
    in_scene: BoolProperty(name='Trace in 3D Scene', default=False, options={'HIDDEN', 'SKIP_SAVE'})
    bl_options = {'REGISTER', 'UNDO'}
    board_id: StringProperty(options={'HIDDEN'})

    @classmethod
    def poll(cls, context):
        return bool(context.scene and (context.scene.get('sb_document') or context.scene.sb_desk_source))

    @classmethod
    def description(cls, context, properties):
        if properties.in_scene or not context.scene.get('sb_document'):
            return 'Draw on an independent Grease Pencil object in the 3D scene. Return using the Desk header'
        return 'Stay in the Desk and draw on the current board using its separate Trace layer'

    def execute(self, context):
        try:
            if context.scene.get('sb_document') and not self.in_scene:
                ink = trace_on_board(context)
                self.report({'INFO'}, f'{ink.name}: drawing on the Trace layer')
                return {'FINISHED'}
            obj = trace(context, self.board_id)
            self.report({'INFO'}, f'{obj.name}: drawing on a separate Trace layer')
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}


_RELOADED_TRANSFER_PROJECTS = set()
_RELOAD_MESSAGE = 'Blender 4.3 may crash returning to a storyboard after reopening in the same session. Save your work and reopen the file in a fresh Blender session.'


@persistent
def _track_transfer_reload(_):
    for scene in bpy.data.scenes:
        source = scene.sb_desk_source
        if source and source.get('sb_project'):
            _RELOADED_TRANSFER_PROJECTS.add(source['sb_project'])


class SB_OT_desk_return(bpy.types.Operator):
    bl_idname = 'storyboard.desk_return'
    bl_label = 'Return to Storyboard Desk'

    @classmethod
    def poll(cls, context):
        return bool(context.scene and context.scene.sb_desk_source)

    def execute(self, context):
        source = context.scene.sb_desk_source
        if source is None or not source.get('sb_document'):
            self.report({'ERROR'}, 'The source storyboard is missing; open its saved .blend')
            return {'CANCELLED'}
        if source.get('sb_project') in _RELOADED_TRANSFER_PROJECTS:
            self.report({'ERROR'}, _RELOAD_MESSAGE)
            return {'CANCELLED'}
        _exit_mode(context)
        context.window.scene = source
        from .workspace import open_desk
        open_desk(context)
        context.window.scene = source
        project = document(source)
        show_board(context, source, project, project.active_id, scrub=True, allow_missing_ink=True)
        from .operators import sync_details
        sync_details(source, project=project)
        return {'FINISHED'}


CLASSES = (SB_OT_desk_send, SB_OT_desk_trace, SB_OT_desk_return)


def _image_poll(scene, obj):
    return transform.is_reference(scene, obj)


PROPERTIES = {
    'sb_storyboard_scale': lambda: FloatProperty(
        name='Scale', description='Resize every board and the camera framing together',
        min=.01, soft_max=10, max=100, default=1, options=set(),
        get=transform.get_scale, set=transform.set_scale),
    'sb_transform_reference': lambda: PointerProperty(
        name='Board Image', type=bpy.types.Object, poll=_image_poll,
        description='Pick a 3D copy to match when the board images face different ways'),
    'sb_desk_target': lambda: PointerProperty(
        name='3D Scene', type=bpy.types.Scene, poll=_target_poll,
        description='Choose where to place the board images or tracing. Leave blank to create a scene'),
    'sb_desk_source': lambda: PointerProperty(name='Storyboard source', type=bpy.types.Scene, poll=_source_poll,
        description='Choose the original storyboard to control from this scene'),
    'sb_desk_reference_opacity': lambda: FloatProperty(
        name='Reference opacity', description='Set how visible the still board images are',
        default=.45, min=0, max=1, update=_reference_settings),
    'sb_desk_reference_scale': lambda: FloatProperty(
        name='Reference scale', description='Set the size of the still board images in the 3D scene',
        default=1, min=.01, soft_max=4, update=_reference_settings),
}


def register():
    for name, factory in PROPERTIES.items():
        setattr(bpy.types.Scene, name, factory())
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    if bpy.app.version[:2] == (4, 3) and _track_transfer_reload not in bpy.app.handlers.load_pre:
        bpy.app.handlers.load_pre.append(_track_transfer_reload)


def unregister():
    if _track_transfer_reload in bpy.app.handlers.load_pre:
        bpy.app.handlers.load_pre.remove(_track_transfer_reload)
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
    for name in PROPERTIES:
        delattr(bpy.types.Scene, name)
