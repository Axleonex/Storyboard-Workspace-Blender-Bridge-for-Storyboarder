"""Native storyboard controls; pen, text input and keyboard stay in Blender."""
import bpy
from ..drawing.adapter import PAINT_MODE, brush_kind
from ..host.workspace import document
from ..persistence.save import label
from .playhead import active as timeline_board, playing
from .workspace import is_desk, canvas_area
from . import transform


def _available(name):
    try:
        category, operator = name.split('.')
        getattr(getattr(bpy.ops, category), operator).get_rna_type()
        return True
    except (AttributeError, RuntimeError):
        return False


def _button(layout, name, **kwargs):
    return layout.operator(name, **kwargs) if _available(name) else None


def _drawing_brush(context):
    if not context.object or context.object.mode != PAINT_MODE:
        return None
    paint = getattr(context.tool_settings, 'gpencil_paint', None)
    return paint.brush if paint else None


def _board_position(scene, project):
    selected = timeline_board(scene) or project.active_id
    return next(((index, board) for index, board in enumerate(project.boards) if board.id == selected), None)


class DeskPanel:
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'Desk'

    @classmethod
    def poll(cls, context):
        return is_desk(context)


class SB_PT_desk(DeskPanel, bpy.types.Panel):
    bl_label = 'Storyboard Desk'
    bl_idname = 'SB_PT_desk'
    bl_order = -10

    def draw(self, context):
        layout = self.layout
        scene = context.scene
        if scene.get('sb_preview'):
            layout.operator('storyboard.return_to_boards', icon='BACK')
            return
        if not scene.get('sb_document'):
            if getattr(scene, 'sb_desk_source', None):
                layout.label(text='3D Scene References', icon='SCENE_DATA')
                row = layout.row()
                row.scale_y = 1.3
                row.operator('storyboard.desk_return', text='Back to Desk', icon='BACK')
                layout.label(text='Use the Storyboard tab')
                layout.label(text='for transforms and tracing.')
                return
            layout.label(text='Make your next sequence here.')
            layout.operator('storyboard.new', text='New storyboard', icon='ADD')
            layout.operator('storyboard.import_scene', text='Import Storyboarder scene', icon='IMPORT')
            _button(layout, 'storyboard.desk_return', text='Return to storyboard', icon='BACK')
            return
        try:
            project = document(scene)
            layout.label(text=project.title, icon='GREASEPENCIL')
            layout.label(text='3D tools → Storyboard tab')
            layout.operator('storyboard.preview', text='Playback', icon='PLAY')
            _button(layout, 'storyboard.desk_refresh', text='Refresh thumbnails', icon='FILE_REFRESH')
        except Exception as exc:
            layout.label(text=str(exc), icon='ERROR')


class SB_PT_desk_settings(DeskPanel, bpy.types.Panel):
    bl_label = 'Settings'
    bl_idname = 'SB_PT_desk_settings'
    bl_parent_id = 'SB_PT_desk'
    bl_options = {'DEFAULT_CLOSED'}

    @classmethod
    def poll(cls, context):
        return is_desk(context) and bool(context.scene.get('sb_document'))

    def draw(self, context):
        self.layout.prop(context.scene, 'sb_desk_disable_timeline_display')


def draw_ink_recovery(layout, scene, project):
    from ..drawing.adapter import MissingDrawing, drawing_object

    if playing(scene):
        return
    board = project.active
    if not board:
        return
    try:
        drawing_object(scene, project, board)
        return
    except MissingDrawing:
        box = layout.box()
    except ValueError:
        box = layout.box()
        box.label(text='Check drawing in Outliner', icon='ERROR')
        box.label(text=board.object_name)
        return
    box.label(text=f'No sketch on {board.name}', icon='GREASEPENCIL')
    op = box.operator('storyboard.create_blank_drawing', icon='ADD')
    op.project_id = project.id
    op.board_id = board.id
    op.follow_timeline = False
    box.label(text='Or click Draw to sketch.')


class SB_PT_desk_drawing(DeskPanel, bpy.types.Panel):
    bl_label = 'Drawing tools'
    bl_idname = 'SB_PT_desk_drawing'
    bl_parent_id = 'SB_PT_desk'

    @classmethod
    def poll(cls, context):
        return is_desk(context) and bool(context.scene.get('sb_document'))

    def draw(self, context):
        layout = self.layout
        row = layout.row(align=True)
        row.operator('storyboard.desk_tool', text='Draw', icon='GREASEPENCIL').action = 'DRAW'
        erase = row.row(align=True)
        if not playing(context.scene):
            from .filmstrip import timeline_snapshot
            from .operators import drawing_target
            from ..drawing.adapter import can_create_blank

            try:
                snapshot, _ = timeline_snapshot(context.scene)
                target = drawing_target(context.scene, snapshot, True)
                erase.enabled = bool(target and not can_create_blank(snapshot, target))
            except ValueError:
                erase.enabled = False
        erase.operator('storyboard.desk_tool', text='Erase', icon='BRUSH_DATA').action = 'ERASE'
        row.operator('storyboard.desk_fit', text='Fit', icon='VIEW_CAMERA')
        layout.operator('storyboard.desk_select_active', icon='RESTRICT_SELECT_OFF')
        obj = context.object
        if (obj and obj.get('sb_role') == 'ink' and not playing(context.scene)
                and len(obj.data.layers) > 1):
            layout.prop_search(obj.data.layers, 'active', obj.data, 'layers', text='Layer')
        brush = _drawing_brush(context)
        if brush:
            layout.label(text=brush.name)
            row = layout.row(align=True)
            size = 'size'
            if hasattr(brush, 'unprojected_size') and brush.use_locked_size == 'SCENE' and brush_kind(brush) == 'DRAW':
                size = 'unprojected_size'
            row.prop(brush, size, text='Size')
            row.prop(brush, 'use_pressure_size', text='', icon='STYLUS_PRESSURE')
            row = layout.row(align=True)
            row.prop(brush, 'strength', text='Strength', slider=True)
            row.prop(brush, 'use_pressure_strength', text='', icon='STYLUS_PRESSURE')
            obj = context.object
            material = obj.active_material
            if material and material.is_grease_pencil and brush_kind(brush) == 'DRAW':
                layout.prop(material.grease_pencil, 'color', text='Ink')
        else:
            layout.label(text='Choose Draw to use native pen input.')
        layout.prop(context.space_data.overlay, 'show_overlays', text='Show guides')


class SB_PT_desk_details(DeskPanel, bpy.types.Panel):
    bl_label = 'Board'
    bl_idname = 'SB_PT_desk_details'
    bl_parent_id = 'SB_PT_desk'
    bl_order = -5

    @classmethod
    def poll(cls, context):
        return is_desk(context) and bool(context.scene.get('sb_document'))

    def draw(self, context):
        layout = self.layout
        scene = context.scene
        try:
            project = document(scene)
            position = _board_position(scene, project)
            if position is None:
                layout.label(text='Add a board to start.')
                layout.operator('storyboard.add', text='Add board', icon='ADD')
                return
            index, board = position
            can_edit = not playing(scene)
            has_previous = index > 0
            has_next = index + 1 < len(project.boards)

            row = layout.row(align=True)
            previous = row.row(align=True)
            previous.enabled = has_previous and can_edit
            previous_board = previous.operator('storyboard.select', text='', icon='TRIA_LEFT')
            previous_board.board_id = project.boards[max(0, index-1)].id
            previous_board.seek_timeline = True
            count = row.row()
            count.alignment = 'CENTER'
            count.label(text=f'Board {index+1} of {len(project.boards)}')
            following = row.row(align=True)
            following.enabled = has_next and can_edit
            next_board = following.operator('storyboard.select', text='', icon='TRIA_RIGHT')
            next_board.board_id = project.boards[min(len(project.boards)-1, index+1)].id
            next_board.seek_timeline = True
            draw_ink_recovery(layout, scene, project)

            if can_edit and scene.sb_desk_loaded_board != project.id + ':' + board.id:
                layout.operator('storyboard.desk_refresh_details', text='Refresh Board Details', icon='FILE_REFRESH')
            else:
                prefix = 'sb_desk_' if can_edit else 'sb_desk_preview_'
                details = layout.column(align=True)
                details.enabled = can_edit
                details.prop(scene, prefix + 'name', text='Name')
                details.label(text='Duration')
                details.prop(scene, prefix + 'duration')
                details.prop(scene, prefix + 'duration_frames')
                details.separator()
                details.prop(scene, prefix + 'notes', text='Notes')
                details.prop(scene, prefix + 'dialogue')
                details.prop(scene, 'sb_desk_auto_apply_text')
                apply = details.row()
                apply.enabled = can_edit and (
                    (scene.sb_desk_name.strip() or 'Untitled board') != board.name
                    or scene.sb_desk_notes != board.notes or scene.sb_desk_dialogue != board.dialogue)
                apply.operator('storyboard.desk_apply_details', text='Apply Text Edits', icon='CHECKMARK')
                if apply.enabled:
                    details.label(text='Text edits pending', icon='INFO')

            layout.separator()
            actions = layout.column(align=True)
            actions.enabled = can_edit
            row = actions.row(align=True)
            row.operator('storyboard.add', text='Add board', icon='ADD')
            row.operator('storyboard.duplicate', text='Duplicate', icon='DUPLICATE')
            row = actions.row(align=True)
            back = row.row(align=True)
            back.enabled = has_previous
            back.operator('storyboard.move', text='Move Back').delta = -1
            forward = row.row(align=True)
            forward.enabled = has_next
            forward.operator('storyboard.move', text='Move Forward').delta = 1
            delete = actions.row()
            delete.enabled = len(project.boards) > 1
            delete.operator_context = 'INVOKE_DEFAULT'
            delete.operator('storyboard.desk_delete', text='Delete entire board', icon='TRASH')
        except Exception as exc:
            layout.label(text=str(exc), icon='ERROR')


def _draw_trace_layers(layout, context):
    """Show the board's actual Grease Pencil layer, shared with Drawing tools."""
    scene = context.scene
    ink = context.object
    if playing(scene):
        layout.label(text='Pause to switch layers.')
        return
    if (not ink or ink.get('sb_role') != 'ink' or ink.get('sb_project') != scene.get('sb_project')
            or ink.get('sb_board') != scene.get('sb_indicator')):
        layout.label(text='Select the board to draw.')
        return
    layers = ink.data.layers
    if len(layers) < 2:
        layout.label(text='Ink stays on this board.')
        return
    # A single click for the standard pair. Keep renamed and additional layers
    # accessible through the native picker, including on legacy Grease Pencil.
    if (len(layers) == 2 and layers.get('Ink') and layers.get('Trace')
            and _available('grease_pencil.layer_active') and bpy.ops.grease_pencil.layer_active.poll()):
        row = layout.row(align=True)
        row.operator_context = 'EXEC_DEFAULT'
        for name in ('Ink', 'Trace'):
            button = row.operator('grease_pencil.layer_active', text=name, depress=layers.active == layers[name])
            button.layer = layers.find(name)
        layout.label(text='Ink is your original layer.')
    else:
        layout.prop_search(layers, 'active', ink.data, 'layers', text='Layer')


class StoryboardPanel:
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'Storyboard'

    @classmethod
    def poll(cls, context):
        return bool(transform.source_for(context.scene))


class SB_PT_timeline_cards(StoryboardPanel, bpy.types.Panel):
    bl_label = 'Timeline Cards Display'
    bl_idname = 'SB_PT_timeline_cards'

    def draw(self, context):
        source = transform.source_for(context.scene)
        row = self.layout.row()
        row.prop(source, 'sb_show_desk_cards')
        row.prop(source, 'sb_show_standard_cards')
        if source.sb_show_standard_cards and not context.workspace.get('sb_desk'):
            timelines = [a for a in context.screen.areas if a.type == 'DOPESHEET_EDITOR'
                         and a.spaces.active.mode == 'TIMELINE']
            if not timelines:
                self.layout.label(text='Open a Timeline editor', icon='INFO')
            elif all(a.height < 80 * context.preferences.system.ui_scale for a in timelines):
                self.layout.label(text='Drag Timeline edge up', icon='INFO')
        if source.sb_show_standard_cards or source.sb_show_desk_cards:
            from .filmstrip import CACHE
            if not source.get(CACHE) or source.get('sb_desk_cache_stale'):
                self.layout.operator('storyboard.desk_refresh', icon='FILE_REFRESH')


class SB_PT_storyboard_transform(StoryboardPanel, bpy.types.Panel):
    bl_label = 'Storyboard Transform'
    bl_idname = 'SB_PT_storyboard_transform'

    def draw(self, context):
        layout = self.layout
        scene = transform.source_for(context.scene)
        linked = scene != context.scene
        try:
            root = transform.root_for(scene)
        except ValueError as exc:
            layout.label(text=str(exc), icon='ERROR')
            return
        layout.label(text=scene.name, icon='SCENE_DATA')
        layout.label(text='Original boards and camera')
        if scene.library or playing(scene) or (context.screen and context.screen.is_animation_playing):
            layout.label(text='Read-only storyboard' if scene.library else 'Pause to edit the transform.')
            layout = layout.column()
            layout.enabled = False

        def action(row, key, title):
            row.operator('storyboard.transform_desk', text=title).action = key

        action(layout, 'FRONT', 'Stand Upright (90°)')
        row = layout.row(align=True)
        action(row, 'SIDE', 'Face Right')
        action(row, 'FLAT', 'Lay Flat')
        if root:
            fields = layout.column(align=True)
            fields.prop(root, 'location', text='Position')
            fields.prop(root, 'rotation_euler', text='Rotation')
            fields.prop(scene, 'sb_storyboard_scale')
            action(layout, 'RESET', 'Reset Transform')
        else:
            action(layout, 'ENABLE', 'Move, Rotate and Scale')
        if linked:
            action(layout, 'VIEW', 'Inspect in 3D')
        else:
            area = context.area if context.area and context.area.type == 'VIEW_3D' else canvas_area(context)
            in_camera = area and area.spaces.active.region_3d.view_perspective == 'CAMERA'
            action(layout, 'VIEW', 'Inspect in 3D' if in_camera else 'View Through Camera')
        box = layout.box()
        box.label(text='Copy angle from image')
        box.prop(scene, 'sb_transform_reference', text='')
        action(box, 'MATCH', 'Match 3D Rotation')


class SB_PT_scene_references(StoryboardPanel, bpy.types.Panel):
    bl_label = '3D Scene References'
    bl_idname = 'SB_PT_scene_references'

    def draw(self, context):
        layout = self.layout
        scene = context.scene
        source = transform.source_for(scene)
        if source == scene:
            layout.prop(scene, 'sb_desk_target', text='Scene')
            if not scene.sb_desk_target:
                layout.label(text='Blank creates a scene.')
        else:
            layout.label(text='Add copies here', icon='IMAGE_DATA')
        for all_boards, text, icon in ((False, 'Add Board Image', 'IMAGE_DATA'),
                                       (True, 'Add All Board Images', 'DUPLICATE')):
            layout.operator('storyboard.desk_send', text=text, icon=icon).all_boards = all_boards
        layout.prop(scene, 'sb_desk_reference_opacity', text='Opacity')
        layout.prop(scene, 'sb_desk_reference_scale', text='Reference Scale')
        if source != scene:
            try:
                cards = transform.group_for(context, source)
                root = transform.root_for(source)
            except ValueError as exc:
                import textwrap
                width = context.region.width if context.region else 220
                for line in textwrap.wrap(str(exc), max(16, int(width/8) - 3)):
                    layout.label(text=line)
                return
            follows = root and all(o.parent == root for o in cards)
            layout.label(text=f'{len(cards)} images in this row' if len(cards) > 1 else 'One board image')
            if follows:
                layout.label(text='Follows storyboard', icon='LINKED')
                layout.operator('storyboard.transform_desk', text='Unlink Board Images').action = 'UNLINK'
            else:
                layout.label(text='Independent copies')
                layout.operator('storyboard.transform_desk', text='Match Storyboard Transform').action = 'LINK'



class SB_PT_drawing_layers(StoryboardPanel, bpy.types.Panel):
    bl_label = 'Drawing & Layers'
    bl_idname = 'SB_PT_drawing_layers'
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        scene = context.scene
        if scene.get('sb_document'):
            layout.label(text='Original board')
            layout.operator('storyboard.desk_trace', text='Draw on Trace Layer',
                            icon='GREASEPENCIL').in_scene = False
            _draw_trace_layers(layout, context)
            layout.separator()
        else:
            layout.label(text='Draw on a 3D copy')
            if not scene.sb_desk_source:
                layout.label(text='Add a board image first.')
                return
            if context.object and context.object.get('sb_role') == 'trace':
                data = context.object.data
                layout.prop_search(data.layers, 'active', data, 'layers', text='Layer')
        layout.operator('storyboard.desk_trace', text='Trace in 3D Scene', icon='GREASEPENCIL').in_scene = True
        if not scene.get('sb_document'):
            layout.operator('storyboard.desk_return', text='Back to Desk', icon='BACK')


class SB_PT_desk_exchange(DeskPanel, bpy.types.Panel):
    bl_label = 'Import / capture / export'
    bl_idname = 'SB_PT_desk_exchange'
    bl_parent_id = 'SB_PT_desk'
    bl_options = {'DEFAULT_CLOSED'}

    @classmethod
    def poll(cls, context):
        return is_desk(context) and bool(context.scene.get('sb_document'))

    def draw(self, context):
        layout = self.layout
        row = layout.row(align=True)
        row.operator('storyboard.new', text='New', icon='ADD')
        row.operator('storyboard.import_scene', text='Import', icon='IMPORT')
        layout.prop(context.scene, 'sb_source_scene')
        layout.prop(context.scene, 'sb_source_camera')
        layout.operator('storyboard.capture', text='Capture camera', icon='RENDER_STILL')
        from ..host.board_operators import draw_export_copy
        draw_export_copy(layout, context)
        if document(context.scene).source_path:
            layout.operator('storyboard.write_source_board', icon='FILE_TICK')


class SB_PT_desk_saving(DeskPanel, bpy.types.Panel):
    bl_label = 'Saving'
    bl_idname = 'SB_PT_desk_saving'
    bl_parent_id = 'SB_PT_desk'
    bl_order = 100

    @classmethod
    def poll(cls, context):
        return is_desk(context) and bool(context.scene.get('sb_document'))

    def draw(self, context):
        from .folder_save import draw_folder_save

        scene = context.scene
        self.layout.label(text=label(scene), icon='FILE_BLEND')
        self.layout.operator('storyboard.save', text='Save .blend', icon='FILE_TICK')
        try:
            draw_folder_save(self.layout, scene, document(scene))
        except (ReferenceError, ValueError) as exc:
            self.layout.label(text=str(exc), icon='ERROR')


def draw_header(self, context):
    if not is_desk(context):
        return
    layout = self.layout
    if context.scene.get('sb_document'):
        try:
            project = document(context.scene)
            layout.separator()
            position = _board_position(context.scene, project)
            if position:
                layout.label(text=f'Board {position[0]+1} of {len(project.boards)}')
            row = layout.row(align=True)
            row.operator('storyboard.desk_tool', text='Draw').action = 'DRAW'
            row.operator('storyboard.desk_tool', text='Erase').action = 'ERASE'
            row.operator('storyboard.desk_fit', text='Fit')
            layout.operator('storyboard.save', text='', icon='FILE_TICK')
        except Exception:
            layout.label(text='Storyboard needs repair', icon='ERROR')
    elif getattr(context.scene, 'sb_desk_source', None):
        _button(layout, 'storyboard.desk_return', text='Back to Desk', icon='BACK')
    else:
        layout.operator('storyboard.new', text='New storyboard', icon='ADD')


CLASSES = (SB_PT_desk, SB_PT_desk_details, SB_PT_desk_drawing,
           transform.SB_OT_transform,
           SB_PT_desk_exchange, SB_PT_desk_settings, SB_PT_desk_saving)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.VIEW3D_MT_view.append(transform.draw_menu)
    bpy.types.VIEW3D_HT_header.append(draw_header)


def unregister():
    bpy.types.VIEW3D_MT_view.remove(transform.draw_menu)
    bpy.types.VIEW3D_HT_header.remove(draw_header)
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
