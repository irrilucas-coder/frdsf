// cdp.mjs - tiny, dependency-free helpers to drive a headless Chrome/Edge through the DevTools Protocol.
// Node 22+ (global WebSocket and fetch). Used by render_threejs.mjs, html_to_png.mjs and render_sound.mjs.
//
//   const srv = await serve({ '/kit/': kitDir, '/work/': workDir }, { uploadDir: outDir });   // static files on 127.0.0.1
//   (with uploadDir the page can PUT binary files to /__put/<name>: frames and audio travel as bytes, not base64 over CDP,
//    which stalls Chrome's DevTools pipe after a few multi-megabyte replies)
//   const ch  = await launch({ width: 1920, height: 1080 });            // headless browser with GPU
//   const page = await ch.page();                                        // CDP session on the first tab
//   await page.goto(srv.url + '/kit/player.html?...');
//   const v = await page.eval('1 + 1');                                  // awaits promises, returns JSON values
//   await ch.close(); srv.close();
import { spawn } from 'node:child_process';
import { createServer } from 'node:http';
import { existsSync, mkdtempSync, readFileSync, writeFileSync, rmSync, statSync, createReadStream, createWriteStream, mkdirSync } from 'node:fs';
import { tmpdir, homedir } from 'node:os';
import { join, extname, resolve, normalize, sep, dirname } from 'node:path';

const TYPES = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.mjs': 'text/javascript; charset=utf-8', '.json': 'application/json', '.css': 'text/css', '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.svg': 'image/svg+xml', '.wav': 'audio/wav', '.mp3': 'audio/mpeg', '.woff2': 'font/woff2', '.woff': 'font/woff', '.ttf': 'font/ttf', '.otf': 'font/otf', '.glb': 'model/gltf-binary', '.webp': 'image/webp' };

export const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// Static server with several mounted roots. Never serves outside a root.
// opts.uploadDir: accept PUT /__put/<relative/name> and write the body there (only inside uploadDir).
// srv.setUploadDir(dir) changes it later (e.g. frames to one folder, stills to another).
export function serve(mounts, opts = {}) {
  return new Promise((ok) => {
    const roots = Object.entries(mounts).map(([prefix, dir]) => [prefix, resolve(dir)]);
    let up = opts.uploadDir ? resolve(opts.uploadDir) : null;
    const server = createServer((req, res) => {
      const path = decodeURIComponent(new URL(req.url, 'http://x').pathname);
      if (req.method === 'PUT' && path.startsWith('/__put/')) {
        const file = up && normalize(join(up, path.slice(7)));
        if (!file || !(file + sep).startsWith(up + sep)) { res.writeHead(403); res.end('upload fora da pasta'); req.resume(); return; }
        mkdirSync(dirname(file), { recursive: true });
        const w = createWriteStream(file); let n = 0;
        req.on('data', (d) => { n += d.length; });
        req.pipe(w);
        w.on('finish', () => { res.writeHead(200, { 'content-type': 'application/json' }); res.end(JSON.stringify({ ok: true, bytes: n })); });
        w.on('error', (e) => { res.writeHead(500); res.end(String(e)); });
        return;
      }
      for (const [prefix, dir] of roots) {
        if (!path.startsWith(prefix)) continue;
        const file = normalize(join(dir, path.slice(prefix.length)));
        if (!(file + sep).startsWith(dir + sep) && file !== dir) break;
        if (!existsSync(file) || !statSync(file).isFile()) break;
        res.writeHead(200, { 'content-type': TYPES[extname(file).toLowerCase()] || 'application/octet-stream', 'access-control-allow-origin': '*', 'cache-control': 'no-store' });
        createReadStream(file).pipe(res);
        return;
      }
      res.writeHead(404); res.end('not found: ' + path);
    });
    server.keepAliveTimeout = 60000;
    server.on('clientError', (e, sock) => { if (process.env.ESTUDIO_DEBUG) console.error('[serve] clientError', e.code, e.message); try { sock.destroy(); } catch {} });
    server.listen(0, '127.0.0.1', () => ok({ url: 'http://127.0.0.1:' + server.address().port, close: () => { server.closeAllConnections?.(); server.close(); }, setUploadDir: (d) => { up = resolve(d); mkdirSync(up, { recursive: true }); } }));
  });
}

// In-page helpers (eval this string once the page is ready). Defines window.__estudio = { frame, audio, put }:
//   frame(t, n, name, type, q)  seek and PUT the canvas as a binary file to /__put/<name>
//   audio(name, scoreFn?)        render the score offline (SOUND kit) and PUT a 32-bit float WAV
// Blobs from toBlob live outside the JS heap: copy them to an ArrayBuffer and force a GC every few uploads, or
// Chrome's blob store fills up after ~180 full-HD PNGs and fetch fails.
export const INPAGE = `(() => {
  const cv = () => document.querySelector('canvas');
  let sent = 0;
  const put = async (name, body, tries = 3) => {
    const data = body instanceof Blob ? await body.arrayBuffer() : body;
    for (let k = 1; ; k++) {
      try {
        const r = await fetch('/__put/' + name, { method: 'PUT', body: data });
        if (!r.ok) throw new Error('upload ' + r.status + ' ' + (await r.text()));
        const j = await r.json();
        if (++sent % 10 === 0 && window.gc) window.gc();
        return j;
      } catch (e) { if (k >= tries) throw e; if (window.gc) window.gc(); await new Promise((ok) => setTimeout(ok, 300 * k)); }
    }
  };
  const blob = (type, q) => new Promise((ok, bad) => cv().toBlob((b) => (b ? ok(b) : bad(new Error('toBlob vazio'))), type, q));
  const seek = (t, n) => (window.S && window.S.seek ? window.S.seek(t, n || undefined) : window.seek(t));
  const wav = (r) => { // 32-bit float stereo WAV (no clipping before loudness normalisation)
    const n = r.inter.length / 2, buf = new ArrayBuffer(44 + n * 8), v = new DataView(buf);
    const w = (o, s) => { for (let i = 0; i < s.length; i++) v.setUint8(o + i, s.charCodeAt(i)); };
    w(0, 'RIFF'); v.setUint32(4, 36 + n * 8, true); w(8, 'WAVE'); w(12, 'fmt '); v.setUint32(16, 16, true); v.setUint16(20, 3, true); v.setUint16(22, 2, true);
    v.setUint32(24, r.sr, true); v.setUint32(28, r.sr * 8, true); v.setUint16(32, 8, true); v.setUint16(34, 32, true); w(36, 'data'); v.setUint32(40, n * 8, true);
    new Float32Array(buf, 44).set(r.inter);
    return new Blob([buf], { type: 'audio/wav' });
  };
  window.__estudio = {
    frame: async (t, n, name, type, q) => { await seek(t, n); return put(name, await blob(type, q)); },
    put,
    audio: async (name, score, duration) => {
      let r = null;
      if (score) r = await window.SOUND.renderOffline(score, duration || window.DURATION, 48000, { voiceover: false });
      else if (window.__audioBuffer) r = await window.__audioBuffer();
      else { const st = window.__style || window.style; if (st && typeof st.sound === 'function' && window.SOUND) r = await window.SOUND.renderOffline((k) => st.sound(k), window.DURATION, 48000, { voiceover: false }); }
      if (!r) return null;
      const res = await put(name, wav(r));
      return { peak: r.peak, bytes: res.bytes, seconds: r.inter.length / 2 / r.sr };
    },
  };
  return true;
})()`;

export function findChrome(explicit) {
  const c = [explicit, process.env.CHROME_PATH, process.env.CHROME_BIN];
  if (process.platform === 'win32') {
    const pf = [process.env.PROGRAMFILES, process.env['PROGRAMFILES(X86)'], process.env.LOCALAPPDATA].filter(Boolean);
    for (const base of pf) c.push(join(base, 'Google/Chrome/Application/chrome.exe'), join(base, 'Microsoft/Edge/Application/msedge.exe'), join(base, 'Chromium/Application/chrome.exe'));
  } else if (process.platform === 'darwin') {
    c.push('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '/Applications/Chromium.app/Contents/MacOS/Chromium', '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge');
  } else {
    c.push('/usr/bin/google-chrome', '/usr/bin/google-chrome-stable', '/usr/bin/chromium', '/usr/bin/chromium-browser', '/snap/bin/chromium', '/usr/bin/microsoft-edge');
  }
  const hit = c.find((p) => p && existsSync(p));
  if (!hit) throw new Error('Chrome/Edge não encontrado. Instale o Chrome ou defina CHROME_PATH.');
  return hit;
}

// Browser profile: a persistent one (keeps the GPU shader cache between runs) in ~/.cache/estudio-3d/chrome/slotN,
// one slot per running render (lock file with the pid), or a throw-away temp profile (ESTUDIO_TEMP_PROFILE=1).
function profileDir() {
  if (!process.env.ESTUDIO_TEMP_PROFILE) {
    const root = process.env.ESTUDIO_CACHE || join(homedir(), '.cache', 'estudio-3d', 'chrome');
    for (let k = 0; k < 8; k++) {
      const dir = join(root, 'slot' + k), lock = join(dir, 'estudio.lock');
      try {
        mkdirSync(dir, { recursive: true });
        if (existsSync(lock)) {
          const pid = +readFileSync(lock, 'utf8');
          let alive = false; try { process.kill(pid, 0); alive = true; } catch {}
          if (alive && pid !== process.pid) continue;
          rmSync(lock, { force: true });
        }
        writeFileSync(lock, String(process.pid), { flag: 'wx' });
        return { dir, temp: false, release: () => { try { rmSync(lock, { force: true }); } catch {} } };
      } catch { continue; }
    }
  }
  return { dir: mkdtempSync(join(tmpdir(), 'estudio3d-chrome-')), temp: true, release: () => {} };
}

// Launch a headless browser. gpu: 'auto' (hardware ANGLE), 'swiftshader' (CPU, slow but always works), or an ANGLE backend.
export async function launch({ width = 1920, height = 1080, chrome, gpu = 'auto', verbose = false } = {}) {
  const bin = findChrome(chrome);
  const { dir: profile, release, temp } = profileDir();
  const args = [
    '--headless=new', '--remote-debugging-port=0', `--user-data-dir=${profile}`, '--no-first-run', '--no-default-browser-check',
    '--disable-background-timer-throttling', '--disable-renderer-backgrounding', '--disable-backgrounding-occluded-windows',
    '--autoplay-policy=no-user-gesture-required', '--hide-scrollbars', '--mute-audio', `--window-size=${width},${height}`,
    '--ignore-gpu-blocklist', '--enable-gpu-rasterization', '--enable-webgl', '--disable-features=Translate,MediaRouter',
    '--js-flags=--expose-gc', '--disable-gpu-watchdog', '--disable-extensions', '--disable-component-update', '--disable-sync', '--no-pings', '--disable-default-apps',
  ];
  // gpu: 'auto' | 'swiftshader' | an ANGLE backend name ('d3d11', 'vulkan', 'gl', 'metal'). On Windows 'auto' = D3D11
  // (headless ANGLE-Vulkan loses the WebGL context, ANGLE-GL fails three.js shader validation on some drivers).
  // D3D11's shader compiler is slow on scenes with many lights (neon-sign: ~90 s the first time); the persistent
  // profile below keeps Chrome's GPU program cache, so the next runs of the same scene start in seconds.
  const angle = process.env.ESTUDIO_ANGLE || (gpu !== 'auto' && gpu !== 'swiftshader' ? gpu : null);
  if (gpu === 'swiftshader') args.push('--use-angle=swiftshader', '--enable-unsafe-swiftshader');
  else if (angle) { args.push('--use-angle=' + angle); if (process.env.ESTUDIO_GPU_FLAGS) args.push(...process.env.ESTUDIO_GPU_FLAGS.split(' ')); }
  else if (process.platform === 'win32') args.push('--use-angle=d3d11');
  else if (process.platform === 'darwin') args.push('--use-angle=metal');
  else args.push('--use-angle=vulkan', '--enable-features=Vulkan');
  args.push('about:blank');
  const proc = spawn(bin, args, { stdio: ['ignore', 'ignore', verbose ? 'inherit' : 'ignore'] });
  const portFile = join(profile, 'DevToolsActivePort');
  try { rmSync(portFile, { force: true }); } catch {}
  let port = null;
  for (let i = 0; i < 300 && !port; i++) { await sleep(100); if (existsSync(portFile)) { const l = readFileSync(portFile, 'utf8').split('\n'); if (l[0]) port = +l[0]; } }
  if (!port) { proc.kill(); release(); throw new Error('o navegador não abriu a porta de depuração'); }
  const base = `http://127.0.0.1:${port}`;
  const close = async () => {
    // never wait forever on the browser: ask it to close, give it 2 s, then kill the process
    const ask = (async () => { const v = await (await fetch(base + '/json/version')).json(); const ws = await connect(v.webSocketDebuggerUrl); ws.send('Browser.close').catch(() => {}); await sleep(500); ws.close(); })().catch(() => {});
    await Promise.race([ask, sleep(2000)]);
    try { proc.kill(); } catch {}
    await sleep(200);
    if (temp) for (let i = 0; i < 10; i++) { try { rmSync(profile, { recursive: true, force: true }); break; } catch { await sleep(200); } }
    release();
  };
  const page = async () => {
    let list = [];
    for (let i = 0; i < 50 && !list.find((t) => t.type === 'page'); i++) { list = await (await fetch(base + '/json/list')).json(); if (!list.find((t) => t.type === 'page')) await sleep(100); }
    const target = list.find((t) => t.type === 'page');
    const ws = await connect(target.webSocketDebuggerUrl);
    await ws.send('Runtime.enable'); await ws.send('Page.enable');
    await ws.send('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile: false });
    const logs = [];
    ws.on('Runtime.consoleAPICalled', (p) => { const line = `[console.${p.type}] ` + p.args.map((a) => a.value ?? a.description ?? '').join(' '); logs.push(line); if (verbose || p.type === 'error' || p.type === 'warning') process.stderr.write(line + '\n'); });
    ws.on('Runtime.exceptionThrown', (p) => { const line = '[exception] ' + (p.exceptionDetails.exception?.description || p.exceptionDetails.text); logs.push(line); process.stderr.write(line + '\n'); });
    return {
      ws, logs,
      goto: async (url) => { const loaded = ws.once('Page.loadEventFired'); await ws.send('Page.navigate', { url }); await loaded; },
      eval: async (expression, timeoutMs = 0) => {
        const p = ws.send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true, userGesture: true });
        const r = timeoutMs ? await Promise.race([p, sleep(timeoutMs).then(() => { throw new Error('timeout avaliando: ' + expression.slice(0, 80)); })]) : await p;
        if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text);
        return r.result.value;
      },
      screenshot: async (opts = {}) => {
        if (opts.transparent) await ws.send('Emulation.setDefaultBackgroundColorOverride', { color: { r: 0, g: 0, b: 0, a: 0 } });
        const r = await ws.send('Page.captureScreenshot', { format: 'png', captureBeyondViewport: false, fromSurface: true });
        return Buffer.from(r.data, 'base64');
      },
    };
  };
  return { page, close, port };
}

// Minimal CDP client over the global WebSocket.
export function connect(url) {
  return new Promise((ok, bad) => {
    const sock = new WebSocket(url);
    let id = 0; const pending = new Map(), handlers = new Map();
    sock.onmessage = (ev) => {
      const m = JSON.parse(ev.data);
      if (m.id && pending.has(m.id)) { const { res, rej } = pending.get(m.id); pending.delete(m.id); m.error ? rej(new Error(m.error.message + ' ' + (m.error.data || ''))) : res(m.result); }
      else if (m.method && handlers.has(m.method)) for (const h of handlers.get(m.method)) h(m.params);
    };
    sock.onerror = (e) => bad(new Error('websocket: ' + (e.message || 'falhou')));
    sock.onopen = () => ok({
      send: (method, params = {}) => new Promise((res, rej) => { const i = ++id; pending.set(i, { res, rej }); sock.send(JSON.stringify({ id: i, method, params })); }),
      on: (ev, fn) => { if (!handlers.has(ev)) handlers.set(ev, []); handlers.get(ev).push(fn); },
      once: (ev) => new Promise((res) => { const fn = (p) => { const l = handlers.get(ev); l.splice(l.indexOf(fn), 1); res(p); }; if (!handlers.has(ev)) handlers.set(ev, []); handlers.get(ev).push(fn); }),
      close: () => sock.close(),
    });
  });
}

// "--key value" / "--flag" argument parser
export function args(argv = process.argv.slice(2)) {
  const o = { _: [] };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a.startsWith('--')) { const k = a.slice(2); const v = argv[i + 1]; if (v === undefined || v.startsWith('--')) o[k] = true; else { o[k] = v; i++; } }
    else o._.push(a);
  }
  return o;
}

export function run(cmd, argv, { quiet = false } = {}) {
  return new Promise((ok, bad) => {
    const p = spawn(cmd, argv, { stdio: ['ignore', quiet ? 'ignore' : 'inherit', 'pipe'] });
    let err = ''; p.stderr.on('data', (d) => { err += d; if (err.length > 20000) err = err.slice(-20000); });
    p.on('close', (code) => (code === 0 ? ok(err) : bad(new Error(`${cmd} saiu com código ${code}\n${err.slice(-3000)}`))));
    p.on('error', bad);
  });
}
