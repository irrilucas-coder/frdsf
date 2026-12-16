#!/usr/bin/env node
// render_threejs.mjs - render a three.js style (or any page that exposes window.seek / window.DURATION) to frames,
// stills, a WAV and a finished MP4, in headless Chrome with the GPU. No npm packages: Node 22+, Chrome/Edge, ffmpeg.
//
// Video:      node render_threejs.mjs --style meu-estilo.js --out video.mp4 [--samples 64] [--fps 30]
// Stills:     node render_threejs.mjs --style meu-estilo.js --stills 0.5,2.2,4.8,7.5 --samples 16 --outdir storyboard/
// Storyboard: node render_threejs.mjs --style meu-estilo.js --storyboard 8 --outdir storyboard/   (8 stills spread over the film)
// Re-render:  node render_threejs.mjs --style meu-estilo.js --out video.mp4 --frames 120-180   (only those frames, then re-encode)
// Page:       node render_threejs.mjs --page minha_pagina.html --out video.mp4
//             the page sets window.DURATION and window.seek(t) (may be async); for sound either window.__audioBuffer()
//             returning { inter: Float32Array stereo interleaved, sr, peak } or window.__style/window.style with sound(k) + SOUND kit.
//
// Options: --frames-dir DIR (default <out>_frames) --keep-frames --no-audio --lufs -14 --crf 16 --width 1920 --height 1080
//          --jpeg (faster intermediate frames) --gpu swiftshader (no GPU) --chrome PATH --verbose --fonts off
//          --grade "eq=saturation=1.05" (extra ffmpeg video filters) --preview (samples 4, every 2nd frame)
//          --timeout 300 (seconds allowed per frame before giving up)
//
// Frames and audio travel from the page to disk as binary PUTs to the local server (see cdp.mjs serve uploadDir):
// returning multi-megabyte base64 strings through DevTools stalls Chrome after a few frames.
import { mkdirSync, writeFileSync, readFileSync, existsSync, readdirSync, rmSync, statSync } from 'node:fs';
import { dirname, resolve, basename, join, relative } from 'node:path';
import { fileURLToPath } from 'node:url';
import { serve, launch, args, run, INPAGE } from './cdp.mjs';

const A = args();
const here = dirname(fileURLToPath(import.meta.url));
const kit = resolve(here, '../../assets/threejs');
const fmt = (s) => (s < 60 ? s.toFixed(1) + ' s' : Math.floor(s / 60) + ' min ' + Math.round(s % 60) + ' s');

// True peak (dBTP) the audio will have once encoded to AAC, as delivered in the MP4.
async function truePeakAfterAac(wavPath) {
  const tmp = wavPath.replace(/\.wav$/i, '') + '_tp.m4a';
  try {
    await run('ffmpeg', ['-nostdin', '-y', '-hide_banner', '-loglevel', 'error', '-i', wavPath, '-c:a', 'aac', '-b:a', '192k', tmp], { quiet: true });
    const err = await run('ffmpeg', ['-nostdin', '-hide_banner', '-nostats', '-i', tmp, '-af', 'ebur128=peak=true:framelog=quiet', '-f', 'null', '-'], { quiet: true });
    const m = [...err.matchAll(/Peak:\s+(-?[\d.]+|-inf) dBFS/g)].pop();
    return m && m[1] !== '-inf' ? parseFloat(m[1]) : -99;
  } finally { rmSync(tmp, { force: true }); }
}

// Two-pass loudness to `lufs` + limiter whose ceiling drops until the AAC file stays <= -1 dBTP
// (sharp transients like clicks and paper overshoot ~2-3 dB in AAC). Returns the mastered WAV path.
async function loudnessMaster(wav, lufs) {
  let ln = `loudnorm=I=${lufs}:TP=-2:LRA=11`;
  try {
    const err = await run('ffmpeg', ['-nostdin', '-hide_banner', '-i', wav, '-af', `${ln}:print_format=json`, '-f', 'null', '-'], { quiet: true });
    const m = err.match(/\{[^{}]*"input_i"[^{}]*\}/s);
    if (m) {
      const j = JSON.parse(m[0]);
      if (+j.input_i > -60) ln += `:measured_I=${j.input_i}:measured_TP=${j.input_tp}:measured_LRA=${j.input_lra}:measured_thresh=${j.input_thresh}:offset=${j.target_offset}:linear=true`;
    }
  } catch { /* one-pass */ }
  const outWav = wav.replace(/\.wav$/i, '') + '_master.wav';
  let lim = 0.75, tp = 0;
  for (let i = 0; i < 4; i++) {
    await run('ffmpeg', ['-nostdin', '-y', '-hide_banner', '-loglevel', 'error', '-i', wav, '-af', `${ln},alimiter=limit=${lim.toFixed(4)}:level=false`, '-ar', '48000', '-ac', '2', '-c:a', 'pcm_s24le', outWav], { quiet: true });
    tp = await truePeakAfterAac(outWav);
    if (tp <= -1.0 || lim <= 0.2) break;
    lim = Math.max(0.2, lim * Math.pow(10, -(tp + 1.2) / 20));
  }
  console.log(`som masterizado: ${lufs} LUFS, pico ${tp.toFixed(1)} dBTP depois do AAC`);
  return outWav;
}

if (!A.style && !A.page) {
  console.log('uso: node render_threejs.mjs --style estilo.js --out video.mp4 | --stills 0.5,2,4 --outdir pasta | --storyboard 8 --outdir pasta');
  process.exit(2);
}
const file = resolve(A.style || A.page);
if (!existsSync(file)) { console.error('não encontrei ' + file); process.exit(1); }
const W = +A.width || 1920, H = +A.height || 1080, perFrame = (+A.timeout || 300) * 1000;


const srv = await serve({ '/kit/': kit, '/work/': dirname(file) });
const ch = await launch({ width: W, height: H, chrome: A.chrome, gpu: A.gpu || 'auto', verbose: !!A.verbose });
let exitCode = 0;
try {
  const page = await ch.page();
  const samplesQ = A.samples ? `&samples=${+A.samples}` : '';
  const url = A.page ? `${srv.url}/work/${encodeURIComponent(basename(file))}` : `${srv.url}/kit/player.html?render=1&style=${encodeURIComponent('/work/' + basename(file))}${samplesQ}${A.fonts === 'off' ? '&fonts=off' : ''}`;
  await page.goto(url);
  // Building the scene compiles every shader. On Windows/D3D11 a scene with many lights (neon-sign) blocks the page
  // for 1-2 min the first time: report progress from Node instead of looking frozen.
  const tb = Date.now(), tick = setInterval(() => console.log(`  montando a cena e compilando shaders… ${Math.round((Date.now() - tb) / 1000)} s`), 20000);
  let ready;
  // an uncaught exception before the scene is ready (bad import map, syntax error in the style) fails fast
  let watch;
  const crashed = new Promise((_, bad) => { watch = setInterval(() => { const ex = page.logs.find((l) => l.startsWith('[exception]')); if (ex) { clearInterval(watch); bad(new Error('a página falhou ao carregar: ' + ex)); } }, 500); });
  crashed.catch(() => {});
  try { ready = await Promise.race([crashed, page.eval(`new Promise((r) => { const t0 = Date.now(); const c = () => window.__ready || (window.seek && window.DURATION) ? r('ok') : window.__error ? r('ERRO: ' + window.__error) : Date.now() - t0 > 600000 ? r('ERRO: tempo esgotado esperando a cena') : setTimeout(c, 100); c(); })`, 660000)]); }
  finally { clearInterval(tick); clearInterval(watch); }
  if (ready !== 'ok') throw new Error(ready);
  await page.eval(INPAGE, 10000);
  const gl = await page.eval(`(() => { const c = document.querySelector('canvas'); const g = window.S && window.S.renderer ? window.S.renderer.getContext() : c && (c.getContext('webgl2') || c.getContext('webgl')); if (g && g.isContextLost && g.isContextLost()) return 'CONTEXTO PERDIDO'; const d = g && g.getExtension('WEBGL_debug_renderer_info'); return d ? g.getParameter(d.UNMASKED_RENDERER_WEBGL) : 'desconhecido'; })()`, 10000);
  const info = await page.eval(`window.__info ? window.__info() : { duration: window.DURATION, fps: 30, name: document.title }`, 10000);
  const fps = +A.fps || info.fps || 30, D = +info.duration;
  console.log(`cena: ${info.name || info.id} · ${D.toFixed(2)} s · ${fps} fps · ${info.width || W}x${info.height || H} · GPU: ${gl}`);
  if (/PERDIDO/.test(gl)) throw new Error('o WebGL perdeu o contexto (GPU caiu). Tente --gpu d3d11 (Windows) ou --gpu swiftshader.');
  if (/swiftshader|llvmpipe|software|basic render/i.test(gl) && A.gpu !== 'swiftshader') console.warn('AVISO: o navegador está renderizando por software (lento). Atualize o driver ou rode com --gpu swiftshader conscientemente.');
  const grab = (t, n, name, type) => page.eval(`window.__estudio.frame(${t}, ${n || 0}, ${JSON.stringify(name)}, '${type}', 0.95)`, perFrame);

  // ---------------------------------------------------------------- stills (storyboard)
  if (A.stills || A.storyboard) {
    let times;
    if (A.storyboard) { const k = Math.max(1, +A.storyboard || 8); times = Array.from({ length: k }, (_, i) => +((i + 0.5) * D / k).toFixed(2)); }
    else times = String(A.stills).split(',').map(Number).filter((x) => !isNaN(x));
    const outdir = resolve(A.outdir || 'stills'); srv.setUploadDir(outdir);
    const n = +A.samples || 16, made = [];
    for (const [i, t] of times.entries()) {
      const t1 = Date.now(), name = `still_${String(i + 1).padStart(2, '0')}_${t.toFixed(2).replace('.', 's')}.png`;
      await grab(t, n, name, 'image/png'); made.push(name);
      console.log(`still ${i + 1}/${times.length}  t=${t.toFixed(2)}  ${fmt((Date.now() - t1) / 1000)}  -> ${join(outdir, name)}`);
    }
    writeFileSync(join(outdir, 'stills.json'), JSON.stringify({ style: file, duration: D, fps, samples: n, stills: times.map((t, i) => ({ t, frame: Math.round(t * fps), file: made[i] })) }, null, 2));
  }

  // ---------------------------------------------------------------- video
  if (A.out) {
    const out = resolve(A.out), framesDir = resolve(A['frames-dir'] || out.replace(/\.[^.]+$/, '') + '_frames');
    mkdirSync(framesDir, { recursive: true }); mkdirSync(dirname(out), { recursive: true });
    const total = Math.round(D * fps), ext = A.jpeg ? 'jpg' : 'png', type = A.jpeg ? 'image/jpeg' : 'image/png';
    let [f0, f1] = [0, total - 1];
    if (A.frames) { const m = String(A.frames).split('-').map(Number); f0 = Math.max(0, m[0]); f1 = Math.min(total - 1, m.length > 1 ? m[1] : m[0]); }
    const n = A.preview ? 4 : +A.samples || 0, step = A.preview ? 2 : 1;
    if (!A.frames) for (const f of readdirSync(framesDir)) if (/^frame_\d+\.(png|jpg)$/.test(f)) rmSync(join(framesDir, f));
    srv.setUploadDir(framesDir);
    const t0 = Date.now();
    for (let i = f0; i <= f1; i += step) {
      const name = `frame_${String(i).padStart(5, '0')}.${ext}`;
      await grab(i / fps, n, name, type);
      // --preview: hold each rendered frame for 2 frames (copy on disk)
      for (let k = 1; k < step && i + k <= f1; k++) writeFileSync(join(framesDir, `frame_${String(i + k).padStart(5, '0')}.${ext}`), readFileSync(join(framesDir, name)));
      const done = i - f0 + step, el = (Date.now() - t0) / 1000;
      if (done % (step * 10) === 0 || i + step > f1) process.stdout.write(`\rquadro ${Math.min(i + step, f1 + 1)}/${f1 + 1}  ${(el / done).toFixed(2)} s/quadro  falta ~${fmt(el / done * (f1 - i))}     `);
    }
    process.stdout.write('\n');
    // every frame must exist before encoding (a partial --frames run re-uses the others)
    const missing = []; for (let i = 0; i < total; i++) if (!existsSync(join(framesDir, `frame_${String(i).padStart(5, '0')}.${ext}`))) missing.push(i);
    if (missing.length) throw new Error(`faltam ${missing.length} quadros em ${framesDir} (ex.: ${missing.slice(0, 5).join(', ')}). Rode sem --frames uma vez.`);
    let wav = null;
    if (!A['no-audio']) {
      srv.setUploadDir(dirname(out));
      const wname = basename(out).replace(/\.[^.]+$/, '') + '_audio.wav';
      const a = await page.eval(`window.__estudio.audio(${JSON.stringify(wname)})`, 600000);
      if (a) { wav = join(dirname(out), wname); console.log(`som: ${wav} (${a.seconds.toFixed(2)} s, pico ${(a.peak || 0).toFixed(2)})`); }
      else console.log('som: a página não tem trilha (window.__audioBuffer / style.sound); vídeo sai mudo');
    }
    const lufs = A.lufs != null ? +A.lufs : -14, crf = A.crf != null ? +A.crf : 16;
    const vf = (A.grade ? [String(A.grade)] : []).concat(['scale=out_color_matrix=bt709:out_range=tv', 'format=yuv420p']).join(',');
    const ff = ['-y', '-nostdin', '-hide_banner', '-loglevel', 'error', '-framerate', String(fps), '-start_number', '0', '-i', join(framesDir, `frame_%05d.${ext}`)];
    let mixWav = null;
    if (wav) mixWav = await loudnessMaster(wav, lufs);
    if (mixWav) ff.push('-i', mixWav);
    ff.push('-vf', vf, '-c:v', 'libx264', '-preset', 'slow', '-crf', String(crf), '-pix_fmt', 'yuv420p', '-r', String(fps),
      '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709');
    if (mixWav) ff.push('-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-shortest');
    else ff.push('-an');
    ff.push('-movflags', '+faststart', out);
    await run('ffmpeg', ff);
    if (mixWav) rmSync(mixWav, { force: true });
    console.log(`vídeo: ${out}  (${(statSync(out).size / 1e6).toFixed(1)} MB, ${fmt((Date.now() - t0) / 1000)} no total)`);
    if (!A['keep-frames']) console.log(`quadros em ${relative(process.cwd(), framesDir) || framesDir} (apague quando aprovar; servem para refazer só um trecho com --frames)`);
  }
} catch (e) {
  console.error('\nERRO: ' + (e.stack || e.message || e));
  exitCode = 1;
} finally {
  await ch.close(); srv.close();
}
process.exit(exitCode);
