"""Own one scene/document per project; reuse Blender's existing editor types."""
from pathlib import Path
import bpy
from ..domain.model import Project
from ..drawing.adapter import MissingDrawing, PAINT_MODE, new_drawing, drawing_object

HANDOFF = False
DOC_KEY = 'sb_document'
ACTIVE_BOARD_KEY = 'sb_active_board'

def eevee_engine(scene):
    engines = scene.render.bl_rna.properties['engine'].enum_items.keys()
    return 'BLENDER_EEVEE_NEXT' if 'BLENDER_EEVEE_NEXT' in engines else 'BLENDER_EEVEE'

def is_storyboard(scene):
    return bool(scene and scene.get(DOC_KEY))

def selected_board_id(scene, default, boards):
    selected = scene.get(ACTIVE_BOARD_KEY, default)
    if selected == default or any(board.id == selected for board in boards):
        return selected
    return default

def document(scene):
    text = bpy.data.texts.get(scene.get(DOC_KEY, ''))
    if text is None:
        raise ValueError('Storyboard document is missing')
    project = Project.loads(text.as_string())
    if scene.get('sb_project') != project.id:
        raise ValueError('Storyboard project identity does not match its scene')
    project.active_id = selected_board_id(scene, project.active_id, project.boards)
    return project

def write_document(scene, project):
    payload = project.dumps()
    name = scene.get(DOC_KEY, '')
    text = bpy.data.texts.get(name)
    if text is None:
        text = bpy.data.texts.new('Storyboard ' + project.id)
        text.use_fake_user = True
        scene[DOC_KEY] = text.name
    text.clear()
    text.write(payload)
    scene['sb_project'] = project.id
    scene[ACTIVE_BOARD_KEY] = project.active_id
    from ..desk.playhead import update_range
    update_range(scene, project)

def packed_image(path):
    image = bpy.data.images.load(str(path), check_existing=False)
    image.use_fake_user = True
    image.pack()
    if not image.packed_file:
        raise ValueError('Artwork could not be embedded')
    return image

def make_plane(scene, project, board, layer, index):
    image = bpy.data.images.get(layer.image)
    if image is None:
        return None
    mesh = bpy.data.meshes.new('Storyboard Canvas')
    h = 4 / project.aspect
    mesh.from_pydata([(-4,-h,0),(4,-h,0),(4,h,0),(-4,h,0)], [], [(0,1,2,3)])
    mesh.uv_layers.new()
    for loop, uv in zip(mesh.uv_layers.active.data, ((0,0),(1,0),(1,1),(0,1))):
        loop.uv = uv
    obj = bpy.data.objects.new('Art ' + board.name, mesh)
    scene.collection.objects.link(obj)
    obj.location.z = -.1 + index * .001
    obj['sb_project'] = project.id; obj['sb_board'] = board.id; obj['sb_role'] = 'raster'
    obj['sb_image'] = layer.image
    obj.hide_select = True
    from ..desk.transform import attach_new
    attach_new(scene, obj)
    material = bpy.data.materials.new('Storyboard Raster')
    material.use_nodes = True
    nodes = material.node_tree.nodes; nodes.clear()
    output = nodes.new('ShaderNodeOutputMaterial')
    texture = nodes.new('ShaderNodeTexImage'); texture.image = image
    emission = nodes.new('ShaderNodeEmission')
    transparent = nodes.new('ShaderNodeBsdfTransparent')
    mix = nodes.new('ShaderNodeMixShader')
    multiply = nodes.new('ShaderNodeMath'); multiply.operation = 'MULTIPLY'; multiply.inputs[1].default_value = layer.opacity
    links = material.node_tree.links
    links.new(texture.outputs['Color'], emission.inputs['Color'])
    links.new(texture.outputs['Alpha'], multiply.inputs[0])
    links.new(multiply.outputs[0], mix.inputs[0])
    links.new(transparent.outputs[0], mix.inputs[1]); links.new(emission.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], output.inputs['Surface'])
    if hasattr(material, 'surface_render_method'):
        material.surface_render_method = 'DITHERED'
    else:
        material.blend_method = 'HASHED'
    mesh.materials.append(material)
    return obj

def rebuild_raster(scene, project, board):
    for obj in list(scene.objects):
        if obj.get('sb_project') == project.id and obj.get('sb_board') == board.id and obj.get('sb_role') == 'raster':
            bpy.data.objects.remove(obj, do_unlink=True)
    for i, layer in enumerate(board.layers):
        make_plane(scene, project, board, layer, i)

def create_scene(context, project):
    project.validate()
    scene = bpy.data.scenes.new('Storyboard · ' + project.title)
    scene['sb_project'] = project.id
    camera = bpy.data.cameras.new('Storyboard Canvas')
    camera.type = 'ORTHO'; camera.ortho_scale = 8
    obj = bpy.data.objects.new('Storyboard Canvas', camera)
    obj.location = (0, 0, 10)
    obj['sb_canvas_owner'] = project.id
    scene.collection.objects.link(obj); scene.camera = obj
    from ..playback.timing import rate
    playback_fps = float(rate(project.fps))
    scene.render.fps = round(playback_fps)
    scene.render.fps_base = scene.render.fps / playback_fps
    scene.render.engine = eevee_engine(scene)
    scene.render.resolution_x = 960; scene.render.resolution_y = round(960/project.aspect)
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.film_transparent = False
    scene.world = bpy.data.worlds.new('Storyboard White')
    scene.world.color = (1,1,1)
    scene.world.use_nodes = True
    scene.world.node_tree.nodes['Background'].inputs['Color'].default_value = (1,1,1,1)
    scene.view_settings.view_transform = 'Standard'
    scene.view_settings.look = 'None'
    for board in project.boards:
        for layer in board.layers:
            if Path(layer.path).is_file():
                layer.image = packed_image(layer.path).name
        if board.audio_path and Path(board.audio_path).is_file():
            sound = bpy.data.sounds.load(board.audio_path, check_existing=False)
            sound.use_fake_user = True; sound.pack(); board.audio_sound = sound.name
        new_drawing(scene, project, board)
        rebuild_raster(scene, project, board)
    write_document(scene, project)
    if context.window:
        context.window.scene = scene
    show_board(context, scene, project, project.active_id)
    return scene

def ensure_workspace(context):
    # All authoring entry points share the same native desk. The desk adapter
    # creates/reuses only its own workspace and retains the caller's scene.
    from ..desk.workspace import open_desk
    return open_desk(context)


def show_board(context, scene, project, board_id, *, seek_timeline=False, scrub=False, bind_details=True,
               allow_missing_ink=False):
    global HANDOFF
    from ..desk.playhead import clear_scrub, playing
    if playing(scene):
        raise ValueError('Stop Timeline playback before changing the drawing board')
    if HANDOFF:
        raise ValueError('Board handoff is already in progress')
    board = next((b for b in project.boards if b.id == board_id), None)
    if board is None:
        if not project.boards:
            return
        raise ValueError('Board identity is missing')
    try:
        obj = drawing_object(scene, project, board)
    except MissingDrawing:
        if not allow_missing_ink:
            raise
        # An empty card can still show its text and reference images. Never
        # create ink here or leave the previous card's drawing active.
        obj = None
    frame = 1
    if seek_timeline:
        from ..reference.timing import ranges

        fps = scene.render.fps / scene.render.fps_base
        frame = next(start for owner, start, _end in ranges(project, fps) if owner == board_id)
    clear_scrub(scene)
    HANDOFF = True
    try:
        paint = context.object and context.object.mode == PAINT_MODE
        if context.object and context.object.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        layers = scene.view_layers if scrub else (context.view_layer,)
        for other in scene.objects:
            if other.get('sb_project') == project.id and other.get('sb_board'):
                visible = other.get('sb_board') == board_id
                if other.hide_render == visible:
                    other.hide_render = not visible
                for layer in layers:
                    if other.name not in layer.objects:
                        continue
                    if other.hide_get(view_layer=layer) == visible:
                        other.hide_set(not visible, view_layer=layer)
                    if other.select_get(view_layer=layer) != (other == obj):
                        other.select_set(other == obj, view_layer=layer)
        for layer in layers:
            if obj is None or obj.name in layer.objects:
                layer.objects.active = obj
        if scrub:
            # Keep the playhead where the user scrubbed and avoid rewriting the
            # embedded storyboard document on each cut.
            scene[ACTIVE_BOARD_KEY] = board_id
        else:
            scene.frame_set(frame)
            project.active_id = board_id
            write_document(scene, project)
        scene['sb_indicator'] = board_id
        # Auto Key would create an extra ink frame at a later Timeline cut.
        if obj is not None and paint and not scrub and (frame == 1 or not scene.tool_settings.use_keyframe_insert_auto):
            bpy.ops.object.mode_set(mode=PAINT_MODE)
    finally:
        HANDOFF = False
    if bind_details and not scrub:
        from ..capture.render import BUSY

        if BUSY:
            return  # Temporary render selections leave the editor's drafts alone.
        from ..desk.operators import sync_details
        from ..reference.display import tag_redraw

        if sync_details(scene, project=project):
            tag_redraw()

def assert_target(context, scene, project):
    from ..desk.playhead import active, playing
    if playing(scene):
        raise ValueError('Stop Timeline playback before editing artwork')
    if active(scene):
        raise ValueError('Select the Timeline board or choose Draw before editing artwork')
    if HANDOFF or not project.active or scene.get('sb_indicator') != project.active_id:
        raise ValueError('Wait for the board canvas and selection to agree')
    obj = drawing_object(scene, project, project.active)
    if context.view_layer.objects.active != obj or obj.hide_get():
        raise ValueError('Select the active board before drawing')
    return obj
