"""Explicit and idle-triggered saving to an imported Storyboarder folder."""
from copy import copy
from dataclasses import dataclass, field
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

import bpy
from bpy.app.handlers import persistent
from bpy.props import BoolProperty, StringProperty

from ..capture import render
from ..drawing.adapter import LEGACY_INK, drawing_object
from ..host.workspace import DOC_KEY, document, write_document
from ..interchange.folder_sync import read_source, source_file, sync_project
from ..interchange.reader import artwork_digest, media_path
from ..interchange.recycle import can_recycle
from ..media.revisions import verify_png
from ..persistence.save import validate_art
from ..reference.display import tag_redraw
from .playhead import playing
from .workspace import canvas_override

IDLE_SECONDS = 7
ART_KEY = 'sb_folder_rendered_art'
WATCHED = {}
STATUS = {}
BACKUPS = {}
BUSY = False


@dataclass
class Watch:
    project_id: str
    source_path: str
    due: float
    snapshot: tuple | None = None
    payload: str | None = None
    first: bool = True
    dirty: set = field(default_factory=set)


def _layer_state(board):
    return [[layer.kind, layer.path, layer.image, layer.opacity] for layer in board.layers]


def _snapshot(project):
    return tuple((board.id, board.source_uid, board.name, board.duration_ms, board.notes,
                  board.dialogue, json.dumps(_layer_state(board)), board.audio_path)
                 for board in project.boards)


def _document_text(scene):
    text = bpy.data.texts.get(scene.get(DOC_KEY, ''))
    return text.as_string() if text else None


def _art_records(scene):
    try:
        records = json.loads(scene.get(ART_KEY, '{}'))
    except (TypeError, ValueError):
        return {}
    return records if isinstance(records, dict) else {}


def _has_ink(scene, project, board):
    obj = drawing_object(scene, project, board)
    for layer in obj.data.layers:
        for frame in layer.frames:
            if LEGACY_INK:
                if len(frame.strokes):
                    return True
            elif frame.drawing is not None and len(frame.drawing.strokes):
                return True
    return False


def _raster_changed(board, directory):
    stored = board.source
    published = set()
    if stored.get('url'):
        published.add(media_path(directory, stored['url']))
    for layer in stored.get('layers', {}).values():
        if isinstance(layer, dict) and layer.get('url'):
            published.add(media_path(directory, layer['url']))
    return any(layer.path not in published for layer in board.layers)


def _sync(context, dirty=(), *, recheck=False):
    global BUSY
    from .filmstrip import REFRESHING

    scene = context.scene
    if BUSY or REFRESHING or render.BUSY or playing(scene):
        raise ValueError('Stop playback or rendering before saving to the folder')
    project = document(scene)
    path = source_file(project)
    if not can_recycle(path):
        raise ValueError('Folder sync requires a local Windows drive with Recycle Bin support')
    read_source(project, path)
    validate_art(scene)
    key = scene.as_pointer()
    records = _art_records(scene)
    frame = scene.frame_current, scene.frame_subframe
    BUSY = True
    try:
        with TemporaryDirectory(prefix='storyboard-folder-') as folder, canvas_override(context):
            artwork, new_records = {}, {}
            for board in project.boards:
                old = records.get(board.id, {})
                layers = _layer_state(board)
                needs_render = (not board.source_uid or board.id in dirty
                                or (old and (recheck or old.get('layers') != layers))
                                or (not old and (_raster_changed(board, path.parent) or _has_ink(scene, project, board))))
                if needs_render:
                    if board.source.get('sg') or board.source.get('link'):
                        raise ValueError(f'{board.name}: export a copy for Shot Generator or linked artwork')
                    if (board.source_uid and board.source_art_digest and
                            artwork_digest(path.parent, board.source) != board.source_art_digest):
                        raise ValueError(f'{board.name}: artwork changed. Use Save Board to Storyboarder to review it')
                    image = render.render_export_boards(context, scene, project, folder, board_id=board.id)[board.id]
                    digest = verify_png(image)
                    if not board.source_uid or digest != old.get('digest'):
                        artwork[board.id] = image
                    new_records[board.id] = {'digest': digest, 'layers': layers}
                elif old:
                    new_records[board.id] = old
            audio_project = copy(project)
            audio_project.boards = [board for board in project.boards if not board.source_uid]
            audio = render.audio_files(audio_project, folder)
            result = sync_project(project, artwork, audio)
        if result.backup:
            project.source = result.source
            for board in project.boards:
                board.source = result.items[board.id]
                board.source_uid = str(board.source['uid'])
                if board.id in artwork:
                    board.source_art_digest = artwork_digest(path.parent, board.source)
            write_document(scene, project)
            scene[ART_KEY] = json.dumps(new_records)
            BACKUPS[key] = str(result.backup)
        STATUS[key] = result.warning or 'Folder saved'
        if result.warning:
            WATCHED.pop(key, None)
        return result
    finally:
        try:
            if (scene.frame_current, scene.frame_subframe) != frame:
                scene.frame_set(frame[0], subframe=frame[1])
        finally:
            BUSY = False
            tag_redraw()


@persistent
def _art_changed(scene, depsgraph):
    watch = WATCHED.get(scene.as_pointer())
    if BUSY or watch is None:
        return
    changed = {update.id.original for update in depsgraph.updates
               if update.is_updated_geometry and 'GreasePencil' in update.id.bl_rna.identifier}
    if changed:
        dirty = {obj.get('sb_board') for obj in scene.objects
                 if obj.get('sb_project') == watch.project_id and obj.get('sb_role') == 'ink' and obj.data in changed}
        if dirty:
            watch.dirty.update(dirty)
            watch.due = monotonic() + IDLE_SECONDS


def _tick():
    from .filmstrip import REFRESHING

    if not WATCHED:
        return None
    if BUSY or REFRESHING or render.BUSY or bpy.app.is_job_running('RENDER'):
        return 1.0
    now = monotonic()
    for window in bpy.context.window_manager.windows:
        scene = window.scene
        key = scene.as_pointer()
        watch = WATCHED.get(key)
        if watch is None or playing(scene):
            continue
        try:
            payload = _document_text(scene)
            if payload is not None and payload == watch.payload and now < watch.due:
                continue
            project = document(scene)
            if (project.id, project.source_path) != (watch.project_id, watch.source_path):
                raise ValueError('The imported project changed')
            snapshot = _snapshot(project)
            if watch.snapshot is not None and watch.snapshot != snapshot:
                watch.due = now + IDLE_SECONDS
            watch.snapshot = snapshot
            watch.payload = payload
            if now >= watch.due:
                with bpy.context.temp_override(window=window):
                    _sync(bpy.context, watch.dirty, recheck=watch.first)
                watch.first = False
                watch.dirty.clear()
                watch.snapshot = _snapshot(document(scene))
                watch.payload = _document_text(scene)
                watch.due = float('inf')
        except Exception as exc:
            WATCHED.pop(key, None)
            STATUS[key] = f'Autosave paused: {exc}'
            tag_redraw()
    return 1.0


class SB_OT_desk_sync_folder(bpy.types.Operator):
    bl_idname = 'storyboard.desk_sync_folder'
    bl_label = 'Save to Storyboarder Folder'
    bl_description = 'Publish changes to the original imported Storyboarder folder'
    autosave: BoolProperty(options={'SKIP_SAVE'})
    confirmed: BoolProperty(name='Storyboarder is closed and I accept these folder changes', options={'SKIP_SAVE'})
    source_identity: StringProperty(options={'HIDDEN', 'SKIP_SAVE'})

    def invoke(self, context, _event):
        try:
            project = document(context.scene)
            path = source_file(project)
            if not can_recycle(path):
                raise ValueError('Folder sync requires a local Windows drive with Recycle Bin support')
            self.source_identity = project.id + ':' + str(path)
            self.confirmed = False
            return context.window_manager.invoke_props_dialog(self, width=480)
        except (OSError, RuntimeError, ValueError) as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}

    def draw(self, context):
        mode = 'Autosave to' if self.autosave else 'Save to'
        self.layout.label(text=f'{mode} {Path(document(context.scene).source_path).name}')
        self.layout.label(text='Boards deleted in Blender are removed from this folder.', icon='ERROR')
        self.layout.label(text='The old project file and unshared media go to the Recycle Bin.')
        self.layout.label(text='A backup keeps the original project and removed media.')
        self.layout.label(text='Changed artwork is saved as a single Fill layer.')
        if self.autosave:
            self.layout.label(text='Keep Storyboarder closed while autosave is on.')
        self.layout.prop(self, 'confirmed')

    def execute(self, context):
        key = context.scene.as_pointer()
        try:
            project = document(context.scene)
            path = source_file(project)
            if not self.confirmed or self.source_identity != project.id + ':' + str(path):
                raise ValueError('Confirm the original folder and close Storyboarder before syncing')
            if not can_recycle(path):
                raise ValueError('Folder sync requires a local Windows drive with Recycle Bin support')
            if self.autosave:
                read_source(project, path)
                WATCHED[key] = Watch(project.id, project.source_path, monotonic() + IDLE_SECONDS)
                if not bpy.app.timers.is_registered(_tick):
                    bpy.app.timers.register(_tick, first_interval=1.0)
                STATUS[key] = 'Folder autosave on'
                tag_redraw()
            else:
                result = _sync(context, recheck=True)
                watch = WATCHED.get(key)
                if watch:
                    watch.snapshot = _snapshot(document(context.scene))
                    watch.payload = _document_text(context.scene)
                    watch.due = float('inf')
                    watch.dirty.clear()
                    watch.first = False
                self.report({'WARNING'} if result.warning else {'INFO'}, STATUS[key])
            return {'FINISHED'}
        except (OSError, RuntimeError, ValueError) as exc:
            WATCHED.pop(key, None)
            STATUS[key] = str(exc)
            tag_redraw()
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}


class SB_OT_desk_pause_folder_save(bpy.types.Operator):
    bl_idname = 'storyboard.desk_pause_folder_save'
    bl_label = 'Pause Folder Autosave'

    def execute(self, context):
        key = context.scene.as_pointer()
        WATCHED.pop(key, None)
        STATUS[key] = 'Folder autosave off'
        tag_redraw()
        return {'FINISHED'}


def draw_folder_save(layout, scene, project):
    if not project.source_path:
        return
    layout.separator()
    if os.name != 'nt':
        layout.label(text='Folder sync needs Windows Recycle Bin', icon='INFO')
        return
    key = scene.as_pointer()
    layout.operator('storyboard.desk_sync_folder', text='Save to Folder', icon='FILE_FOLDER').autosave = False
    if key in WATCHED:
        layout.operator('storyboard.desk_pause_folder_save', icon='PAUSE')
    else:
        layout.operator('storyboard.desk_sync_folder', text='Enable Folder Autosave', icon='TIME').autosave = True
    layout.label(text='Deletes sync to the folder', icon='ERROR')
    layout.label(text='Recovery: Recycle Bin + backup')
    if key in STATUS:
        layout.label(text=STATUS[key])
    if key in BACKUPS:
        layout.operator('wm.path_open', text='Open recovery backup', icon='FILE_FOLDER').filepath = BACKUPS[key]
    elif (backups := Path(project.source_path).parent / '.storyboard-workspace-backups').is_dir():
        layout.operator('wm.path_open', text='Open recovery backups', icon='FILE_FOLDER').filepath = str(backups)


@persistent
def _reset(*_args):
    WATCHED.clear()
    STATUS.clear()
    BACKUPS.clear()
    if bpy.app.timers.is_registered(_tick):
        bpy.app.timers.unregister(_tick)


CLASSES = (SB_OT_desk_sync_folder, SB_OT_desk_pause_folder_save)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.app.handlers.depsgraph_update_post.append(_art_changed)
    bpy.app.handlers.load_pre.append(_reset)


def unregister():
    _reset()
    bpy.app.handlers.load_pre.remove(_reset)
    bpy.app.handlers.depsgraph_update_post.remove(_art_changed)
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
