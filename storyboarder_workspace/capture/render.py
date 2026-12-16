"""Synchronous capture: one admitted render, immutable verified publication."""
from contextlib import contextmanager
from pathlib import Path
import tempfile
import bpy
from ..media.revisions import publish, verify_png
from ..host.workspace import packed_image, rebuild_raster, write_document, document
from ..domain.model import Layer

BUSY = False

@contextmanager
def render_lock():
    global BUSY
    if BUSY:
        raise ValueError('A storyboard render is already running')
    BUSY = True
    try:
        yield
    finally:
        BUSY = False

def render_scene(scene, filename, camera=None, width=None, height=None):
    """Restore every temporarily touched render setting even after exceptions."""
    filename = Path(filename).resolve()
    original = (scene.camera, scene.render.filepath, scene.render.image_settings.file_format,
                scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage)
    try:
        if camera:
            if camera.type != 'CAMERA' or camera.name not in scene.objects:
                raise ValueError('Choose a camera belonging to the source scene')
            scene.camera = camera
        if scene.camera is None:
            raise ValueError('Source scene has no camera')
        scene.render.filepath = str(filename)
        scene.render.image_settings.file_format = 'PNG'
        if width:
            scene.render.resolution_x = width; scene.render.resolution_y = height
            scene.render.resolution_percentage = 100
        bpy.ops.render.render(write_still=True, scene=scene.name)
        verify_png(filename)
        return str(filename)
    finally:
        scene.camera, scene.render.filepath, scene.render.image_settings.file_format, scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = original

def capture_board(context, target_scene, project, source_scene, camera, failpoint=None):
    if source_scene is None or source_scene == target_scene or source_scene.get('sb_preview'):
        raise ValueError('Choose a separate staging scene and its camera')
    board = project.active
    if board is None:
        raise ValueError('Create a board first')
    admitted_id = board.id
    with render_lock(), tempfile.TemporaryDirectory(prefix='storyboard-capture-') as folder:
        png = render_scene(source_scene, Path(folder)/'capture.png', camera, 960, round(960/project.aspect))
        current = document(target_scene)
        if context.window and context.window.scene != target_scene:
            raise ValueError('Board context changed during capture; previous artwork retained')
        if project.active_id != admitted_id or current.id != project.id or current.active_id != admitted_id or current.revision != project.revision:
            raise ValueError('Board selection changed during capture')
        # Windows may expose a rooted tempdir without a drive. Resolve it before
        # Python writes bytes and Blender loads them using different path rules.
        verified, _ = publish(png, Path(bpy.app.tempdir).resolve()/'storyboard-revisions'/project.id, failpoint)
        image = packed_image(verified)
        # Publish references only after verified bytes and packed native artwork exist.
        replacement = Layer('capture', verified, 1, image.name)
        previous = list(board.layers)
        try:
            board.layers = [replacement]
            rebuild_raster(target_scene, project, board)
            project.revision += 1
            write_document(target_scene, project)
        except Exception:
            board.layers = previous
            rebuild_raster(target_scene, project, board)
            raise
    return image

def render_boards(context, scene, project, directory, width=960, board_id=None):
    from ..host.workspace import show_board
    boards = [board for board in project.boards if board_id is None or board.id == board_id]
    if not boards:
        raise ValueError('Storyboard has no matching boards')
    directory = Path(directory).resolve(); directory.mkdir(parents=True, exist_ok=True)
    selected = project.active_id
    files = {}
    with render_lock():
        try:
            for board in boards:
                show_board(context, scene, project, board.id)
                files[board.id] = render_scene(scene, directory/(board.id+'.png'), width=width, height=round(width/project.aspect))
        finally:
            show_board(context, scene, project, selected)
    return files

def audio_files(project, folder):
    result = {}
    folder = Path(folder); folder.mkdir(parents=True, exist_ok=True)
    for board in project.boards:
        if not (board.audio_path or board.audio_sound):
            continue
        sound = bpy.data.sounds.get(board.audio_sound)
        if sound and sound.packed_file:
            suffix = Path(board.audio_path).suffix or '.wav'
            path = folder/(board.id+suffix)
            path.write_bytes(sound.packed_file.data)
            result[board.id] = str(path)
        elif Path(board.audio_path).is_file():
            result[board.id] = board.audio_path
        else:
            raise ValueError(board.name + ': audio is missing')
    return result

def render_export_boards(context, scene, project, directory, board_id=None):
    # Official 2.1 boardFileImageSize: short side 900, rather than arbitrary
    # playback resolution. Smaller layers load at the canvas's upper-left.
    width = round(900*project.aspect) if project.aspect >= 1 else 900
    return render_boards(context,scene,project,directory,width=width,board_id=board_id)
