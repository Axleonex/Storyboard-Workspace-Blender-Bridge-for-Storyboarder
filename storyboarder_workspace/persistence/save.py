"""Save status follows the native .blend durability boundary."""
import bpy
from bpy.app.handlers import persistent
from ..host.workspace import is_storyboard, document
from ..drawing.adapter import PAINT_MODE

STATUS = {}

def validate_art(scene):
    project = document(scene)
    from ..drawing.adapter import drawing_object
    for board in project.boards:
        drawing_object(scene, project, board)
        for layer in board.layers:
            image = bpy.data.images.get(layer.image)
            if image is None:
                raise ValueError(board.name + ': missing artwork; relink before saving/exporting')
            image.use_fake_user = True
            if image.source != 'GENERATED':
                # A clean packed image can outlive its original source path.
                if not image.packed_file or image.is_dirty:
                    image.pack()
                if not image.packed_file:
                    raise ValueError('Artwork was not embedded')
        if board.audio_path or board.audio_sound:
            sound = bpy.data.sounds.get(board.audio_sound)
            if sound is None:
                raise ValueError(board.name + ': missing audio')
            sound.use_fake_user = True
            if not sound.packed_file:
                sound.pack()
    return True

@persistent
def save_pre(_):
    for scene in bpy.data.scenes:
        if is_storyboard(scene):
            try:
                validate_art(scene)
                STATUS[scene.name] = 'Saving'
            except Exception as exc:
                # Native Blender may still save recoverable metadata. Never call it complete.
                STATUS[scene.name] = 'Incomplete: ' + str(exc)

@persistent
def save_post(_):
    for scene in bpy.data.scenes:
        if is_storyboard(scene) and STATUS.get(scene.name) == 'Saving':
            STATUS[scene.name] = 'Saved'

@persistent
def save_fail(_):
    for scene in bpy.data.scenes:
        if is_storyboard(scene):
            STATUS[scene.name] = 'Save failed; previous file retained'

@persistent
def load_post(_):
    STATUS.clear()
    for scene in bpy.data.scenes:
        if is_storyboard(scene):
            try:
                validate_art(scene)
                STATUS[scene.name] = 'Saved'
            except Exception as exc:
                STATUS[scene.name] = 'Incomplete: ' + str(exc)

@persistent
def undo_post(_):
    for scene in bpy.data.scenes:
        if is_storyboard(scene):
            STATUS[scene.name] = 'Unsaved changes'
    # Native undo can restore selection independently of a navigation command.
    # If that leaves an ambiguous destination, pause painting synchronously.
    from ..host.workspace import assert_target
    for window in bpy.context.window_manager.windows:
        scene = window.scene
        if not is_storyboard(scene):
            continue
        with bpy.context.temp_override(window=window):
            try:
                assert_target(bpy.context,scene,document(scene))
            except (ValueError,ReferenceError):
                if bpy.context.object and bpy.context.object.mode == PAINT_MODE:
                    bpy.ops.object.mode_set(mode='OBJECT')
                scene['sb_indicator'] = ''

def label(scene):
    value = STATUS.get(scene.name, 'Unsaved changes')
    if value == 'Saved':
        if bpy.data.is_dirty:
            return 'Unsaved changes'
        try:
            project = document(scene)
            for board in project.boards:
                for layer in board.layers:
                    image = bpy.data.images.get(layer.image)
                    if image is None:
                        return 'Incomplete: missing artwork'
                    if image.is_dirty:
                        return 'Unsaved artwork'
        except ValueError:
            return 'Incomplete: document needs repair'
    return value

HANDLERS = [('save_pre',save_pre),('save_post',save_post),('save_post_fail',save_fail),('load_post',load_post),('undo_post',undo_post),('redo_post',undo_post)]

def register():
    for name, fn in HANDLERS:
        group = getattr(bpy.app.handlers, name, None)
        if group is not None and fn not in group:
            group.append(fn)

def unregister():
    for name, fn in HANDLERS:
        group = getattr(bpy.app.handlers, name, None)
        if group is not None and fn in group:
            group.remove(fn)
    STATUS.clear()
