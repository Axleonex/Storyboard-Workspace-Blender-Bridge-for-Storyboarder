"""Use the native Grease Pencil implementation available in the host."""
import bpy


LEGACY_INK = bpy.app.version < (4, 3, 0)
INK_OBJECT_TYPE = 'GPENCIL' if LEGACY_INK else 'GREASEPENCIL'
PAINT_MODE = 'PAINT_GPENCIL' if LEGACY_INK else 'PAINT_GREASE_PENCIL'
DRAW_TOOL = 'builtin_brush.Draw' if LEGACY_INK else 'builtin.brush'


def ink_data_blocks():
    store = getattr(bpy.data, 'grease_pencils_v3', None)
    return store if store is not None else bpy.data.grease_pencils


def brush_kind(brush):
    kind = getattr(brush, 'gpencil_brush_type', None)
    return kind if kind is not None else brush.gpencil_tool


def drawing_strokes(obj):
    frame = obj.data.layers.active.frames[0]
    return frame.strokes if LEGACY_INK else frame.drawing.strokes

def new_drawing(scene, project, board):
    data = ink_data_blocks().new('Storyboard Ink')
    layer = data.layers.new('Ink', set_active=True)
    layer.frames.new(1)
    if LEGACY_INK:
        layer.use_lights = False
    obj = bpy.data.objects.new('Ink ' + board.name, data)
    scene.collection.objects.link(obj)
    obj['sb_project'] = project.id
    obj['sb_board'] = board.id
    obj['sb_role'] = 'ink'
    material = bpy.data.materials.new('Storyboard Black')
    bpy.data.materials.create_gpencil_data(material)
    material.grease_pencil.color = (0.025, 0.025, 0.025, 1)
    data.materials.append(material)
    obj.location.z = .05
    from ..desk.transform import attach_new
    attach_new(scene, obj)
    board.object_name = obj.name
    return obj

class MissingDrawing(ValueError):
    """The ink object is absent and no surviving object claims this board."""


def can_create_blank(project, board):
    """An unlinked, renamed or conflicting drawing is not evidence of deletion."""
    if not board.object_name or bpy.data.objects.get(board.object_name) is not None:
        return False
    if any(other.id != board.id and other.object_name == board.object_name for other in project.boards):
        return False
    return not any(obj.get('sb_board') == board.id and
                   (obj.type == INK_OBJECT_TYPE or obj.get('sb_role') == 'ink')
                   for obj in bpy.data.objects)


def drawing_object(scene, project, board):
    obj = scene.objects.get(board.object_name)
    if obj is None or obj.type != INK_OBJECT_TYPE or obj.get('sb_project') != project.id or obj.get('sb_board') != board.id:
        if can_create_blank(project, board):
            raise MissingDrawing(f'Open {board.name} and choose Add Grease Pencil or Draw. Use Undo to recover deleted strokes.')
        raise ValueError(f'Check the existing drawing for {board.name} in the Outliner. Expected "{board.object_name}".')
    return obj

def duplicate_drawing(scene, project, original, clone):
    obj = drawing_object(scene, project, original).copy()
    obj.data = obj.data.copy()
    obj['sb_board'] = clone.id
    obj.name = 'Ink ' + clone.name
    scene.collection.objects.link(obj)
    clone.object_name = obj.name
    return obj

def add_test_stroke(obj):
    """Deterministic native stroke, also used by the original demonstration."""
    frame = obj.data.layers.active.frames[0]
    coordinates = ((-2, -.8, 0), (0, .8, 0), (2, -.8, 0))
    if LEGACY_INK:
        stroke = frame.strokes.new()
        stroke.line_width = 25
        stroke.points.add(count=len(coordinates))
        for point, position in zip(stroke.points, coordinates):
            point.co = position
            point.pressure = 1.0
            point.strength = 1.0
        return
    drawing = frame.drawing
    drawing.add_strokes([len(coordinates)])
    points = drawing.attributes['position'].data
    start = len(points) - 3
    for i, value in enumerate(coordinates):
        points[start+i].vector = value
    radius = drawing.attributes.get('radius')
    if radius:
        for p in radius.data:
            p.value = .025
    drawing.tag_positions_changed()
