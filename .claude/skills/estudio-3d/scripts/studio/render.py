"""render: engine settings. Cycles for the final (path tracing, real light), EEVEE for fast previews,
Workbench for timing playblasts.

Quality knobs, in order of impact: samples + adaptive noise threshold, denoiser, light bounces, clamping,
motion blur. The brief's recipe: preview first, then 128-256 samples + denoise; 30 fps; shutter 0.55.
"""
import bpy

PREFERRED = ('OPTIX', 'CUDA', 'HIP', 'METAL', 'ONEAPI')


def gpu(prefer=PREFERRED, verbose=False):
    """Enable the best GPU backend for Cycles. Returns the backend name or None (CPU)."""
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
    except KeyError:
        return None
    for kind in prefer:
        try:
            prefs.compute_device_type = kind
        except TypeError:
            continue
        try:
            prefs.get_devices()
        except Exception:
            pass
        devs = [d for d in prefs.devices if d.type == kind]
        if devs:
            for d in prefs.devices:
                d.use = d.type == kind
            bpy.context.scene.cycles.device = 'GPU'
            if verbose:
                print('GPU:', kind, [d.name for d in devs])
            return kind
    bpy.context.scene.cycles.device = 'CPU'
    return None


BOUNCES = {
    'rapido': dict(max_bounces=6, diffuse_bounces=2, glossy_bounces=3, transmission_bounces=6, volume_bounces=0, transparent_max_bounces=8),
    'padrao': dict(max_bounces=12, diffuse_bounces=4, glossy_bounces=4, transmission_bounces=12, volume_bounces=1, transparent_max_bounces=16),
    'vidro': dict(max_bounces=24, diffuse_bounces=4, glossy_bounces=8, transmission_bounces=24, volume_bounces=2, transparent_max_bounces=32),
    'pelo': dict(max_bounces=12, diffuse_bounces=4, glossy_bounces=4, transmission_bounces=8, volume_bounces=0, transparent_max_bounces=64),
}


def cycles(samples=128, noise=0.01, min_samples=0, denoise=True, denoiser='OPENIMAGEDENOISE', use_gpu=True,
           bounces='padrao', motion_blur=True, shutter=0.55, transparent=False, clamp_indirect=10.0, clamp_direct=0.0,
           caustics=False, blur_glossy=1.0, light_tree=True, persistent=True, time_limit=0, seed=0):
    """Final-quality Cycles. samples 64 (simple) .. 128-256 (fur, glass, DOF, motion blur) .. 512 (caustics).
    noise = adaptive threshold (0.01 good, 0.005 cleaner). denoiser 'OPENIMAGEDENOISE' (any GPU/CPU, best detail
    with albedo+normal) or 'OPTIX' (NVIDIA, faster). transparent=True renders an alpha background (PNG RGBA) to
    composite on video/graphics. persistent keeps the BVH between frames (faster animation renders)."""
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    cy = sc.cycles
    if use_gpu:
        gpu()
    cy.samples = samples
    cy.use_adaptive_sampling = noise > 0
    if noise > 0:
        cy.adaptive_threshold = noise
        cy.adaptive_min_samples = min_samples
    cy.use_denoising = denoise
    if denoise:
        try:
            cy.denoiser = denoiser
        except TypeError:
            cy.denoiser = 'OPENIMAGEDENOISE'
        for prop, val in (('denoising_input_passes', 'RGB_ALBEDO_NORMAL'), ('denoising_prefilter', 'ACCURATE'),
                          ('denoising_quality', 'HIGH'), ('denoising_use_gpu', True)):
            if hasattr(cy, prop):
                try:
                    setattr(cy, prop, val)
                except Exception:
                    pass
    for k, v in BOUNCES[bounces].items():
        setattr(cy, k, v)
    cy.sample_clamp_indirect = clamp_indirect
    cy.sample_clamp_direct = clamp_direct
    cy.caustics_reflective = cy.caustics_refractive = caustics
    cy.blur_glossy = blur_glossy
    if hasattr(cy, 'use_light_tree'):
        cy.use_light_tree = light_tree
    cy.seed = seed
    cy.use_animated_seed = True   # noise pattern changes per frame: reads as film grain, not a dirty lens
    if hasattr(cy, 'time_limit'):
        cy.time_limit = time_limit
    sc.render.use_persistent_data = persistent
    sc.render.film_transparent = transparent
    sc.render.use_motion_blur = bool(motion_blur)
    sc.render.motion_blur_shutter = shutter
    if hasattr(sc, 'cycles_curves'):
        sc.cycles_curves.shape = 'THICK'
    output()
    return sc


def eevee(samples=32, raytracing=True, motion_blur=True, shutter=0.55, transparent=False):
    """Fast realtime-quality previews (seconds per frame). Good for timing, layout and lighting direction; final
    colour/softness differs from Cycles."""
    sc = bpy.context.scene
    sc.render.engine = 'BLENDER_EEVEE' if 'BLENDER_EEVEE' in {e.identifier for e in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items} else 'BLENDER_EEVEE_NEXT'
    ee = sc.eevee
    ee.taa_render_samples = samples
    if hasattr(ee, 'use_raytracing'):
        ee.use_raytracing = raytracing
    if hasattr(ee, 'use_shadows'):
        ee.use_shadows = True
    sc.render.use_motion_blur = bool(motion_blur)
    sc.render.motion_blur_shutter = shutter
    sc.render.film_transparent = transparent
    output()
    return sc


def workbench(color='MATERIAL', lighting='STUDIO', cavity=True):
    """Playblast: solid shading, instant. For checking timing/animation before any lighting."""
    sc = bpy.context.scene
    sc.render.engine = 'BLENDER_WORKBENCH'
    sh = sc.display.shading
    sh.light = lighting
    sh.color_type = color
    sh.show_cavity = cavity
    sh.show_shadows = True
    sc.render.use_motion_blur = False
    output(depth='8', color='RGB')
    return sc


def output(path=None, fmt='PNG', depth='16', color=None, compression=15):
    """Frame output. PNG 16-bit (default, safe to grade) / 'JPEG' for previews / 'OPEN_EXR' for compositing."""
    sc = bpy.context.scene
    ims = sc.render.image_settings
    if hasattr(ims, 'media_type'):
        try:
            ims.media_type = 'IMAGE'
        except Exception:
            pass
    ims.file_format = fmt
    if fmt == 'PNG':
        ims.color_depth = depth
        ims.compression = compression
    elif fmt == 'OPEN_EXR':
        ims.color_depth = '16'
        ims.exr_codec = 'DWAA'
    elif fmt == 'JPEG':
        ims.quality = 92
    ims.color_mode = color or ('RGBA' if sc.render.film_transparent and fmt != 'JPEG' else 'RGB')
    if path:
        sc.render.filepath = path
    sc.render.use_file_extension = True
    sc.render.use_compositing = False      # finishing happens in ffmpeg (assemble --grade); keeps renders raw
    sc.render.use_sequencer = False
    return sc


def simplify(on=True, subdivision=1, child_particles=0.1, texture_limit='1024'):
    """Speed knobs for previews: fewer subdivisions, ~10% of hair children, smaller textures."""
    sc = bpy.context.scene
    r = sc.render
    r.use_simplify = on
    r.simplify_subdivision_render = subdivision
    r.simplify_child_particles_render = child_particles
    if hasattr(sc.cycles, 'texture_limit_render'):
        sc.cycles.texture_limit_render = texture_limit if on else 'OFF'
    return sc
