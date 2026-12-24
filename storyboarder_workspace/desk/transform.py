"""One rigid parent for the editable board stack and its camera, local to the .blend."""
from math import radians
import bpy
from bpy.props import EnumProperty
from mathutils import Euler, Vector

from .playhead import playing
from .workspace import canvas_area
from ..host.workspace import document


def source_for(scene):
    """Resolve the target even while a different workspace or scene is active."""
    if scene is None or scene.get('sb_preview'):
        return None
    if scene.get('sb_document'):
        return scene
    source = getattr(scene, 'sb_desk_source', None) or getattr(scene, 'sb_ref_source', None)
    return source if source and source.get('sb_document') else None


def get_scale(scene):
    root = scene.get('sb_transform_root')
    return root.scale.x if isinstance(root, bpy.types.Object) else 1.0


def set_scale(scene, value):
    # Orthographic framing is measured in world units, regardless of parent scale.
    root = root_for(scene)
    camera = scene.camera
    if (not root or not camera or camera.parent != root or camera.data.type != 'ORTHO'
            or camera.data.users > 1 or camera.data.library or root.scale.x <= 0):
        return
    camera.data.ortho_scale *= value / root.scale.x
    root.scale = (value,) * 3


def group_for(context, source):
    """Only target one transfer in this scene, even if several projects are open."""
    selected = context.view_layer.objects.active
    if selected and selected.get('sb_role') == 'trace':
        selected = selected.parent
    owner = None
    if selected and selected.get('sb_role') == 'reference':
        if not is_reference(source, selected):
            raise ValueError('Select an image from the linked storyboard')
        owner = selected.get('sb_desk_transfer')
    cards = [o for o in context.scene.objects if is_reference(source, o)
             and (not owner or o.get('sb_desk_transfer') == owner)]
    if not cards:
        raise ValueError('Add a board image to this 3D scene first')
    if len({o['sb_desk_transfer'] for o in cards}) != 1:
        raise ValueError('Select one image in the row you want to match')
    return sorted(cards, key=lambda o: o.get('sb_reference_index', 0))


def match_images(context, source, unlink=False):
    if context.scene.library:
        raise ValueError('Use a local 3D scene for board images')
    if source == context.scene:
        raise ValueError('Use this action in the 3D scene containing the board images')
    cards = group_for(context, source)
    root = root_for(source)
    for card in cards:
        if (card.library or len(card.users_scene) != 1 or card.constraints or card.animation_data
                or (card.parent and card.parent != root)):
            raise ValueError(f'{card.name} has a custom setup. Its transform was preserved')
    if unlink:
        if not root or not all(card.parent == root for card in cards):
            raise ValueError('Choose a row that follows the storyboard')
        matrices = [(card, root.matrix_basis @ card.matrix_parent_inverse @ card.matrix_basis)
                    for card in cards]
        for card, world in matrices:
            card.parent = None
            card.matrix_parent_inverse.identity()
            card.matrix_basis = world
        return
    if root and all(card.parent == root for card in cards):
        return
    if any(card.parent for card in cards):
        raise ValueError('Only part of this row is parented. Restore the original row first')
    anchor = cards[0].matrix_basis.copy()
    if abs(anchor.determinant()) < 1e-8:
        raise ValueError('Give the first board image a nonzero scale')
    # The first image anchors the row. Local offsets preserve the other cards
    # and traces are already children of their images.
    inverse = anchor.inverted()
    offsets = [inverse @ card.matrix_basis for card in cards]
    root = _ensure_root(source)
    for card, local in zip(cards, offsets):
        card.parent = root
        card.matrix_parent_inverse.identity()
        card.matrix_basis = local


def root_for(scene):
    root = scene.get('sb_transform_root')
    if root is not None and (
            not isinstance(root, bpy.types.Object) or root.type != 'EMPTY'
            or root.get('sb_transform_owner') != scene.get('sb_project')
            or scene.objects.get(root.name) != root):
        raise ValueError('Restore the storyboard transform in this scene or undo the unlink')
    return root


def attach_new(scene, obj):
    """New ink and rebuilt raster planes are constructed in canvas coordinates."""
    root = root_for(scene)
    if root:
        obj.parent = root


def _ensure_root(scene):
    if scene.library:
        raise ValueError('Choose an editable local storyboard')
    project = document(scene)
    camera = scene.camera
    if not camera or camera.type != 'CAMERA' or scene.objects.get(camera.name) != camera:
        raise ValueError('Restore the storyboard camera before moving the Desk')
    if camera.data.type != 'ORTHO' or camera.data.users > 1 or camera.data.library:
        raise ValueError('Use a local, single-user orthographic storyboard camera')
    root = root_for(scene)
    # Older Desks have no camera tag. Require a native orthographic canvas in that case.
    if camera.get('sb_canvas_owner') != project.id and not (
            'sb_canvas_owner' not in camera
            and camera.data.type == 'ORTHO' and camera.data.name.startswith('Storyboard Canvas')):
        raise ValueError('Choose the original Storyboard Canvas camera for this scene')
    ids = {b.id for b in project.boards}
    members = [camera] + [obj for obj in scene.objects
                           if obj.get('sb_project') == project.id and obj.get('sb_board') in ids
                           and obj.get('sb_role') in {'ink', 'raster'}]
    for obj in members + ([root] if root else []):
        if obj.library or len(obj.users_scene) != 1 or obj.constraints or (obj.animation_data and (
                obj.animation_data.action or obj.animation_data.drivers or obj.animation_data.nla_tracks)):
            raise ValueError(f'{obj.name} is shared, linked, constrained or animated. Check it before transforming')
        if obj.parent and obj.parent != root:
            raise ValueError(f'{obj.name} already has a parent. Its existing setup was preserved')
    if root:
        if any(obj.parent != root for obj in members):
            raise ValueError('A board or camera was detached. Undo the change before transforming')
        return root
    root = bpy.data.objects.new('Storyboard Transform', None)
    try:
        scene.collection.objects.link(root)
        root['sb_transform_owner'] = project.id
        root.empty_display_type = 'PLAIN_AXES'
        root.hide_select = True
        root.empty_display_size = .001
        root.lock_scale = (True, True, True)
        for obj in members:
            obj.parent = root
        scene['sb_transform_root'] = root
    except Exception:
        for obj in members:
            if obj.parent == root:
                obj.parent = None
        bpy.data.objects.remove(root, do_unlink=True)
        raise
    return root


def is_reference(scene, obj):
    return (obj is not None and obj.get('sb_role') == 'reference' and bool(obj.get('sb_desk_transfer'))
            and obj.get('sb_project') == scene.get('sb_project'))


def _reference_rotation(card):
    # On file load a different scene can still have an unevaluated matrix_world.
    # Read saved local transforms, including ordinary Empty parents.
    matrix = card.matrix_basis.copy()
    obj = card
    while obj:
        if (obj.constraints or obj.animation_data or (obj.parent and obj.parent_type != 'OBJECT')):
            raise ValueError('Choose a static board image without constraints or animated parents')
        if obj.parent:
            matrix = obj.parent.matrix_basis @ obj.matrix_parent_inverse @ matrix
        obj = obj.parent
    return matrix.to_quaternion()


def _matching_rotation(scene, context):
    selected = scene.sb_transform_reference
    if selected is None and scene != context.scene:
        candidate = context.view_layer.objects.active
        if candidate and candidate.get('sb_role') == 'trace':
            candidate = candidate.parent
        if candidate and candidate.get('sb_role') == 'reference':
            selected = candidate
    if selected:
        if not is_reference(scene, selected) or not selected.users_scene:
            raise ValueError('Choose a board image from this storyboard')
        if selected.parent and selected.parent == root_for(scene):
            raise ValueError('Unlink this row before copying its angle back to the storyboard')
        return _reference_rotation(selected)
    root = root_for(scene)
    cards = [o for o in bpy.data.objects if is_reference(scene, o) and o.users_scene
             and (not root or o.parent != root)]
    if not cards:
        raise ValueError('Use Add Board Image in 3D Scene References first, or unlink a row')
    rotation = _reference_rotation(cards[0])
    if any(abs(rotation.dot(_reference_rotation(o))) < .999999 for o in cards[1:]):
        raise ValueError('The copies face different ways. Choose one in Board Image')
    return rotation


ACTIONS = [
    ('LINK', 'Match Storyboard Transform', 'Make this row follow the original storyboard. Its first image becomes the anchor'),
    ('UNLINK', 'Unlink Board Images', 'Stop following the storyboard and keep this row in place'),
    ('FRONT', 'Stand Upright', 'Face front with a 90 degree X rotation. Keep the current position'),
    ('SIDE', 'Face Right', 'Face the right side along the positive X axis'),
    ('FLAT', 'Lay Flat', 'Face up along the Z axis. Keep the current position'),
    ('MATCH', 'Match 3D Rotation', 'Copy the angle of a 3D board image once. Leave its position and size alone'),
    ('ENABLE', 'Move, Rotate and Scale', 'Show position, rotation and scale for every board and the storyboard camera'),
    ('RESET', 'Reset Transform', 'Restore the original position and orientation of the whole Desk'),
    ('VIEW', 'Inspect in 3D', 'See the canvas from outside the camera or return to drawing in camera view'),
]


class SB_OT_transform(bpy.types.Operator):
    bl_idname = 'storyboard.transform_desk'
    bl_label = 'Storyboard Transform'
    bl_options = {'REGISTER', 'UNDO'}
    action: EnumProperty(items=ACTIONS, default='ENABLE', options={'HIDDEN', 'SKIP_SAVE'})

    @classmethod
    def description(cls, _context, properties):
        return next(hint for key, _, hint in ACTIONS if key == properties.action)

    @classmethod
    def poll(cls, context):
        source = source_for(context.scene)
        if source is None or source.library:
            cls.poll_message_set('Open or choose an editable storyboard in the Storyboard tab')
            return False
        if playing(source) or (context.screen and context.screen.is_animation_playing):
            cls.poll_message_set('Pause playback before transforming boards')
            return False
        return True

    def execute(self, context):
        scene = source_for(context.scene)
        try:
            if self.action in {'LINK', 'UNLINK'}:
                match_images(context, scene, self.action == 'UNLINK')
                context.view_layer.update()
                return {'FINISHED'}
            if self.action == 'VIEW':
                area = context.area if context.area and context.area.type == 'VIEW_3D' else canvas_area(context)
                if not area:
                    raise ValueError('Open a 3D viewport')
                root = root_for(scene)
                view = area.spaces.active.region_3d
                if scene == context.scene and view.view_perspective != 'CAMERA':
                    view.view_perspective = 'CAMERA'
                    view.view_camera_offset = (0, 0)
                    view.view_camera_zoom = 0
                    area.tag_redraw()
                    return {'FINISHED'}
                view.view_perspective = 'ORTHO'
                view.view_location = root.location if root else Vector()
                view.view_rotation = Euler((radians(58), 0, radians(35))).to_quaternion()
                view.view_distance = 11 * get_scale(scene)
                area.tag_redraw()
                return {'FINISHED'}
            rotation = _matching_rotation(scene, context) if self.action == 'MATCH' else None
            root = _ensure_root(scene)
            if self.action == 'MATCH':
                root.rotation_euler = rotation.to_euler('XYZ')
            elif self.action in {'FRONT', 'SIDE'}:
                root.rotation_euler = (radians(90), 0, radians(90) if self.action == 'SIDE' else 0)
            elif self.action in {'FLAT', 'RESET'}:
                root.rotation_euler = (0, 0, 0)
                if self.action == 'RESET':
                    root.location = (0, 0, 0)
                    set_scale(scene, 1.0)
            # A tilted camera otherwise places fresh strokes parallel to the view.
            # Keep explicit user axis/placement overrides intact.
            settings = scene.tool_settings
            sculpt = settings.gpencil_sculpt
            if self.action == 'RESET':
                if root.pop('sb_lock_to_board', False) and sculpt.lock_axis == 'AXIS_Z':
                    sculpt.lock_axis = 'VIEW'
            elif settings.gpencil_stroke_placement_view3d == 'ORIGIN' and sculpt.lock_axis == 'VIEW':
                root['sb_lock_to_board'] = True
                sculpt.lock_axis = 'AXIS_Z'
            context.view_layer.update()
            return {'FINISHED'}
        except (ValueError, RuntimeError) as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}


def draw_menu(self, context):
    if source_for(context.scene):
        self.layout.operator_menu_enum('storyboard.transform_desk', 'action', text='Storyboard Transform')
