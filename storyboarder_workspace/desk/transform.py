"""One rigid parent for the editable board stack and its camera, local to the .blend."""
from math import radians
import bpy
from bpy.props import EnumProperty
from mathutils import Euler, Vector

from .playhead import playing
from .workspace import canvas_area
from ..host.workspace import document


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
    project = document(scene)
    camera = scene.camera
    if not camera or camera.type != 'CAMERA' or scene.objects.get(camera.name) != camera:
        raise ValueError('Restore the storyboard camera before moving the Desk')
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


def _matching_rotation(scene):
    selected = scene.sb_transform_reference
    if selected:
        if not is_reference(scene, selected) or not selected.users_scene:
            raise ValueError('Choose a board image from this storyboard')
        return _reference_rotation(selected)
    cards = [o for o in bpy.data.objects if is_reference(scene, o) and o.users_scene]
    if not cards:
        raise ValueError('Use Add Board Image in 3D Scene References first')
    rotation = _reference_rotation(cards[0])
    if any(abs(rotation.dot(_reference_rotation(o))) < .999999 for o in cards[1:]):
        raise ValueError('The copies face different ways. Choose one in Board Image')
    return rotation


ACTIONS = [
    ('FRONT', 'Stand Upright', 'Face front with a 90 degree X rotation. Keep the current position'),
    ('SIDE', 'Face Right', 'Face the right side along the positive X axis'),
    ('FLAT', 'Lay Flat', 'Face up along the Z axis. Keep the current position'),
    ('MATCH', 'Match 3D Rotation', 'Copy the angle of a 3D board image once. Leave its position and size alone'),
    ('ENABLE', 'Move and Rotate', 'Show position and rotation fields for every board and the Desk camera'),
    ('RESET', 'Reset Transform', 'Restore the original position and orientation of the whole Desk'),
    ('VIEW', 'Inspect in 3D', 'See the canvas from outside the camera or return to drawing in camera view'),
]


class SB_OT_transform(bpy.types.Operator):
    bl_idname = 'storyboard.transform_desk'
    bl_label = 'Storyboard Transform'
    bl_options = {'REGISTER', 'UNDO'}
    action: EnumProperty(items=ACTIONS, options={'HIDDEN', 'SKIP_SAVE'})

    @classmethod
    def description(cls, _context, properties):
        return next(hint for key, _, hint in ACTIONS if key == properties.action)

    @classmethod
    def poll(cls, context):
        if not context.scene or not context.scene.get('sb_document'):
            cls.poll_message_set('Open a storyboard in the Desk')
            return False
        if playing(context.scene) or (context.screen and context.screen.is_animation_playing):
            cls.poll_message_set('Pause playback before transforming boards')
            return False
        return True

    def execute(self, context):
        scene = context.scene
        try:
            if self.action == 'VIEW':
                area = canvas_area(context)
                if not area:
                    raise ValueError('Open the 3D viewport in the Desk')
                root = root_for(scene)
                view = area.spaces.active.region_3d
                if view.view_perspective != 'CAMERA':
                    from .workspace import fit_canvas
                    fit_canvas(context)
                    return {'FINISHED'}
                view.view_perspective = 'ORTHO'
                view.view_location = root.location if root else Vector()
                view.view_rotation = Euler((radians(58), 0, radians(35))).to_quaternion()
                view.view_distance = 11
                area.tag_redraw()
                return {'FINISHED'}
            rotation = _matching_rotation(scene) if self.action == 'MATCH' else None
            root = _ensure_root(scene)
            if self.action == 'MATCH':
                root.rotation_euler = rotation.to_euler('XYZ')
            elif self.action in {'FRONT', 'SIDE'}:
                root.rotation_euler = (radians(90), 0, radians(90) if self.action == 'SIDE' else 0)
            elif self.action in {'FLAT', 'RESET'}:
                root.rotation_euler = (0, 0, 0)
                if self.action == 'RESET':
                    root.location = (0, 0, 0)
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
    if context.scene and context.scene.get('sb_document'):
        self.layout.operator_menu_enum('storyboard.transform_desk', 'action', text='Storyboard Transform')
