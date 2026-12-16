"""Draw the active board as a screen-space reference in animation viewports."""
import bpy
import gpu
from gpu_extras.batch import batch_for_shader

from . import display
from .timing import fit_image

HANDLE = None
SHADER = None
ERRORS = {}


def shader():
    global SHADER
    if SHADER is None:
        varyings = gpu.types.GPUStageInterfaceInfo('storyboard_overlay_varyings')
        varyings.smooth('VEC2', 'uv')
        info = gpu.types.GPUShaderCreateInfo()
        info.push_constant('MAT4', 'viewProjection')
        info.push_constant('FLOAT', 'opacity')
        info.sampler(0, 'FLOAT_2D', 'boardImage')
        info.vertex_in(0, 'VEC2', 'pos')
        info.vertex_in(1, 'VEC2', 'texCoord')
        info.vertex_out(varyings)
        info.fragment_out(0, 'VEC4', 'fragColor')
        info.vertex_source("""
            void main() {
                uv = texCoord;
                gl_Position = viewProjection * vec4(pos, 0.0, 1.0);
            }
        """)
        info.fragment_source("""
            void main() {
                vec4 color = texture(boardImage, uv);
                vec3 srgb = mix(12.92 * color.rgb,
                    1.055 * pow(max(color.rgb, vec3(0.0)), vec3(1.0 / 2.4)) - 0.055,
                    step(vec3(0.0031308), color.rgb));
                fragColor = vec4(srgb, color.a * opacity);
            }
        """)
        SHADER = gpu.shader.create_from_info(info)
    return SHADER


def draw():
    context = bpy.context
    scene = context.scene
    region = context.region
    if not scene or not region or region.width < 2 or region.height < 2:
        return
    if scene.sb_ref_mode != 'VIEWPORT' or scene.sb_ref_opacity <= 0:
        return
    row = display.current(scene)
    if row is None:
        return
    blend = gpu.state.blend_get()
    try:
        width, height = region.width, region.height
        x, y, w, h = fit_image(0, 0, width, height, display.cache(scene)['aspect'])
        scale = scene.sb_ref_scale
        ox, oy = scene.sb_ref_offset
        x += (1-scale)*w/2 + ox*width/2
        y += (1-scale)*h/2 + oy*height/2
        w *= scale
        h *= scale
        program = shader()
        image = bpy.data.images[row['image']]
        projection = gpu.matrix.get_projection_matrix() @ gpu.matrix.get_model_view_matrix()
        gpu.state.blend_set('ALPHA')
        program.bind()
        program.uniform_float('viewProjection', projection)
        program.uniform_float('opacity', scene.sb_ref_opacity)
        program.uniform_sampler('boardImage', display.texture(image))
        batch_for_shader(program, 'TRI_FAN', {
            'pos': [(x,y), (x+w,y), (x+w,y+h), (x,y+h)],
            'texCoord': [(0,0), (1,0), (1,1), (0,1)],
        }).draw(program)
        ERRORS.pop(scene.name, None)
    except (ValueError, TypeError, RuntimeError, KeyError) as exc:
        ERRORS[scene.name] = str(exc)
    finally:
        gpu.state.blend_set(blend)


def register():
    global HANDLE
    if HANDLE is None and not bpy.app.background:
        HANDLE = bpy.types.SpaceView3D.draw_handler_add(draw, (), 'WINDOW', 'POST_PIXEL')


def unregister():
    global HANDLE, SHADER
    if HANDLE is not None:
        bpy.types.SpaceView3D.draw_handler_remove(HANDLE, 'WINDOW')
        HANDLE = None
    SHADER = None
    ERRORS.clear()
