"""cues: the sound plan lives in the scene, on the same clock as the picture.

Every visual event that deserves a sound gets a cue on its exact frame (pop when the label lands, whoosh on the
camera whip, impact on the explosion frame). finish() exports cues.json; `estudio.py sound` synthesises the
effects/beds/music with the SOUND kit (no files, no cost) and `estudio.py mix` adds any audio files (music, voice,
ElevenLabs/Epidemic Sound downloads the user provides) at their frames, ducks music under voice and normalises.
Sound names: pop tick click tock blip whoosh swish riser thud impact stamp ding success error buzz sparkle glitch
shutter count stroke paper slap tape press roller erase key typing typebar bell boot crtOn neon coin jump hurt
powerup select text. Beds: room hiss hum rain projector vinyl. Music: pad pulse chip.
"""
import json
import os
import bpy


def _store():
    sc = bpy.context.scene
    return json.loads(sc.get('estudio_cues', '[]'))


def _save(cues):
    bpy.context.scene['estudio_cues'] = json.dumps(cues)


def _add(entry, marker=None):
    cues = _store()
    cues.append(entry)
    _save(cues)
    if marker:
        f = entry.get('frame', entry.get('start_frame'))
        if f is not None:
            bpy.context.scene.timeline_markers.new(marker, frame=int(f))
    return entry


def cue(frame, sound, gain=1.0, pan=0.0, **opts):
    """A synthesized effect at `frame`. opts go to the sound (dur, f, n, rate, material, top, minor...)."""
    e = {'frame': int(frame), 'play': sound, 'gain': gain, 'pan': pan}
    e.update(opts)
    return _add(e, 'sfx:' + sound)


def bed(name, f0=None, f1=None, gain=1.0):
    """Continuous ambience under a stretch (room tone keeps silence from sounding broken)."""
    sc = bpy.context.scene
    return _add({'bed': name, 'start_frame': int(sc.frame_start if f0 is None else f0),
                 'end_frame': int(sc.frame_end + 1 if f1 is None else f1), 'gain': gain})


def music(name='pad', f0=None, f1=None, bpm=96, chords=None, gain=1.0):
    """Light synthesized music bed (pad | pulse | chip). For a real track use audio(); align its peak with
    the main visual beat (see references/07-som.md)."""
    sc = bpy.context.scene
    e = {'music': name, 'start_frame': int(sc.frame_start if f0 is None else f0),
         'end_frame': int(sc.frame_end + 1 if f1 is None else f1), 'bpm': bpm, 'gain': gain}
    if chords:
        e['chords'] = chords
    return _add(e, 'mus:' + name)


def tone(frame, **params):
    return _add({'frame': int(frame), 'tone': params})


def noise(frame, **params):
    return _add({'frame': int(frame), 'noise': params})


def audio(path, frame=None, gain_db=0.0, role='sfx', fade_in=0.0, fade_out=0.0, trim=0.0, label=None):
    """An audio FILE placed at `frame`: role = music | voice | sfx. The user supplies the files (or approves
    paid generation). Paths may be relative to the scene script."""
    sc = bpy.context.scene
    e = {'file': path, 'frame': int(sc.frame_start if frame is None else frame), 'gain_db': gain_db, 'role': role,
         'fade_in': fade_in, 'fade_out': fade_out, 'trim': trim}
    if label:
        e['label'] = label
    return _add(e, f'{role}:{label or os.path.basename(path)}')


def export(path):
    """Write cues.json (times in seconds relative to the first frame, plus frames for reference)."""
    sc = bpy.context.scene
    fps = sc.render.fps / sc.render.fps_base
    f0 = sc.frame_start
    dur = (sc.frame_end - sc.frame_start + 1) / fps
    synth, files = [], []
    for c in _store():
        c = dict(c)
        for k in ('frame', 'start_frame', 'end_frame'):
            if k in c:
                c[k] = c[k] - f0
        if 'file' in c:
            c['t'] = c['frame'] / fps
            files.append(c)
            continue
        if 'frame' in c:
            c['t'] = c.pop('frame') / fps
        if 'start_frame' in c:
            c['from'] = c.pop('start_frame') / fps
            c['to'] = c.pop('end_frame') / fps
        synth.append(c)
    data = {'duration': dur, 'fps': fps, 'cues': synth, 'files': files,
            'note': 'gerado por studio.cues; edite a cena, não este arquivo'}
    with open(path, 'w', encoding='utf-8') as fh:
        json.dump(data, fh, indent=1, ensure_ascii=False)
    return path
