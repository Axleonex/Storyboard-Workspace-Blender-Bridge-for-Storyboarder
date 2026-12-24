"""Packed board snapshots in a scoped native Timeline filmstrip.

Geometry stays importable without bpy. Rendering is explicit and transactional;
the drawing callback never renders, changes selection or writes the document.
"""
from collections import OrderedDict
from decimal import Decimal
from functools import lru_cache
import json
import math
import tempfile
from typing import NamedTuple

from ..domain.model import Project
from ..playback.timing import rate
from ..reference.timing import board_at_frame, fit_image, ranges

CACHE = 'sb_desk_cache'
OWNER = 'sb_desk_thumbnail'
DRAW_HANDLE = None
KEYMAPS = []
CLASSES = ()
TEXTURES = OrderedDict()
DRAW_ERRORS = {}
REFRESHING = False


class CardSnapshot(NamedTuple):
    id: str
    name: str
    duration_ms: float
    object_name: str
    notes: str
    dialogue: str


class TimelineSnapshot(NamedTuple):
    id: str
    active_id: str
    revision: int
    aspect: float
    boards: tuple[CardSnapshot, ...]


@lru_cache(maxsize=4)
def _timeline_snapshot(payload, project_id, fps):
    project = Project.loads(payload)
    if project.id != project_id:
        raise ValueError('Storyboard project identity does not match its scene')
    cards = tuple(CardSnapshot(b.id, b.name, b.duration_ms, b.object_name, b.notes, b.dialogue)
                  for b in project.boards)
    snapshot = TimelineSnapshot(project.id, project.active_id, project.revision, project.aspect, cards)
    return snapshot, tuple(ranges(project, fps))


def timeline_snapshot(scene, target=None):
    import bpy

    from ..host.workspace import DOC_KEY, selected_board_id

    text = bpy.data.texts.get(scene.get(DOC_KEY, ''))
    if text is None:
        raise ValueError('Storyboard document is missing')
    # Exact document contents also cover undo, reload and edits that keep the revision.
    target = target or scene
    snapshot, marks = _timeline_snapshot(text.as_string(), scene.get('sb_project'),
                                         target.render.fps / target.render.fps_base)
    if target != scene and getattr(target, 'sb_ref_source', None) == scene:
        offset = target.sb_ref_start - 1
        if offset:
            marks = tuple((key, start + offset, end + offset) for key, start, end in marks)
    selected = selected_board_id(scene, snapshot.active_id, snapshot.boards)
    if selected != snapshot.active_id:
        snapshot = snapshot._replace(active_id=selected)
    return snapshot, marks


def page_start(count, capacity, offset=0, direction=0, active=None):
    """Clamp paging, optionally reveal one active card without moving other pages."""
    count = max(0, int(count)); capacity = max(1, int(capacity))
    offset = max(0, min(int(offset), max(0, count-capacity)))
    if direction:
        offset += int(direction)*capacity
    if active is not None and count:
        active = max(0, min(int(active), count-1))
        if active < offset:
            offset = active
        elif active >= offset+capacity:
            offset = active-capacity+1
    return max(0, min(offset, max(0, count-capacity)))


def layout(width, height, count, offset=0, scale=1, aspect=16/9):
    """Return bounded card/image rectangles in WINDOW-region pixel coordinates."""
    width = max(0, float(width)); height = max(0, float(height))
    count = max(0, int(count)); scale = max(.5, min(3, float(scale)))
    result = {'cards': [], 'offset': 0, 'capacity': 0, 'count': count}
    if width < 24*scale or height < 64*scale or not count:
        return result
    gap = min(8*scale, width/8)
    banner = 24*scale; bottom = 8*scale
    available = width-2*gap
    capacity = max(1, int((available+gap)/(168*scale+gap)))
    capacity = min(count, capacity)
    card_width = min(224*scale, (available-gap*(capacity-1))/capacity)
    card_height = height-banner-bottom
    offset = page_start(count, capacity, offset)
    result.update(offset=offset, capacity=capacity)
    aspect = float(aspect) if math.isfinite(float(aspect)) and float(aspect) > 0 else 16/9
    for index in range(offset, min(count, offset+capacity)):
        x = gap+(index-offset)*(card_width+gap); y = bottom
        inner_w = max(1, card_width-8*scale)
        inner_h = max(1, card_height-32*scale)
        iw = min(inner_w, inner_h*aspect); ih = iw/aspect
        ix = x+(card_width-iw)/2; iy = y+24*scale+(inner_h-ih)/2
        result['cards'].append({'index': index, 'rect': (x, y, card_width, card_height),
                                'image': (ix, iy, iw, ih)})
    return result


def timeline_layout(width, height, marks, first, last, frame, scale=1, aspect=16/9, *, standard=False):
    """Place each visible card on its actual half-open Timeline frame interval."""
    # Keep the native ruler and scrub area clear. On a standard Timeline only
    # use a bounded lane below the ruler so keyframes remain visible below it.
    top = 25 * scale
    if standard:
        bottom = min(height, max(12 * scale, height - top - 80 * scale))
    else:
        bottom = min(height, 38 * scale)
    card_height = max(0, height - bottom - top)
    compact = standard and card_height < 46 * scale
    geometry = {'cards': [], 'bottom': bottom, 'playhead_x': None, 'compact': compact,
                'active_id': board_at_frame(marks, frame)}
    if width <= 0 or last <= first or card_height < (10 if standard else 16)*scale:
        return geometry
    pixels_per_frame = width / (last-first)
    if first <= frame < last:
        geometry['playhead_x'] = (frame-first)*pixels_per_frame
    for index, (_, start, end) in enumerate(marks):
        if end <= start or end <= first or start >= last:
            continue
        left = (max(start, first)-first)*pixels_per_frame
        right = (min(end, last)-first)*pixels_per_frame
        card_width = right-left
        padding = min(4*scale, card_width/4)
        caption = (2 if compact else 21) * scale
        image = fit_image(left+padding, bottom+caption,
                          card_width-2*padding, max(0, card_height-caption-4*scale), aspect)
        geometry['cards'].append({'index': index, 'rect': (left,bottom,card_width,card_height),
                                  'image': image})
    return geometry


def hit_test(geometry, x, y):
    for card in geometry['cards']:
        left, bottom, width, height = card['rect']
        if left <= x < left+width and bottom <= y < bottom+height:
            return card['index']
    return None


def is_strip_area(context):
    workspace = context.workspace
    area = context.area
    if not workspace or not workspace.get('sb_desk') or not area or area.type != 'DOPESHEET_EDITOR':
        return False
    if area.spaces.active.mode != 'TIMELINE' or not context.screen:
        return False
    candidates = [a for a in context.screen.areas
                  if a.type == 'DOPESHEET_EDITOR' and a.spaces.active.mode == 'TIMELINE']
    return bool(candidates and area == min(candidates, key=lambda a: (a.y, -a.width)))


def timeline_property(context):
    # The standard overlay never takes over a Dope Sheet, Action Editor or NLA.
    area = context.area
    if (not context.workspace or not context.screen or not area or area.type != 'DOPESHEET_EDITOR'
            or area.spaces.active.mode != 'TIMELINE'):
        return None
    if context.workspace.get('sb_desk'):
        return 'sb_show_desk_cards' if is_strip_area(context) else None
    return 'sb_show_standard_cards'


def timeline_source(context, *, include_hidden=False):
    prop = timeline_property(context)
    if prop:
        from .transform import source_for
        source = source_for(context.scene)
        if source and (include_hidden or getattr(source, prop, False)):
            return source
    return None


def desk_controls(context):
    return bool(is_strip_area(context) and context.scene.get('sb_document')
                and context.scene.sb_show_desk_cards)


def cache(scene):
    try:
        data = json.loads(scene.get(CACHE, ''))
        if data.get('schema') != 1 or not isinstance(data.get('boards'), list):
            return None
        if not isinstance(data.get('project'), str) or any(
                not isinstance(row, dict) or not isinstance(row.get('id'), str)
                or not isinstance(row.get('image'), str) for row in data['boards']):
            return None
        return data
    except (TypeError, ValueError, AttributeError):
        return None


def stale(scene, project=None):
    from ..host.workspace import document
    import bpy
    project = project or document(scene)
    data = cache(scene)
    return bool(not data or data.get('project') != project.id
                or data.get('revision') != project.revision
                or scene.get('sb_desk_cache_stale', False)
                or [r['id'] for r in data['boards']] != [b.id for b in project.boards]
                or any(not bpy.data.images.get(r['image']) for r in data['boards']))


def tag_redraw():
    import bpy
    if hasattr(bpy.data, 'screens'):
        for screen in bpy.data.screens:
            for area in screen.areas:
                if area.type == 'DOPESHEET_EDITOR':
                    area.tag_redraw()


def _remove_owned(images, project_id):
    import bpy
    for name in images:
        image = bpy.data.images.get(name)
        if image and image.get(OWNER) == project_id and image.users-int(image.use_fake_user) == 0:
            bpy.data.images.remove(image)


def refresh(context):
    """Publish a fully packed set only after every render/load has succeeded."""
    global REFRESHING
    import bpy
    from ..host.workspace import document, packed_image
    from ..capture.render import render_boards
    from ..persistence.save import validate_art
    if REFRESHING:
        raise ValueError('Thumbnail refresh is already running. Wait for it to finish.')
    scene = context.scene
    project = document(scene)
    validate_art(scene)
    if not project.boards:
        raise ValueError('Add a board before refreshing thumbnails.')
    previous = cache(scene)
    loaded = []
    frame = scene.frame_current
    REFRESHING = True
    try:
        with tempfile.TemporaryDirectory(prefix='storyboard-desk-') as folder:
            rendered = render_boards(context, scene, project, folder, width=320)
            rows = []
            for board in project.boards:
                image = packed_image(rendered[board.id])
                image.name = 'Desk thumbnail ' + board.name
                image[OWNER] = project.id
                loaded.append(image.name)
                rows.append({'id': board.id, 'name': board.name, 'duration_ms': board.duration_ms,
                             'image': image.name})
        # Consume geometry notifications caused by the synchronous render pass
        # before clearing the dirty flag. Later pen edits mark it stale again.
        context.view_layer.update()
        payload = {'schema': 1, 'project': project.id, 'revision': project.revision,
                   'aspect': project.aspect, 'boards': rows}
        scene[CACHE] = json.dumps(payload)
        scene['sb_desk_cache_stale'] = False
        TEXTURES.clear()
        if previous:
            _remove_owned([r['image'] for r in previous['boards']], project.id)
        DRAW_ERRORS.pop(scene.name, None)
        tag_redraw()
        return rows
    except Exception:
        _remove_owned(loaded, project.id)
        raise
    finally:
        scene.frame_set(frame)
        REFRESHING = False


def _window_region(context):
    return next((region for region in context.area.regions if region.type == 'WINDOW'), None)


def _marks(scene, project):
    return ranges(project, scene.render.fps / scene.render.fps_base)


def _duration_for_frames(project, index, start_frame, frames, fps):
    if frames == 0:
        return 0.0
    elapsed_ms = sum((Decimal(str(board.duration_ms)) for board in project.boards[:index]), Decimal(0))
    frame_rate = rate(fps)
    # Place the new cut at the center of its frame. The authored start can be
    # fractional even when the Timeline displays an integer start frame.
    end_ms = Decimal(start_frame - 1 + frames) * 1000 * frame_rate.denominator / frame_rate.numerator
    duration_ms = end_ms - elapsed_ms
    if duration_ms > 86_400_000:
        raise ValueError('Board length cannot exceed 24 hours')
    return float(duration_ms)


def set_board_duration(scene, project_id, board_id, *, frames=None, duration_ms=None):
    from ..host.workspace import document, write_document
    from ..reference.display import tag_redraw as redraw_board_views
    from .playhead import frame_changed, playing

    if REFRESHING or not scene or playing(scene):
        return False
    project = document(scene)
    if project_id != project.id:
        raise ValueError('The storyboard changed. Select the board again')
    index = next((i for i, board in enumerate(project.boards) if board.id == board_id), None)
    if index is None:
        raise ValueError('The board was removed. Select another board')
    board = project.boards[index]
    if frames is not None:
        _, start, end = _marks(scene, project)[index]
        if frames == end - start:
            return False
        fps = scene.render.fps / scene.render.fps_base
        duration_ms = _duration_for_frames(project, index, start, frames, fps)
    if duration_ms == board.duration_ms:
        return False
    board.duration_ms = duration_ms
    project.revision += 1
    write_document(scene, project)
    frame_changed(scene)
    redraw_board_views()
    return True


def _geometry(context, project, marks=None):
    from .playhead import active as preview_board, playing
    scale = context.preferences.system.ui_scale
    region = _window_region(context)
    scene = context.scene
    standard = bool(getattr(context, 'workspace', None) and not context.workspace.get('sb_desk'))
    if standard or not scene.get('sb_document') or scene.sb_desk_strip_mode == 'TIMELINE':
        first = region.view2d.region_to_view(0, 0)[0]
        last = region.view2d.region_to_view(region.width, 0)[0]
        cuts = _marks(scene, project) if marks is None else marks
        geometry = timeline_layout(region.width, region.height, cuts, first, last,
                                   scene.frame_current, scale, project.aspect, standard=standard)
        # The ruler keeps moving in manual mode, but the outlined card stays selected.
        if scene.get('sb_document') and scene.sb_desk_disable_timeline_display and not playing(scene):
            geometry['active_id'] = project.active_id
        return geometry

    offset = scene.get('sb_desk_strip_offset', 0)
    geometry = layout(region.width, region.height, len(project.boards), offset, scale, project.aspect)
    preview = preview_board(scene)
    if preview and geometry['capacity']:
        index = next((i for i, board in enumerate(project.boards) if board.id == preview), None)
        offset = page_start(geometry['count'], geometry['capacity'], offset, active=index)
        if offset != geometry['offset']:
            geometry = layout(region.width, region.height, len(project.boards), offset, scale, project.aspect)
    geometry['active_id'] = preview or project.active_id
    return geometry


def select_index(context, index):
    """Select with a canvas override; Timeline events cannot become paint input."""
    from ..host.workspace import document, show_board
    project = document(context.scene)
    if index < 0 or index >= len(project.boards):
        raise ValueError('That board is no longer available. Refresh the filmstrip.')
    canvas = next((a for a in context.screen.areas if a.type == 'VIEW_3D'), None)
    if canvas:
        region = next((r for r in canvas.regions if r.type == 'WINDOW'), None)
        with context.temp_override(area=canvas, region=region):
            show_board(context, context.scene, project, project.boards[index].id, allow_missing_ink=True)
    else:
        show_board(context, context.scene, project, project.boards[index].id, allow_missing_ink=True)
    tag_redraw()
    return project.boards[index].id


def draw():
    import bpy
    context = bpy.context
    source = timeline_source(context)
    if not source:
        return
    import blf
    import gpu
    from gpu_extras.batch import batch_for_shader
    old_blend = gpu.state.blend_get()
    try:
        project, marks = timeline_snapshot(source, context.scene)
        geometry = _geometry(context, project, marks)
        flat = gpu.shader.from_builtin('UNIFORM_COLOR')
        # Image datablock textures sample in scene-linear space; this UI draw
        # target expects sRGB, matching Blender's documented 2D image example.
        image_shader = gpu.shader.from_builtin('IMAGE_SCENE_LINEAR_TO_REC709_SRGB')
        scale = context.preferences.system.ui_scale
        colors = {'ground': (.145, .145, .145, 1), 'surface': (.212, .212, .212, 1),
                  'ink': (.95, .95, .95, 1), 'muted': (.745, .745, .745, 1),
                  'accent': (.957, .725, .259, 1), 'playhead': (.42, .66, .98, 1)}
        def rect(x, y, w, h, color):
            gpu.state.blend_set('ALPHA')
            flat.bind(); flat.uniform_float('color', color)
            batch_for_shader(flat, 'TRI_FAN', {'pos': [(x,y),(x+w,y),(x+w,y+h),(x,y+h)]}).draw(flat)
        def label(text, x, y, width, active=False):
            blf.size(0, int(12*scale)); blf.color(0, *colors['ink' if active else 'muted'])
            while text and blf.dimensions(0, text)[0] > width:
                text = text[:-1]
            blf.position(0, x, y, 0); blf.draw(0, text)
        timeline = 'playhead_x' in geometry
        bottom = geometry.get('bottom', 0)
        strip_height = context.region.height-bottom-(25*scale if timeline else 0)
        if strip_height <= 0 or (timeline and not geometry['cards']):
            return
        rect(0, bottom, context.region.width, strip_height, colors['ground'])
        data = cache(source)
        cached = {r['id']: r for r in data['boards']} if data and data.get('project') == project.id else {}
        visible = geometry['cards']
        if not timeline:
            message = ''
            if not cached:
                message = 'Refresh thumbnails to show artwork'
            elif stale(context.scene, project):
                message = 'Artwork changed - Refresh thumbnails'
            if visible:
                page = f'{visible[0]["index"]+1}-{visible[-1]["index"]+1} of {len(project.boards)}  |  Wheel to page'
                message = f'{message}  |  {page}' if message else page
            if message:
                label(message, 8*scale, context.region.height-18*scale, context.region.width-16*scale)
        active_id = geometry['active_id']
        for card in visible:
            board = project.boards[card['index']]
            active = board.id == active_id
            x,y,w,h = card['rect']
            rect(x,y,w,h, colors['accent'] if active else colors['surface'])
            inset = min(2*scale, w/3, h/3)
            if active:
                rect(x+inset,y+inset,w-2*inset,h-2*inset,colors['surface'])
            else:
                rect(x,y,min(.9,w),h,colors['ground'])
            row = cached.get(board.id)
            image = bpy.data.images.get(row['image']) if row else None
            ix,iy,iw,ih = card['image']
            if image and iw >= 2 and ih >= 2:
                key = (image.as_pointer(), image.name)
                texture = TEXTURES.get(key)
                if texture is None:
                    texture = gpu.texture.from_image(image); TEXTURES[key] = texture
                    if len(TEXTURES)>64:
                        TEXTURES.popitem(last=False)
                else:
                    TEXTURES.move_to_end(key)
                gpu.state.blend_set('ALPHA')
                image_shader.bind(); image_shader.uniform_sampler('image', texture)
                batch_for_shader(image_shader,'TRI_FAN', {
                    'pos': [(ix,iy),(ix+iw,iy),(ix+iw,iy+ih),(ix,iy+ih)],
                    'texCoord': [(0,0),(1,0),(1,1),(0,1)]}).draw(image_shader)
            if geometry.get('compact'):
                if not image and w > 20*scale and h > 14*scale:
                    label(str(card['index']+1), x+5*scale, y+3*scale, w-8*scale, active)
            elif w > 20*scale:
                label(f'{card["index"]+1}. {board.name}  {board.duration_ms/1000:g}s',
                      x+6*scale,y+7*scale,w-12*scale,active)
        playhead_x = geometry.get('playhead_x')
        if playhead_x is not None:
            rect(playhead_x, bottom, scale, strip_height, colors['playhead'])
        DRAW_ERRORS.pop(context.scene.name, None)
    except Exception as exc:
        DRAW_ERRORS[context.scene.name] = str(exc)
    finally:
        gpu.state.blend_set(old_blend)


def draw_visibility(self, context):
    source = timeline_source(context, include_hidden=True)
    if source:
        prop = timeline_property(context)
        self.layout.prop(source, prop, text='Boards')
        if getattr(source, prop) and context.area.height < 80 * context.preferences.system.ui_scale:
            self.layout.label(text='Drag Timeline edge up')


def draw_header(self, context):
    if not timeline_source(context):
        return
    row = self.layout.row(align=True)
    if not desk_controls(context):
        row.operator('storyboard.desk_fit_timeline', text='Fit Boards')
        row.operator('storyboard.desk_refresh', text='', icon='FILE_REFRESH')
        return
    row.prop(context.scene, 'sb_desk_strip_mode', text='')
    if context.scene.sb_desk_strip_mode == 'TIMELINE':
        row.operator('storyboard.desk_fit_timeline', text='Fit Boards')
        row.operator('storyboard.desk_board_length', icon='TIME')
    else:
        row.operator('storyboard.desk_page', text='', icon='TRIA_LEFT').direction = -1
        row.operator('storyboard.desk_page', text='', icon='TRIA_RIGHT').direction = 1
    row.operator('storyboard.desk_refresh', text='', icon='FILE_REFRESH')


def _update_board_length(props, context):
    import bpy

    scene = context.scene if context else None
    if not props.board_id or not scene or props.scene_key != str(scene.as_pointer()):
        return
    bpy.ops.storyboard.desk_set_board_length(
        board_id=props.board_id, project_id=props.project_id, frames=props.frames)


def _classes():
    import bpy
    from bpy.props import IntProperty, StringProperty

    class SB_OT_desk_refresh(bpy.types.Operator):
        bl_idname = 'storyboard.desk_refresh'; bl_label = 'Refresh Thumbnails'
        bl_description = 'Build packed snapshots of every board; refresh after drawing or timing changes'
        @classmethod
        def poll(cls, context):
            from .transform import source_for
            from .playhead import playing
            source = source_for(context.scene)
            if not source or source.library or REFRESHING or playing(source) or (
                    context.screen and context.screen.is_animation_playing):
                cls.poll_message_set('Choose a local storyboard and pause playback to refresh')
                return False
            if source != context.scene and context.mode != 'OBJECT':
                cls.poll_message_set('Switch to Object Mode to refresh the linked storyboard')
                return False
            return True

        def execute(self, context):
            from .transform import source_for
            current = context.scene
            source = source_for(current)
            try:
                if source == current:
                    rows = refresh(context)
                else:
                    try:
                        context.window.scene = source
                        rows = refresh(context)
                    finally:
                        context.window.scene = current
                self.report({'INFO'}, f'{len(rows)} board thumbnails refreshed')
                return {'FINISHED'}
            except Exception as exc:
                self.report({'ERROR'}, str(exc)); return {'CANCELLED'}

    class SB_OT_desk_click(bpy.types.Operator):
        bl_idname = 'storyboard.desk_click'; bl_label = 'Select Storyboard Card'
        @classmethod
        def poll(cls, context):
            return desk_controls(context) and context.scene.sb_desk_strip_mode == 'CARDS'
        def invoke(self, context, event):
            if context.region.type != 'WINDOW':
                return {'PASS_THROUGH'}
            from ..host.workspace import document
            try:
                index = hit_test(_geometry(context, document(context.scene)), event.mouse_region_x, event.mouse_region_y)
                if index is None:
                    return {'PASS_THROUGH'}
                select_index(context, index)
                return {'FINISHED'}
            except Exception as exc:
                self.report({'ERROR'}, str(exc)); return {'CANCELLED'}

    class SB_OT_desk_page(bpy.types.Operator):
        bl_idname = 'storyboard.desk_page'; bl_label = 'Page Storyboard Filmstrip'
        direction: IntProperty(default=1, min=-1, max=1)
        @classmethod
        def poll(cls, context):
            return desk_controls(context) and context.scene.sb_desk_strip_mode == 'CARDS'
        def execute(self, context):
            from ..host.workspace import document
            geometry = _geometry(context, document(context.scene))
            context.scene['sb_desk_strip_offset'] = page_start(geometry['count'], geometry['capacity'],
                                                            geometry['offset'], self.direction)
            tag_redraw()
            return {'FINISHED'}
        def invoke(self, context, event):
            if context.region.type != 'WINDOW':
                return {'PASS_THROUGH'}
            return self.execute(context)

    class SB_OT_desk_fit_timeline(bpy.types.Operator):
        bl_idname = 'storyboard.desk_fit_timeline'
        bl_label = 'Fit Storyboard Timeline'
        bl_description = 'Fit all board exposures in the Timeline without changing board duration'

        @classmethod
        def poll(cls, context):
            return bool(timeline_source(context))

        def execute(self, context):
            region = _window_region(context)
            _, marks = timeline_snapshot(timeline_source(context), context.scene)
            if not region or not marks or not region.width:
                return {'CANCELLED'}
            first = region.view2d.region_to_view(0, 0)[0]
            last = region.view2d.region_to_view(region.width, 0)[0]
            if last <= first:
                return {'CANCELLED'}
            start, end = marks[0][1], marks[-1][2]
            margin = max(2, (end-start)*.02)
            factor = region.width/(last-first)
            with context.temp_override(region=region):
                return bpy.ops.view2d.zoom_border(
                    xmin=math.floor((start-margin-first)*factor),
                    xmax=math.ceil((end+margin-first)*factor),
                    ymin=0, ymax=region.height, wait_for_input=False)

    class SB_OT_desk_board_length(bpy.types.Operator):
        bl_idname = 'storyboard.desk_board_length'
        bl_label = 'Board Length'
        bl_description = 'Set the frame count of the board under the playhead or the selected board'

        frames: IntProperty(name='Frames', min=0, soft_max=600,
                            description='Drag to resize or type an exact frame count',
                            update=_update_board_length)
        board_id: StringProperty(options={'HIDDEN', 'SKIP_SAVE'})
        board_name: StringProperty(options={'HIDDEN', 'SKIP_SAVE'})
        project_id: StringProperty(options={'HIDDEN', 'SKIP_SAVE'})
        scene_key: StringProperty(options={'HIDDEN', 'SKIP_SAVE'})

        @classmethod
        def poll(cls, context):
            from .playhead import playing

            scene = context.scene
            return bool(scene and desk_controls(context)
                        and scene.sb_desk_strip_mode == 'TIMELINE' and not REFRESHING
                        and not playing(scene))

        def invoke(self, context, _event):
            scene = context.scene
            try:
                project, marks = timeline_snapshot(scene)
                board_id = project.active_id
                if not scene.sb_desk_disable_timeline_display:
                    board_id = board_at_frame(marks, scene.frame_current) or board_id
                for board, (_, start, end) in zip(project.boards, marks):
                    if board.id == board_id:
                        # Initializing the slider should not apply an edit.
                        self.board_id = ''
                        self.frames = end - start
                        self.board_id = board.id
                        self.board_name = board.name
                        self.project_id = project.id
                        self.scene_key = str(scene.as_pointer())
                        return context.window_manager.invoke_popup(self)
                raise ValueError('Add a board before setting its length')
            except (ReferenceError, RuntimeError, ValueError) as exc:
                self.report({'ERROR'}, str(exc))
                return {'CANCELLED'}

        def draw(self, context):
            self.layout.label(text=self.board_name)
            self.layout.prop(self, 'frames', slider=True)
            if self.frames == 0:
                self.layout.label(text='Zero frames hides this board on the Timeline', icon='INFO')

    class SB_OT_desk_set_board_length(bpy.types.Operator):
        bl_idname = 'storyboard.desk_set_board_length'
        bl_label = 'Resize Storyboard Board'
        bl_options = {'INTERNAL', 'UNDO_GROUPED'}

        frames: IntProperty(min=0)
        board_id: StringProperty(options={'HIDDEN', 'SKIP_SAVE'})
        project_id: StringProperty(options={'HIDDEN', 'SKIP_SAVE'})

        def execute(self, context):
            try:
                changed = set_board_duration(context.scene, self.project_id, self.board_id, frames=self.frames)
                return {'FINISHED'} if changed else {'CANCELLED'}
            except (ReferenceError, RuntimeError, ValueError) as exc:
                self.report({'ERROR'}, str(exc))
                return {'CANCELLED'}

    return (SB_OT_desk_refresh, SB_OT_desk_click, SB_OT_desk_page, SB_OT_desk_fit_timeline,
            SB_OT_desk_board_length, SB_OT_desk_set_board_length)


def art_changed(scene, depsgraph):
    if REFRESHING or not scene.get('sb_document') or not scene.get(CACHE):
        return
    for update in depsgraph.updates:
        value = update.id
        kind = value.bl_rna.identifier
        obj_data = getattr(value, 'data', None)
        if ('GreasePencil' in kind or (obj_data and 'GreasePencil' in obj_data.bl_rna.identifier)) and update.is_updated_geometry:
            scene['sb_desk_cache_stale'] = True
            tag_redraw()
            break


def loaded(_unused):
    TEXTURES.clear(); DRAW_ERRORS.clear(); tag_redraw()


def undone(_unused):
    import bpy
    TEXTURES.clear(); DRAW_ERRORS.clear()
    for scene in bpy.data.scenes:
        if scene.get(CACHE):
            scene['sb_desk_cache_stale'] = True
    tag_redraw()


def register():
    global DRAW_HANDLE, CLASSES
    import bpy
    if CLASSES:
        return
    bpy.types.Scene.sb_show_desk_cards = bpy.props.BoolProperty(
        name='Desk', default=True, options=set(),
        description='Show the board strip in the Storyboarder Desk. Hide it to use the native Timeline',
        update=lambda _scene, _context: tag_redraw())
    bpy.types.Scene.sb_show_standard_cards = bpy.props.BoolProperty(
        name='Standard', default=False, options=set(),
        description='Show timed board thumbnails in standard Timelines for this storyboard and its linked scenes',
        update=lambda _scene, _context: tag_redraw())
    bpy.types.Scene.sb_desk_strip_mode = bpy.props.EnumProperty(
        name='Storyboard Cards', default='TIMELINE',
        items=[('TIMELINE', 'Timeline', 'Show board cards at their actual frame ranges'),
               ('CARDS', 'Cards', 'Show equal-width cards for selecting drawing boards')],
        update=lambda _scene, _context: tag_redraw())
    CLASSES = _classes()
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    for name, fn in [('depsgraph_update_post',art_changed),('load_post',loaded),
                     ('undo_post',undone),('redo_post',undone)]:
        bpy.app.handlers.persistent(fn)
        group = getattr(bpy.app.handlers,name)
        if fn not in group:
            group.append(fn)
    bpy.types.DOPESHEET_HT_header.prepend(draw_visibility)
    bpy.types.DOPESHEET_HT_header.append(draw_header)
    if not bpy.app.background:
        DRAW_HANDLE = bpy.types.SpaceDopeSheetEditor.draw_handler_add(draw, (), 'WINDOW', 'POST_PIXEL')
        config = bpy.context.window_manager.keyconfigs.addon
        if config:
            # Timeline's Dopesheet handlers consume presses before the generic
            # map. Keep ours first in that map; operator polling still limits
            # it to this Desk's filmstrip and ignores unrelated editors.
            keymap = config.keymaps.new(name='Dopesheet', space_type='DOPESHEET_EDITOR', region_type='WINDOW')
            item = keymap.keymap_items.new('storyboard.desk_click', 'LEFTMOUSE', 'PRESS', head=True)
            KEYMAPS.append((keymap, item))
            # View2D handles wheel scrolling before Dopesheet. Put paging in
            # that addon map; the same owned-strip poll prevents interception
            # in other timelines, editors, workspaces and window regions.
            wheelmap = config.keymaps.new(name='View2D', space_type='EMPTY', region_type='WINDOW')
            for key, direction in [('WHEELDOWNMOUSE',1),('WHEELUPMOUSE',-1)]:
                item = wheelmap.keymap_items.new('storyboard.desk_page', key, 'PRESS', head=True)
                item.properties.direction = direction
                KEYMAPS.append((wheelmap,item))


def unregister():
    global DRAW_HANDLE, CLASSES
    import bpy
    _timeline_snapshot.cache_clear()
    for keymap,item in KEYMAPS:
        keymap.keymap_items.remove(item)
    KEYMAPS.clear()
    if DRAW_HANDLE is not None:
        bpy.types.SpaceDopeSheetEditor.draw_handler_remove(DRAW_HANDLE, 'WINDOW')
        DRAW_HANDLE = None
    bpy.types.DOPESHEET_HT_header.remove(draw_header)
    bpy.types.DOPESHEET_HT_header.remove(draw_visibility)
    for name,fn in [('depsgraph_update_post',art_changed),('load_post',loaded),
                    ('undo_post',undone),('redo_post',undone)]:
        group = getattr(bpy.app.handlers,name)
        if fn in group:
            group.remove(fn)
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
    del bpy.types.Scene.sb_show_desk_cards
    del bpy.types.Scene.sb_show_standard_cards
    del bpy.types.Scene.sb_desk_strip_mode
    CLASSES = ()
    TEXTURES.clear(); DRAW_ERRORS.clear()
