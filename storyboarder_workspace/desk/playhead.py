"""Select the board during scrubbing and preview exposures during playback."""
from contextlib import nullcontext

import bpy
from bpy.app.handlers import persistent

from ..host.workspace import document
from ..reference.timing import board_at_frame, ranges
from .filmstrip import layout, page_start, timeline_snapshot
from .workspace import canvas_area, canvas_override, filmstrip_area

SESSIONS = {}
SCRUB_PENDING = {}
SAVING_SCRUB = []


def update_range(scene, project):
    marks = ranges(project, scene.render.fps / scene.render.fps_base)
    scene.frame_start = 1
    scene.frame_end = max(1, marks[-1][2] - 1) if marks else 1
    return marks


def playing(scene):
    session = SESSIONS.get(scene.as_pointer())
    return bool(session and session['playing'])


def active(scene):
    session = SESSIONS.get(scene.as_pointer())
    return (session['visible'] or '') if session else ''


def preview_value(scene, field, default=''):
    session = SESSIONS.get(scene.as_pointer())
    if not session:
        return default
    board_id = session['visible'] or session['initial_board']
    return session['details'].get(board_id, {}).get(field, default)


def update_preview_text(scene, board_id, fields):
    # A text widget may deliver its last edit after the playback session starts.
    session = SESSIONS.get(scene.as_pointer())
    if session and board_id in session['details']:
        session['details'][board_id].update(fields)


def restore(scene):
    session = SESSIONS.pop(scene.as_pointer(), None)
    if session:
        for layer, obj, _board_id, hidden in session["objects"]:
            try:
                if obj.name in layer.objects:
                    obj.hide_set(hidden, view_layer=layer)
            except (ReferenceError, RuntimeError):
                continue


def clear_scrub(scene):
    SCRUB_PENDING.pop(scene.as_pointer(), None)
    if not playing(scene):
        restore(scene)


def _begin(scene, project, marks, *, playback):
    from .operators import playback_details

    context = bpy.context
    for window in context.window_manager.windows:
        if window.scene != scene:
            continue
        with context.temp_override(window=window):
            if context.object and context.object.mode != 'OBJECT':
                with canvas_override(context):
                    if bpy.ops.object.mode_set(mode='OBJECT') != {'FINISHED'}:
                        return None
    objects = [(layer, obj, obj['sb_board'], obj.hide_get(view_layer=layer))
               for layer in scene.view_layers
               for obj in layer.objects
               if obj.get('sb_project') == project.id and obj.get('sb_board')
               and obj.get('sb_role') in {'ink', 'raster'}]
    session = {'marks': marks, 'objects': objects, 'visible': None, 'pending': None,
               'playing': playback, 'initial_board': project.active_id,
               'details': playback_details(scene, project, marks)}
    SESSIONS[scene.as_pointer()] = session
    return session


def _reveal_card(context, project, board):
    """Keep the paused card on screen after the temporary preview page closes."""
    area = filmstrip_area(context)
    if not area:
        return
    region = next((r for r in area.regions if r.type == 'WINDOW'), None)
    if region:
        count = len(project.boards)
        capacity = layout(region.width, region.height, count, scale=context.preferences.system.ui_scale)['capacity']
        if capacity:
            index = next(i for i, item in enumerate(project.boards) if item.id == board)
            offset = context.scene.get('sb_desk_strip_offset', 0)
            context.scene['sb_desk_strip_offset'] = page_start(count, capacity, offset, active=index)


def _select_frame(scene, *, paused=False):
    """Bind the editable board to the actual frame, even before a preview redraw."""
    from ..host.workspace import show_board
    from .operators import sync_details

    project, marks = timeline_snapshot(scene)
    board = board_at_frame(marks, scene.frame_current)
    if not board or (not paused and board == project.active_id):
        return False
    context = bpy.context
    window = context.window
    if window is None or window.scene != scene:
        window = next((w for w in context.window_manager.windows if w.scene == scene), None)
    if window is None:
        return False
    with context.temp_override(window=window):
        with canvas_override(context) if canvas_area(context) else nullcontext():
            show_board(context, scene, project, board, scrub=True, allow_missing_ink=True)
        sync_details(scene, project=project._replace(active_id=board))
        if paused and scene.sb_desk_strip_mode == 'CARDS':
            _reveal_card(context, project, board)
    return True


def apply_pending():
    from ..reference.display import tag_redraw

    if bpy.app.is_job_running('RENDER'):
        return 0.1
    redraw = False
    queued = list(SCRUB_PENDING.values())
    SCRUB_PENDING.clear()
    for scene in queued:
        try:
            if not playing(scene) and not scene.sb_desk_disable_timeline_display:
                redraw |= _select_frame(scene)
        except (ReferenceError, RuntimeError, ValueError):
            continue
    for session in SESSIONS.values():
        board_id = session["pending"]
        if board_id == session["visible"]:
            continue
        for layer, obj, owner, _hidden in session["objects"]:
            try:
                if obj.name in layer.objects:
                    hidden = owner != board_id
                    if obj.hide_get(view_layer=layer) != hidden:
                        obj.hide_set(hidden, view_layer=layer)
            except (ReferenceError, RuntimeError):
                continue
        session["visible"] = board_id
        redraw = True
    if redraw:
        tag_redraw()
    return None


@persistent
def frame_changed(scene, *_args):
    from ..host import workspace
    from . import filmstrip

    if (not scene.get('sb_document') or workspace.HANDOFF or filmstrip.REFRESHING
            or bpy.app.is_job_running('RENDER')):
        return
    key = scene.as_pointer()
    if playing(scene):
        session = SESSIONS[key]
        session['pending'] = board_at_frame(session['marks'], scene.frame_current)
        if session['pending'] == session['visible']:
            return
    elif not scene.sb_desk_disable_timeline_display:
        SCRUB_PENDING[key] = scene
    else:
        return
    # Changing bases inside frame evaluation can invalidate Blender's depsgraph.
    if not bpy.app.timers.is_registered(apply_pending):
        bpy.app.timers.register(apply_pending, first_interval=0)


def _display_setting_changed(scene, _context):
    from ..reference.display import tag_redraw

    if scene.sb_desk_disable_timeline_display:
        SCRUB_PENDING.pop(scene.as_pointer(), None)
    else:
        frame_changed(scene)
    tag_redraw()


@persistent
def started(scene, *_args):
    if not scene.get("sb_document"):
        return
    clear_scrub(scene)
    try:
        project = document(scene)
        marks = update_range(scene, project)
        if marks and _begin(scene, project, marks, playback=True):
            frame_changed(scene)
    except (ReferenceError, RuntimeError, ValueError):
        restore(scene)


@persistent
def stopped(scene, *_args):
    from ..reference.display import tag_redraw

    if not playing(scene):
        return
    restore(scene)
    # Playback has finished evaluating. Select now so the first editable redraw
    # cannot show the old board. The manual scrub preference only governs drags.
    try:
        if bpy.app.is_job_running('RENDER'):
            return
        _select_frame(scene, paused=True)
        tag_redraw()
    except (ReferenceError, RuntimeError, ValueError):
        # A transient context change can leave the canvas unavailable until redraw.
        frame_changed(scene)


@persistent
def before_io(*_args):
    for scene in bpy.data.scenes:
        restore(scene)
    SESSIONS.clear()
    SCRUB_PENDING.clear()
    SAVING_SCRUB.clear()
    if bpy.app.timers.is_registered(apply_pending):
        bpy.app.timers.unregister(apply_pending)


@persistent
def before_save(*_args):
    scrubbing = list(SCRUB_PENDING.values())
    before_io()
    SAVING_SCRUB.extend(scrubbing)


@persistent
def after_save(*_args):
    for scene in SAVING_SCRUB:
        frame_changed(scene)
    SAVING_SCRUB.clear()


@persistent
def loaded(*_args):
    for scene in bpy.data.scenes:
        if scene.get("sb_document"):
            try:
                update_range(scene, document(scene))
            except (ReferenceError, ValueError):
                pass


HANDLERS = {
    "animation_playback_pre": started,
    "animation_playback_post": stopped,
    "frame_change_post": frame_changed,
    "load_pre": before_io,
    "load_post": loaded,
    "save_pre": before_save,
    "save_post": after_save,
    "save_post_fail": after_save,
    "undo_pre": before_io,
    "redo_pre": before_io,
}


def register():
    bpy.types.Scene.sb_desk_disable_timeline_display = bpy.props.BoolProperty(
        name='Disable Automatic Timeline Board Display', default=False,
        description='Keep the selected card, drawing and Board Length target while scrubbing. Pause selects the board at the playhead',
        update=_display_setting_changed)
    for name, handler in HANDLERS.items():
        group = getattr(bpy.app.handlers, name, None)
        if group is not None and handler not in group:
            group.append(handler)


def unregister():
    before_io()
    for name, handler in HANDLERS.items():
        group = getattr(bpy.app.handlers, name, None)
        if group is not None and handler in group:
            group.remove(handler)
    del bpy.types.Scene.sb_desk_disable_timeline_display
