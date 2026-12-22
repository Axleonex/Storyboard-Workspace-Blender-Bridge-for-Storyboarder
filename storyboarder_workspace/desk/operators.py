"""Small native commands for desk tools and explicit board-detail editing."""
import bpy
from bpy.app.handlers import persistent
from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty, StringProperty
from ..drawing.adapter import DRAW_TOOL, INK_OBJECT_TYPE, MissingDrawing, PAINT_MODE, brush_kind, drawing_object
from ..host.workspace import document, write_document, assert_target, show_board
from .workspace import open_desk, fit_canvas, canvas_override
from .playhead import preview_value, update_preview_text


# (scene, project:board) -> {field: (original text, pending text)}
TEXT_DRAFTS = {}
TEXT_FIELDS = ('name', 'notes', 'dialogue')


@persistent
def _clear_text_drafts(*_args):
    TEXT_DRAFTS.clear()


def _board_text(scene, project, board):
    """Overlay only real edits whose original value is still current."""
    key = scene.as_pointer(), project.id + ':' + board.id
    draft = TEXT_DRAFTS.get(key, {})
    fields = {}
    for field in TEXT_FIELDS:
        saved = getattr(board, field)
        if field in draft and draft[field][0] != saved:
            del draft[field]
        fields[field] = draft[field][1] if field in draft else saved
    if not draft:
        TEXT_DRAFTS.pop(key, None)
    return fields


def sync_details(scene, force=False, *, project=None):
    if not scene or not scene.get('sb_document') or not hasattr(bpy.types.Scene, 'sb_desk_loaded_board'):
        return False
    if project is None:
        from .filmstrip import timeline_snapshot

        project, _marks = timeline_snapshot(scene)
    board = next((item for item in project.boards if item.id == project.active_id), None)
    if board is None:
        return False
    identity = project.id + ':' + board.id
    if force:
        TEXT_DRAFTS.pop((scene.as_pointer(), identity), None)
    fields = _board_text(scene, project, board)
    if scene.sb_desk_loaded_board == identity and all(
            getattr(scene, 'sb_desk_' + name) == value for name, value in fields.items()):
        return False
    # Unbind while filling the panel so a board change cannot trigger auto-apply.
    scene.sb_desk_loaded_board = ''
    for name, value in fields.items():
        setattr(scene, 'sb_desk_' + name, value)
    scene.sb_desk_loaded_board = identity
    update_preview_text(scene, board.id, fields)
    return True


def _apply_text(scene, project, board, *, manual=False):
    fields = _board_text(scene, project, board)
    fields['name'] = fields['name'].strip() or 'Untitled board'
    # Explicit Apply also invalidates the filmstrip. Skip duplicate typing events.
    if manual or any(getattr(board, name) != value for name, value in fields.items()):
        board.name, board.notes, board.dialogue = (fields[name] for name in TEXT_FIELDS)
        project.revision += 1
        write_document(scene, project)
    TEXT_DRAFTS.pop((scene.as_pointer(), project.id + ':' + board.id), None)
    return fields


def _text_changed(scene, field=None):
    from ..reference.display import tag_redraw

    identity = scene.sb_desk_loaded_board
    if not identity or not scene.get('sb_document'):
        return
    project = document(scene)
    board = project.active
    if board is None or identity != project.id + ':' + board.id:
        return
    key = scene.as_pointer(), identity
    if field:
        saved = getattr(board, field)
        value = getattr(scene, 'sb_desk_' + field)
        draft = TEXT_DRAFTS.setdefault(key, {})
        if value == saved:
            draft.pop(field, None)
        else:
            draft[field] = (saved, value)
    if scene.sb_desk_auto_apply_text:
        fields = _apply_text(scene, project, board)
    else:
        fields = _board_text(scene, project, board)
    update_preview_text(scene, board.id, fields)
    tag_redraw()


def _text_property(label, field):
    return StringProperty(name=label, options={'TEXTEDIT_UPDATE'},
                          update=lambda scene, context: _text_changed(scene, field))


def _auto_apply_changed(scene, _context):
    if scene.sb_desk_auto_apply_text:
        _text_changed(scene)


def playback_details(scene, project, marks):
    """Use the latest saved text plus any current manual drafts."""
    details = {}
    for board, (_, start, end) in zip(project.boards, marks):
        details[board.id] = dict(_board_text(scene, project, board),
                                 duration=board.duration_ms / 1000, duration_frames=end - start)
    return details


def _duration_details(scene):
    from .filmstrip import timeline_snapshot

    try:
        project, marks = timeline_snapshot(scene)
        if scene.sb_desk_loaded_board == project.id + ':' + project.active_id:
            for board, (_, start, end) in zip(project.boards, marks):
                if board.id == project.active_id:
                    return project.id, board, end - start
    except (ReferenceError, ValueError):
        pass
    return None


def _duration_seconds(scene):
    details = _duration_details(scene)
    return details[1].duration_ms / 1000 if details else 0.0


def _duration_frames(scene):
    details = _duration_details(scene)
    return details[2] if details else 0


def _set_duration_seconds(scene, seconds):
    _set_details_duration(scene, duration_ms=round(seconds * 1000))


def _set_duration_frames(scene, frames):
    _set_details_duration(scene, frames=frames)


def _set_details_duration(scene, **length):
    from .filmstrip import set_board_duration

    details = _duration_details(scene)
    if details:
        project_id, board, _count = details
        try:
            set_board_duration(scene, project_id, board.id, **length)
        except ValueError as exc:
            message = str(exc)
            bpy.context.window_manager.popup_menu(
                lambda menu, _context: menu.layout.label(text=message), title='Board Duration', icon='ERROR')


@persistent
def _restore_details(*_args):
    from ..reference.display import tag_redraw

    changed = False
    for scene in bpy.data.scenes:
        if scene.get('sb_document'):
            try:
                changed |= sync_details(scene)
            except (ValueError, TypeError, ReferenceError, RuntimeError):
                pass
    if changed:
        tag_redraw()


def _details_tick():
    if not hasattr(bpy.types.Scene, 'sb_desk_name'):
        return None
    _restore_details()
    return .2


def _fail(operator, exc):
    operator.report({'ERROR'}, str(exc))
    return {'CANCELLED'}


def activate_tool(context, action):
    """Activate a native GP tool for either a source board or a tracing object.

    Callers own object identity checks. This helper only selects Blender's
    actual drawing/eraser tool in the drawing viewport.
    """
    obj = context.view_layer.objects.active
    if obj is None or obj.type != INK_OBJECT_TYPE:
        raise ValueError('Select a Grease Pencil drawing before choosing a pen tool')
    if action not in {'DRAW', 'ERASE'}:
        raise ValueError('Choose Draw or Erase')
    with canvas_override(context):
        if obj.mode != PAINT_MODE:
            bpy.ops.object.mode_set(mode=PAINT_MODE)
        tool = 'builtin_brush.Erase' if action == 'ERASE' else DRAW_TOOL
        result = bpy.ops.wm.tool_set_by_id(name=tool)
        brush = context.tool_settings.gpencil_paint.brush
        expected = 'ERASE' if action == 'ERASE' else 'DRAW'
        if result != {'FINISHED'} or brush is None or brush_kind(brush) != expected:
            raise ValueError('Choose a native ' + action.lower() + ' brush from Blender’s brush shelf')
    return brush


def drawing_target(scene, project, follow_timeline):
    from ..reference.timing import board_at_frame
    from .filmstrip import timeline_snapshot

    target = project.active_id
    if (follow_timeline and scene.sb_desk_strip_mode == 'TIMELINE'
            and not scene.sb_desk_disable_timeline_display):
        _, marks = timeline_snapshot(scene)
        target = board_at_frame(marks, scene.frame_current) or target
    return next((b for b in project.boards if b.id == target), None)


def _drawing_request(context, follow_timeline):
    from .playhead import playing

    scene = context.scene
    if playing(scene) or (context.screen and context.screen.is_animation_playing):
        raise ValueError('Pause Timeline playback before selecting a drawing board')
    project = document(scene)
    board = drawing_target(scene, project, follow_timeline)
    if not board:
        raise ValueError('Add a board before drawing')
    return project, board


def _add_grease_pencil(context, project, board, *, draw=False):
    """Only a deliberate Add or Draw creates ink, never navigation."""
    from ..drawing.adapter import can_create_blank, new_drawing
    from ..persistence import save
    from ..reference.display import tag_redraw
    from ..host import workspace

    scene = context.scene
    if not can_create_blank(project, board):
        raise ValueError('Check the existing drawing in the Outliner. No drawing was replaced.')
    if workspace.HANDOFF or bpy.app.is_job_running('RENDER'):
        raise ValueError('Wait for board switching or rendering to finish')
    text = bpy.data.texts[scene['sb_document']]
    if scene.library or text.library:
        raise ValueError('Use a local editable storyboard to create a drawing')
    with canvas_override(context):
        if context.object and context.object.mode != 'OBJECT':
            if bpy.ops.object.mode_set(mode='OBJECT') != {'FINISHED'}:
                raise ValueError('Switch to Object Mode before creating a drawing')
        previous = text.as_string()
        ink = new_drawing(scene, project, board)
        try:
            project.active_id = board.id
            project.revision += 1
            show_board(context, scene, project, board.id, scrub=True)
            assert_target(context, scene, project)
            write_document(scene, project)
            if draw:
                activate_tool(context, 'DRAW')
        except Exception:
            if ink.mode != 'OBJECT':
                bpy.ops.object.mode_set(mode='OBJECT')
            bpy.data.objects.remove(ink, do_unlink=True)
            if text.as_string() != previous:
                text.from_string(previous)
            raise
    sync_details(scene, project=project)
    save.STATUS[scene.name] = 'Unsaved changes'
    tag_redraw()


def activate_board_tool(context, action, *, follow_timeline=False):
    """Resolve the target now, even before a pending Timeline redraw."""
    from ..reference.display import tag_redraw

    scene = context.scene
    project, board = _drawing_request(context, follow_timeline)
    if action != 'SELECT' and scene.tool_settings.use_keyframe_insert_auto and (
            scene.frame_current != 1 or scene.frame_subframe):
        raise ValueError('Turn off Auto Keying in the Timeline to edit this board at the current frame')
    try:
        ink = drawing_object(scene, project, board)
    except MissingDrawing:
        if action == 'DRAW':
            return _add_grease_pencil(context, project, board, draw=True)
        if action == 'ERASE':
            raise ValueError('There are no strokes to erase. Choose Draw to start a sketch.')
        ink = None
    layer = context.view_layer
    if ink and (ink.name not in layer.objects or ink.hide_viewport or ink.hide_select):
        raise ValueError('Enable visibility and selection for the board drawing in the Outliner')
    if (ink is None or board.id != project.active_id or scene.get('sb_indicator') != board.id
            or layer.objects.active != ink or ink.hide_get() or not ink.select_get()):
        with canvas_override(context):
            show_board(context, scene, project, board.id, scrub=True, allow_missing_ink=ink is None)
        project.active_id = board.id
        sync_details(scene, project=project)
        tag_redraw()
    if ink is not None:
        assert_target(context, scene, project)
        if action != 'SELECT':
            return activate_tool(context, action)


class DeskDocument:
    @classmethod
    def poll(cls, context):
        return bool(context.scene and context.scene.get('sb_document'))


class SB_OT_desk_open(bpy.types.Operator):
    bl_idname = 'storyboard.desk_open'
    bl_label = 'Open Storyboard Desk'
    bl_description = 'Open the native storyboard drawing canvas, tools and board filmstrip'

    def execute(self, context):
        try:
            scene = context.scene
            open_desk(context)
            if scene.get('sb_document'):
                project = document(scene)
                show_board(context, scene, project, project.active_id, allow_missing_ink=True)
            return {'FINISHED'}
        except Exception as exc:
            return _fail(self, exc)


class SB_OT_desk_tool(DeskDocument, bpy.types.Operator):
    bl_idname = 'storyboard.desk_tool'
    bl_label = 'Storyboard Drawing Tool'
    bl_options = {'REGISTER', 'UNDO'}
    action: EnumProperty(items=[('DRAW', 'Draw', 'Native Grease Pencil drawing brush'),
                                ('ERASE', 'Erase', 'Native Grease Pencil eraser')])

    def execute(self, context):
        try:
            activate_board_tool(context, self.action, follow_timeline=True)
            return {'FINISHED'}
        except Exception as exc:
            return _fail(self, exc)


class SB_OT_desk_select_active(DeskDocument, bpy.types.Operator):
    bl_idname = 'storyboard.desk_select_active'
    bl_label = 'Select Active Board'
    bl_description = 'Reselect the drawing under the playhead or the manually chosen board without moving the Timeline'
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        try:
            activate_board_tool(context, 'SELECT', follow_timeline=True)
            return {'FINISHED'}
        except Exception as exc:
            return _fail(self, exc)


class SB_OT_create_blank_drawing(DeskDocument, bpy.types.Operator):
    bl_idname = 'storyboard.create_blank_drawing'
    bl_label = 'Add Grease Pencil'
    bl_description = 'Add an empty Grease Pencil drawing to this board. Use Undo to recover deleted strokes instead'
    bl_options = {'UNDO', 'INTERNAL'}

    project_id: StringProperty(options={'HIDDEN', 'SKIP_SAVE'})
    board_id: StringProperty(options={'HIDDEN', 'SKIP_SAVE'})
    follow_timeline: BoolProperty(default=True, options={'HIDDEN', 'SKIP_SAVE'})

    def execute(self, context):
        try:
            project, board = _drawing_request(context, self.follow_timeline)
            if (project.id, board.id) != (self.project_id, self.board_id):
                raise ValueError('The drawing target changed. Check the board and try again.')
            _add_grease_pencil(context, project, board)
            self.report({'INFO'}, f'Added Grease Pencil to {board.name}. Choose Draw to sketch.')
            return {'FINISHED'}
        except Exception as exc:
            return _fail(self, exc)


class SB_OT_desk_fit(bpy.types.Operator):
    bl_idname = 'storyboard.desk_fit'
    bl_label = 'Fit Canvas'
    bl_description = 'Restore the storyboard camera framing'

    def execute(self, context):
        try:
            fit_canvas(context)
            return {'FINISHED'}
        except Exception as exc:
            return _fail(self, exc)


class SB_OT_desk_refresh_details(DeskDocument, bpy.types.Operator):
    bl_idname = 'storyboard.desk_refresh_details'
    bl_label = 'Refresh Board Details'
    bl_description = 'Reload the details for the selected board'

    def execute(self, context):
        try:
            sync_details(context.scene)
            if context.area:
                context.area.tag_redraw()
            return {'FINISHED'}
        except (ValueError, TypeError, ReferenceError, RuntimeError) as exc:
            return _fail(self, exc)


class SB_OT_desk_apply_details(DeskDocument, bpy.types.Operator):
    bl_idname = 'storyboard.desk_apply_details'
    bl_label = 'Apply Board Details'
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        try:
            scene = context.scene
            project = document(scene)
            board = project.active
            if board is None:
                raise ValueError('Add or select a board first')
            identity = project.id + ':' + board.id
            if scene.sb_desk_loaded_board != identity:
                sync_details(scene)
                raise ValueError('The selected board changed. Review its details and apply again')
            _apply_text(scene, project, board, manual=True)
            sync_details(scene, project=project)
            self.report({'INFO'}, 'Board details applied')
            for area in context.screen.areas:
                area.tag_redraw()
            return {'FINISHED'}
        except Exception as exc:
            return _fail(self, exc)


class SB_OT_desk_delete(DeskDocument, bpy.types.Operator):
    bl_idname = 'storyboard.desk_delete'
    bl_label = 'Delete Entire Board'
    bl_description = 'Remove this board, its timing, text and artwork. To start a fresh sketch, delete only the Grease Pencil object'
    bl_options = {'REGISTER', 'UNDO'}

    def invoke(self, context, event):
        return context.window_manager.invoke_confirm(self, event)

    def execute(self, context):
        try:
            scene = context.scene
            project = document(scene)
            if len(project.boards) < 2:
                raise ValueError('Keep at least one board. Add a new board before deleting this one')
            board_id = project.active_id
            index = next(i for i, board in enumerate(project.boards) if board.id == board_id)
            owned = [obj for obj in scene.objects if obj.get('sb_project') == project.id and obj.get('sb_board') == board_id]
            project.boards.pop(index)
            project.active_id = project.boards[min(index, len(project.boards)-1)].id
            project.revision += 1
            show_board(context, scene, project, project.active_id, allow_missing_ink=True)
            for obj in owned:
                bpy.data.objects.remove(obj, do_unlink=True)
            self.report({'INFO'}, 'Board deleted. Use Undo to restore it')
            return {'FINISHED'}
        except Exception as exc:
            return _fail(self, exc)


PROPERTIES = {
    # Getter-only playback fields keep the same native layout without rebinding drafts.
    'sb_desk_preview_name': lambda: StringProperty(
        name='Board', options={'SKIP_SAVE'}, get=lambda scene: preview_value(scene, 'name')),
    'sb_desk_preview_notes': lambda: StringProperty(
        name='Notes', options={'SKIP_SAVE'}, get=lambda scene: preview_value(scene, 'notes')),
    'sb_desk_preview_dialogue': lambda: StringProperty(
        name='Dialogue', options={'SKIP_SAVE'}, get=lambda scene: preview_value(scene, 'dialogue')),
    'sb_desk_preview_duration': lambda: FloatProperty(
        name='Seconds', precision=3, options={'SKIP_SAVE'}, get=lambda scene: preview_value(scene, 'duration', 0.0)),
    'sb_desk_preview_duration_frames': lambda: IntProperty(
        name='Frames', options={'SKIP_SAVE'}, get=lambda scene: preview_value(scene, 'duration_frames', 0)),
    'sb_desk_auto_apply_text': lambda: BoolProperty(
        name='Auto-Apply Text Edits', default=False, options=set(), update=_auto_apply_changed,
        description='Apply pending text on this board now and update Name, Notes and Dialogue as you type'),
    'sb_desk_name': lambda: _text_property('Board', 'name'),
    'sb_desk_duration': lambda: FloatProperty(
        name='Seconds', min=0, max=86400, precision=3, options=set(),
        get=_duration_seconds, set=_set_duration_seconds,
        description='Set the board duration in seconds. Applies immediately'),
    'sb_desk_duration_frames': lambda: IntProperty(
        name='Frames', min=0, soft_max=600, options=set(),
        get=_duration_frames, set=_set_duration_frames,
        description='Set the board length in Timeline frames. Applies immediately'),
    'sb_desk_notes': lambda: _text_property('Action / notes', 'notes'),
    'sb_desk_dialogue': lambda: _text_property('Dialogue', 'dialogue'),
    'sb_desk_loaded_board': lambda: StringProperty(options={'HIDDEN'}),
}
CLASSES = (SB_OT_desk_open, SB_OT_desk_tool, SB_OT_desk_select_active,
           SB_OT_create_blank_drawing, SB_OT_desk_fit,
           SB_OT_desk_refresh_details,
           SB_OT_desk_apply_details, SB_OT_desk_delete)


def register():
    for name, factory in PROPERTIES.items():
        setattr(bpy.types.Scene, name, factory())
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    if _clear_text_drafts not in bpy.app.handlers.load_pre:
        bpy.app.handlers.load_pre.append(_clear_text_drafts)
    if _restore_details not in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.append(_restore_details)
    if not bpy.app.timers.is_registered(_details_tick):
        bpy.app.timers.register(_details_tick, first_interval=.1, persistent=True)


def unregister():
    if bpy.app.timers.is_registered(_details_tick):
        bpy.app.timers.unregister(_details_tick)
    if _clear_text_drafts in bpy.app.handlers.load_pre:
        bpy.app.handlers.load_pre.remove(_clear_text_drafts)
    if _restore_details in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_restore_details)
    _clear_text_drafts()
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
    for name in PROPERTIES:
        delattr(bpy.types.Scene, name)
