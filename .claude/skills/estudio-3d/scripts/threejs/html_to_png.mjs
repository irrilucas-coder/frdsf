#!/usr/bin/env node
// html_to_png.mjs - turn an HTML/CSS page into a PNG (title cards, lower thirds, captions, end cards, UI mockups to
// map onto a screen in Blender) or into a transparent PNG sequence / alpha video for overlays. Headless Chrome.
//
//   node html_to_png.mjs cartela.html --out cartela.png                      (1920x1080, opaque)
//   node html_to_png.mjs legenda.html --out legenda.png --transparent       (page background must be transparent)
//   node html_to_png.mjs tela_app.html --out tela.png --width 1170 --height 2532 --scale 1
//   node html_to_png.mjs titulo.html --seq --duration 3 --fps 30 --outdir titulo_frames --transparent
//   node html_to_png.mjs titulo.html --seq --duration 3 --out titulo.mov --transparent   (ProRes 4444 with alpha)
//
// Animation: with --seq the page is scrubbed frame by frame. If it defines window.seek(t) that is called; otherwise
// every CSS animation / Web Animation is paused and set to t (document.getAnimations()), so plain @keyframes work.
// Use --t 1.2 for a single still at a moment of the animation.
// Options: --width --height --scale (deviceScaleFactor, default 1) --wait 300 (ms after load, fonts) --chrome PATH
import { mkdirSync, writeFileSync, existsSync, readdirSync, rmSync } from 'node:fs';
import { dirname, resolve, basename, join, extname } from 'node:path';
import { serve, launch, args, run } from './cdp.mjs';

const A = args();
const src = A._[0] && resolve(A._[0]);
if (!src || !existsSync(src)) { console.log('uso: node html_to_png.mjs pagina.html --out saida.png [--transparent] [--seq --duration 3 --fps 30 --outdir pasta | --out anim.mov]'); process.exit(2); }
const W = +A.width || 1920, H = +A.height || 1080, scale = +A.scale || 1;
const srv = await serve({ '/work/': dirname(src) });
const ch = await launch({ width: W, height: H, chrome: A.chrome, gpu: A.gpu || 'auto' });
let code = 0;
try {
  const page = await ch.page();
  await page.ws.send('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: scale, mobile: false });
  if (A.transparent) await page.ws.send('Emulation.setDefaultBackgroundColorOverride', { color: { r: 0, g: 0, b: 0, a: 0 } });
  await page.goto(`${srv.url}/work/${encodeURIComponent(basename(src))}`);
  await page.eval(`document.fonts ? document.fonts.ready.then(() => true) : true`, 30000);
  await new Promise((r) => setTimeout(r, +A.wait || 300));
  const seekJs = (t) => `(async () => {
    if (typeof window.seek === 'function') { await window.seek(${t}); }
    else for (const a of document.getAnimations()) { a.pause(); a.currentTime = ${t * 1000}; }
    await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
    return true; })()`;
  const shot = async () => (await page.ws.send('Page.captureScreenshot', { format: 'png', fromSurface: true, captureBeyondViewport: false })).data;

  if (!A.seq) {
    if (A.t != null) await page.eval(seekJs(+A.t), 60000);
    const out = resolve(A.out || src.replace(/\.[^.]+$/, '') + '.png');
    mkdirSync(dirname(out), { recursive: true });
    writeFileSync(out, Buffer.from(await shot(), 'base64'));
    console.log(out);
  } else {
    const fps = +A.fps || 30, D = +A.duration || (await page.eval('window.DURATION || 0', 5000));
    if (!D) throw new Error('informe --duration (segundos) ou defina window.DURATION na página');
    const video = A.out && /\.(mov|webm|mp4)$/i.test(A.out) ? resolve(A.out) : null;
    const outdir = resolve(A.outdir || (video ? video.replace(/\.[^.]+$/, '') + '_frames' : src.replace(/\.[^.]+$/, '') + '_frames'));
    mkdirSync(outdir, { recursive: true });
    for (const f of readdirSync(outdir)) if (/^frame_\d+\.png$/.test(f)) rmSync(join(outdir, f));
    const total = Math.round(D * fps);
    for (let i = 0; i < total; i++) {
      await page.eval(seekJs(i / fps), 60000);
      writeFileSync(join(outdir, `frame_${String(i).padStart(5, '0')}.png`), Buffer.from(await shot(), 'base64'));
      if (i % 15 === 0 || i === total - 1) process.stdout.write(`\rquadro ${i + 1}/${total}   `);
    }
    process.stdout.write('\n');
    if (video) {
      const ext = extname(video).toLowerCase(), alpha = !!A.transparent;
      const enc = ext === '.mov' ? (alpha ? ['-c:v', 'prores_ks', '-profile:v', '4444', '-pix_fmt', 'yuva444p10le'] : ['-c:v', 'prores_ks', '-profile:v', '3', '-pix_fmt', 'yuv422p10le'])
        : ext === '.webm' ? ['-c:v', 'libvpx-vp9', '-pix_fmt', alpha ? 'yuva420p' : 'yuv420p', '-b:v', '0', '-crf', '20']
        : ['-c:v', 'libx264', '-crf', '16', '-pix_fmt', 'yuv420p'];
      if (alpha && ext === '.mp4') console.warn('AVISO: MP4/H.264 não guarda transparência; use .mov (ProRes 4444) ou .webm');
      await run('ffmpeg', ['-y', '-hide_banner', '-loglevel', 'error', '-framerate', String(fps), '-i', join(outdir, 'frame_%05d.png'), ...enc, video]);
      console.log(video);
    } else console.log(outdir);
  }
} catch (e) { console.error('ERRO: ' + (e.stack || e.message || e)); code = 1; }
finally { await ch.close(); srv.close(); }
process.exit(code);
