#!/usr/bin/env node
// render_sound.mjs - synthesize a sound track (effects, ambience beds, light music) from a cue sheet with the SOUND kit
// (assets/threejs/lib/sound.js), in headless Chrome's OfflineAudioContext. No audio files, no internet, no cost.
// Works for ANY engine: Blender renders export their cue sheet from timeline markers (scripts/estudio.py sound).
//
//   node render_sound.mjs cues.json --out sfx.wav
//   node render_sound.mjs score.mjs --duration 12 --out sfx.wav       (score.mjs: export default (k, D) => { ... })
//   node render_sound.mjs --list                                      (names of every sound, bed and music)
//
// cues.json:
// { "duration": 12.0, "fps": 30,
//   "cues": [
//     { "bed": "room", "from": 0, "to": 12, "gain": 0.8 },
//     { "music": "pad", "from": 0, "to": 12, "bpm": 92, "gain": 0.9, "chords": [["C4","E4","G4","B4"], ["A3","C4","E4","G4"]] },
//     { "frame": 45, "play": "whoosh", "dur": 0.5, "pan": -0.3 },        // frame -> seconds with "fps"
//     { "t": 2.0, "play": "pop", "gain": 0.8, "f": 700 },
//     { "t": 3.1, "play": "impact" },
//     { "t": 4.0, "tone": { "f": "C5", "type": "triangle", "dur": 0.6, "gain": 0.2, "verb": 0.3 } },
//     { "t": 4.5, "noise": { "dur": 0.4, "color": "pink", "filter": "bandpass", "f": [[0, 400], [0.4, 3000]] } }
//   ] }
// Any extra keys of a "play" cue (dur, f, pan, gain, n, rate, material, top, minor) go to the sound as options.
// Options: --voiceover (beds/music off, minor sounds at 60 %: leaves room for narration)  --sr 48000  --chrome PATH
import { existsSync, readFileSync } from 'node:fs';
import { dirname, resolve, basename } from 'node:path';
import { fileURLToPath } from 'node:url';
import { serve, launch, args, INPAGE } from './cdp.mjs';

const A = args();
const here = dirname(fileURLToPath(import.meta.url));
const kit = resolve(here, '../../assets/threejs');

const srv = await serve({ '/kit/': kit, '/work/': A._[0] ? dirname(resolve(A._[0])) : process.cwd() });
const ch = await launch({ width: 320, height: 240, chrome: A.chrome, gpu: 'swiftshader' });
let code = 0;
try {
  const page = await ch.page();
  await page.goto(`${srv.url}/kit/sound.html`);
  if (!(await page.eval('window.__ready === true', 10000))) throw new Error('o kit de som não carregou');
  await page.eval(INPAGE, 10000);
  if (A.list || !A._[0]) {
    const l = await page.eval(`(() => { const k = SOUND.kit(new OfflineAudioContext(2, 48000, 48000)); return k.sounds; })()`, 10000);
    console.log('sons (play):  ' + l.join(', '));
    console.log('ambiências (bed):  room, hiss, hum, rain, projector, vinyl');
    console.log('música (music):  pad, pulse, chip   (opções: bpm, chords [[notas por compasso]], gain)');
    console.log('primitivas:  tone { f, type, dur, gain, a, hold, pan, verb, filter, f2, q }  ·  noise { dur, color white|pink|brown, filter, f, q, gain, rate }');
    if (!A._[0]) console.log('\nuso: node render_sound.mjs cues.json --out som.wav   (veja o cabeçalho deste arquivo)');
  } else {
    const src = resolve(A._[0]);
    if (!existsSync(src)) throw new Error('não encontrei ' + src);
    const out = resolve(A.out || src.replace(/\.[^.]+$/, '') + '.wav');
    srv.setUploadDir(dirname(out));
    const opts = JSON.stringify({ voiceover: !!A.voiceover });
    let res;
    if (/\.json$/i.test(src)) {
      const sheet = JSON.parse(readFileSync(src, 'utf8'));
      const D = +A.duration || +sheet.duration;
      if (!D) throw new Error('falta "duration" no cue sheet (segundos)');
      res = await page.eval(`(async () => {
        const sheet = ${JSON.stringify(sheet)}, fps = sheet.fps || 30, D = ${D};
        const when = (c) => c.t != null ? +c.t : c.frame != null ? c.frame / fps : c.from != null ? +c.from : c.start_frame != null ? c.start_frame / fps : 0;
        const score = (k) => {
          for (const c of sheet.cues || []) {
            const t = when(c), to = c.to != null ? +c.to : c.end_frame != null ? c.end_frame / fps : D;
            if (c.play) { const o = Object.assign({}, c); for (const x of ['t', 'frame', 'play', 'from', 'to', 'label']) delete o[x]; k.play(c.play, t, o); }
            else if (c.bed) k.bed(c.bed, t, to, { gain: c.gain });
            else if (c.music) k.music(c.music, t, to, { bpm: c.bpm, chords: c.chords, gain: c.gain });
            else if (c.tone) k.tone(t, c.tone);
            else if (c.noise) k.noise(t, c.noise);
          }
        };
        const kitOpts = ${opts};
        const r = await SOUND.renderOffline(score, D, ${+A.sr || 48000}, kitOpts);
        window.__audioBuffer = async () => r;
        return window.__estudio.audio(${JSON.stringify(basename(out))});
      })()`, 600000);
    } else {
      const D = +A.duration;
      if (!D) throw new Error('com um score .mjs informe --duration (segundos)');
      res = await page.eval(`(async () => {
        const m = await import('/work/' + ${JSON.stringify(encodeURIComponent(basename(src)))});
        const fn = m.default || m.score;
        const r = await SOUND.renderOffline((k) => fn(k, ${D}), ${D}, ${+A.sr || 48000}, ${opts});
        window.__audioBuffer = async () => r;
        return window.__estudio.audio(${JSON.stringify(basename(out))});
      })()`, 600000);
    }
    console.log(`som: ${out}  (${res.seconds.toFixed(2)} s, pico ${res.peak.toFixed(2)}${res.peak > 1 ? ' — acima de 1, normalize no mix' : ''})`);
  }
} catch (e) {
  console.error('ERRO: ' + (e.stack || e.message || e)); code = 1;
} finally {
  await ch.close(); srv.close();
}
process.exit(code);
