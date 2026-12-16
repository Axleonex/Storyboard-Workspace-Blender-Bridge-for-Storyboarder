"""Packed reference snapshots, owned camera background and Timeline display."""
from collections import OrderedDict
from functools import lru_cache
import json
import tempfile
import uuid

import bpy
from bpy.app.handlers import persistent
from ..host.workspace import document, packed_image
from ..persistence.save import validate_art
from .timing import ranges, at_frame, fit_image

CACHE = 'sb_reference_cache'
OWNER = 'sb_reference_owner'
DRAW_HANDLE = None
TEXTURES = OrderedDict()
DRAW_ERRORS = {}


@lru_cache(maxsize=16)
def decode(payload):
    return json.loads(payload) if payload else None


def cache(scene):
    try:
        return decode(scene.get(CACHE, ''))
    except (ValueError, TypeError):
        return None


def fps(scene):
    return scene.render.fps / scene.render.fps_base


def problem(scene):
    data = cache(scene)
    if not data:
        return 'Choose a storyboard and build reference images.'
    source = scene.sb_ref_source
    if not source or source.get('sb_project') != data['project']:
        return 'Storyboard source changed or missing. Choose it and Refresh.'
    if abs(fps(scene) - data['fps']) > .00001:
        return 'Animation frame rate changed. Refresh references.'
    if any(not bpy.data.images.get(row['image']) for row in data['boards']):
        return 'Reference image missing. Refresh references.'
    return ''


def current(scene):
    if not scene.sb_ref_enabled or problem(scene):
        return None
    return at_frame(cache(scene)['boards'], scene.frame_current, scene.sb_ref_start)


def camera_slot(scene):
    camera = scene.sb_ref_camera
    if not camera or camera.type != 'CAMERA':
        return None
    data = camera.data
    if data.get(OWNER) != scene.get(OWNER):
        return None
    return next((slot for slot in data.background_images
                 if slot.image and slot.image.get(OWNER) == scene.get(OWNER)), None)


def tag_redraw():
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type in {'VIEW_3D', 'DOPESHEET_EDITOR'}:
                area.tag_redraw()


def apply(scene):
    slot = camera_slot(scene)
    if slot:
        row = current(scene) if scene.sb_ref_mode == 'CAMERA' else None
        visible = bool(row and scene.camera == scene.sb_ref_camera)
        slot.show_background_image = visible
        if visible:
            slot.image = bpy.data.images.get(row['image'])
            slot.alpha = scene.sb_ref_opacity
            slot.offset = scene.sb_ref_offset
            slot.scale = scene.sb_ref_scale
            slot.display_depth = 'BACK'


def settings_update(scene, _context):
    apply(scene)
    tag_redraw()


def detach_camera(scene):
    camera = scene.sb_ref_camera
    if camera and camera.data.get(OWNER) == scene.get(OWNER):
        data = camera.data
        for slot in list(data.background_images):
            if slot.image and slot.image.get(OWNER) == scene.get(OWNER):
                data.background_images.remove(slot)
        data.show_background_images = scene.sb_ref_original_show
        del data[OWNER]
    scene.sb_ref_camera = None


def camera_base(scene):
    camera = scene.camera
    if not camera or camera.type != 'CAMERA':
        raise ValueError('Choose an active camera in the animation scene first')
    if camera.library or len(camera.users_scene) > 1:
        raise ValueError('Use a local camera object belonging only to this animation scene')
    base = camera.data
    if base.library or base.users-int(base.use_fake_user) > 1:
        raise ValueError('Make the animation camera data single-user before attaching references')
    if base.get(OWNER) and base.get(OWNER) != scene.get(OWNER):
        raise ValueError('Disable this camera reference in its other scene first')
    return camera, base


def attach_camera(scene):
    camera, base = camera_base(scene)
    if scene.sb_ref_camera == camera and camera_slot(scene):
        return
    owner = scene.get(OWNER) or uuid.uuid4().hex
    detach_camera(scene)
    slot = base.background_images.new()
    slot.image = bpy.data.images[cache(scene)['boards'][0]['image']]
    slot.display_depth = 'BACK'; slot.frame_method = 'FIT'
    slot.show_background_image = False
    scene[OWNER] = owner
    base[OWNER] = owner
    scene.sb_ref_original_show = base.show_background_images
    base.show_background_images = True
    scene.sb_ref_camera = camera


def configure(scene):
    if scene.sb_ref_mode == 'VIEWPORT':
        if scene.sb_ref_camera:
            detach_camera(scene)
    else:
        attach_camera(scene)


def mode_update(scene, _context):
    if scene.sb_ref_enabled and not problem(scene):
        try:
            configure(scene)
        except ValueError:
            pass  # The panel explains when a usable camera is needed.
    settings_update(scene, _context)


def build(context, source, target, mode=None):
    from ..capture.render import render_boards
    if not source or not source.get('sb_document') or source == target or target.get('sb_document') or target.get('sb_preview'):
        raise ValueError('Choose a separate animation scene and a valid storyboard')
    if context.object and context.object.mode != 'OBJECT':
        raise ValueError('Exit drawing/edit mode before building references')
    mode = mode or target.sb_ref_mode
    if mode == 'CAMERA':
        camera_base(target)
    validate_art(source)
    project = document(source)
    if not project.boards:
        raise ValueError('Create a board before building references')
    owner = target.get(OWNER) or uuid.uuid4().hex
    rows = []
    window = context.window
    previous_scene = window.scene if window else None
    previous_frame = source.frame_current
    try:
        if window:
            window.scene = source
        with tempfile.TemporaryDirectory(prefix='storyboard-reference-') as folder:
            rendered = render_boards(context, source, project, folder, width=640)
            for board, (_, start, end) in zip(project.boards, ranges(project, fps(target))):
                image = packed_image(rendered[board.id])
                image.name = 'Reference ' + board.name
                image[OWNER] = owner
                rows.append({'id': board.id, 'name': board.name, 'start': start,
                             'end': end, 'image': image.name})
    finally:
        source.frame_set(previous_frame)
        if window:
            window.scene = previous_scene
    payload = json.dumps({'schema': 2, 'project': project.id, 'revision': project.revision,
                          'fps': fps(target), 'aspect': project.aspect, 'boards': rows})
    previous_payload = target.get(CACHE)
    previous_source = target.sb_ref_source
    previous_owner = target.get(OWNER)
    previous_mode = target.sb_ref_mode
    target[OWNER] = owner
    target[CACHE] = payload
    target.sb_ref_source = source
    try:
        target.sb_ref_mode = mode
        configure(target)
    except Exception:
        if previous_payload is None:
            del target[CACHE]
        else:
            target[CACHE] = previous_payload
        target.sb_ref_source = previous_source
        if previous_owner is None:
            del target[OWNER]
        else:
            target[OWNER] = previous_owner
        target.sb_ref_mode = previous_mode
        raise
    target.sb_ref_enabled = True
    DRAW_ERRORS.pop(target.name, None)
    apply(target); tag_redraw()
    return rows


@persistent
def frame_changed(scene, *_args):
    try:
        apply(scene)
        if scene.sb_ref_enabled:
            tag_redraw()
    except (ReferenceError, RuntimeError, KeyError):
        pass  # A file load/undo may invalidate a pointer; never interrupt native animation.


@persistent
def loaded(_unused):
    TEXTURES.clear(); DRAW_ERRORS.clear(); decode.cache_clear()
    from . import viewport
    viewport.ERRORS.clear()
    for scene in bpy.data.scenes:
        data = cache(scene)
        if data and data.get('schema') == 1 and not problem(scene):
            try:
                project = document(scene.sb_ref_source)
                marks = ranges(project, data['fps'])
                if [entry[0] for entry in marks] == [row['id'] for row in data['boards']]:
                    rows = [dict(row, start=start, end=end)
                            for row, (_, start, end) in zip(data['boards'], marks)]
                    scene[CACHE] = json.dumps(dict(data, schema=2, boards=rows))
            except (ReferenceError, ValueError):
                pass
        apply(scene)
    tag_redraw()


def texture(image):
    import gpu
    key = (image.as_pointer(), image.name)
    result = TEXTURES.get(key)
    if result is None:
        result = gpu.texture.from_image(image)
        TEXTURES[key] = result
        if len(TEXTURES) > 64:
            TEXTURES.popitem(last=False)
    else:
        TEXTURES.move_to_end(key)
    return result


def timeline_draw():
    context = bpy.context
    scene = context.scene
    space = context.space_data
    if not space or space.type != 'DOPESHEET_EDITOR' or space.mode != 'TIMELINE':
        return
    if not scene.sb_ref_enabled or not scene.sb_ref_thumbnails or problem(scene):
        return
    import gpu
    import blf
    from gpu_extras.batch import batch_for_shader
    region = context.region
    if region.height < 35:
        return
    previous_blend = gpu.state.blend_get()
    try:
        data = cache(scene)
        theme = context.preferences.themes[0].dopesheet_editor
        ink = (*theme.space.text, 1)
        ground = (*theme.space.back, .95)
        common = getattr(context.preferences.themes[0], 'common', None)
        anim = common.anim if common else theme
        accent = (*anim.keyframe_selected[:3], 1)
        playhead = anim.playhead if common else theme.frame_current
        flat = gpu.shader.from_builtin('UNIFORM_COLOR')
        image_shader = gpu.shader.from_builtin('IMAGE')
        def rect(x,y,w,h,color):
            # BLF can change blend state between board labels and the next image.
            gpu.state.blend_set('ALPHA')
            flat.bind(); flat.uniform_float('color',color)
            batch_for_shader(flat,'TRI_FAN',{'pos':[(x,y),(x+w,y),(x+w,y+h),(x,y+h)]}).draw(flat)
        gpu.state.blend_set('ALPHA')
        height = min(72, region.height-8)
        y = region.height-height
        rect(0,y,region.width,height,ground)
        count = 0
        for index,row in enumerate(data['boards']):
            if row['end'] <= row['start']:
                continue
            start = row['start'] + scene.sb_ref_start-1
            end = row['end'] + scene.sb_ref_start-1
            left = region.view2d.view_to_region(start,0,clip=False)[0]
            right = region.view2d.view_to_region(end,0,clip=False)[0]
            if right <= 0 or left >= region.width:
                continue
            x = max(0,left); width = min(region.width,right)-x
            if width < 3:
                continue
            active = start <= scene.frame_current < end
            rect(x,y, max(1,width-1),height,(*accent[:3], .25 if active else .07))
            image = bpy.data.images.get(row['image'])
            if image and width > 8:
                ix,iy,iw,ih = fit_image(x+2,y+16,max(1,width-4),height-19,data['aspect'])
                image_shader.bind(); image_shader.uniform_sampler('image',texture(image))
                batch_for_shader(image_shader,'TRI_FAN',{
                    'pos':[(ix,iy),(ix+iw,iy),(ix+iw,iy+ih),(ix,iy+ih)],
                    'texCoord':[(0,0),(1,0),(1,1),(0,1)]}).draw(image_shader)
            if width >= 22:
                label = f'{index+1}. {row["name"]}  {start}-{end-1}'
                blf.size(0,10); blf.color(0,*ink)
                while label and blf.dimensions(0,label)[0] > width-6:
                    label = label[:-1]
                blf.position(0,x+3,y+3,0); blf.draw(0,label)
            count += 1
            if count >= 200:
                break
        current_x = region.view2d.view_to_region(scene.frame_current,0,clip=False)[0]
        if 0 <= current_x < region.width:
            rect(current_x-1,y,2,height,(*playhead[:3],1))
        DRAW_ERRORS.pop(scene.name, None)
    except Exception as exc:
        DRAW_ERRORS[scene.name] = str(exc)
    finally:
        gpu.state.blend_set(previous_blend)


HANDLERS = [('frame_change_post',frame_changed),('load_post',loaded),
            ('undo_post',loaded),('redo_post',loaded)]


def restore_after_register():
    loaded(None)
    return None


def register():
    global DRAW_HANDLE
    for name, fn in HANDLERS:
        group = getattr(bpy.app.handlers,name)
        if fn not in group:
            group.append(fn)
    if not bpy.app.background and DRAW_HANDLE is None:
        DRAW_HANDLE = bpy.types.SpaceDopeSheetEditor.draw_handler_add(timeline_draw,(), 'WINDOW','POST_PIXEL')
    # addon_utils.enable runs register() under RestrictBlend on both hosts.
    # Scene restoration belongs to the first unrestricted event-loop turn.
    if hasattr(bpy.data, 'scenes'):
        loaded(None)
    elif not bpy.app.timers.is_registered(restore_after_register):
        bpy.app.timers.register(restore_after_register, first_interval=0)


def unregister():
    global DRAW_HANDLE
    if bpy.app.timers.is_registered(restore_after_register):
        bpy.app.timers.unregister(restore_after_register)
    for name,fn in HANDLERS:
        group = getattr(bpy.app.handlers,name)
        if fn in group:
            group.remove(fn)
    if DRAW_HANDLE is not None:
        bpy.types.SpaceDopeSheetEditor.draw_handler_remove(DRAW_HANDLE,'WINDOW')
        DRAW_HANDLE = None
    for scene in bpy.data.scenes:
        slot = camera_slot(scene)
        if slot:
            slot.show_background_image = False
    TEXTURES.clear(); DRAW_ERRORS.clear(); decode.cache_clear()
    tag_redraw()
