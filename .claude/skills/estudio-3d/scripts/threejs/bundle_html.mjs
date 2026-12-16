#!/usr/bin/env node
// bundle_html.mjs - pack a style into ONE self-contained, portable HTML file (the deliverable the three.js prompts ask
// for): the kits (stage, sound, text3d / strokefont when used), the style and the live player, with three.js 0.187.0
// from the jsDelivr CDN through an import map. Open it in any modern browser: play, scrub, sound on/off.
//
//   node bundle_html.mjs --style meu-estilo.js --out meu-explainer.html
//   node bundle_html.mjs --style meu-estilo.js --out meu-explainer.html --offline   (inlines three.js too: ~1.5 MB,
//                                                                                    works with no internet)
import { readFileSync, writeFileSync, existsSync } from 'node:fs';
import { dirname, resolve, basename } from 'node:path';
import { fileURLToPath } from 'node:url';
import { args } from './cdp.mjs';

const A = args();
const here = dirname(fileURLToPath(import.meta.url));
const kit = resolve(here, '../../assets/threejs');
if (!A.style) { console.log('uso: node bundle_html.mjs --style estilo.js --out explainer.html [--offline]'); process.exit(2); }
const stylePath = resolve(A.style);
if (!existsSync(stylePath)) { console.error('não encontrei ' + stylePath); process.exit(1); }
const style = readFileSync(stylePath, 'utf8');
const lib = (f) => readFileSync(resolve(kit, 'lib', f), 'utf8');
const needs = { text3d: /TEXT3D|text3d/.test(style), strokefont: /STROKEFONT|strokefont/i.test(style) };
const safe = (js) => js.replace(/<\/script/gi, '<\\/script');

let player = readFileSync(resolve(kit, 'player.html'), 'utf8');
// 1) three.js: CDN import map (default) or inlined modules as blob URLs (offline)
let importMap = '<script type="importmap">{ "imports": { "three": "https://cdn.jsdelivr.net/npm/three@0.187.0/build/three.module.js" } }</script>';
let offlinePrelude = '';
if (A.offline) {
  // three.module.js imports './three.core.js': serve both from blob URLs created before the module graph loads.
  const core = readFileSync(resolve(kit, 'vendor/three.core.js'), 'utf8');
  const mod = readFileSync(resolve(kit, 'vendor/three.module.js'), 'utf8');
  const lit = (js) => JSON.stringify(js).replace(/</g, '\\u003c').replace(/\u2028/g, '\\u2028').replace(/\u2029/g, '\\u2029'); // safe inside <script>
  offlinePrelude = `<script>
(() => {
  const core = ${lit(core)};
  const coreUrl = URL.createObjectURL(new Blob([core], { type: 'text/javascript' }));
  const mod = ${lit(mod)}.replace(/(['"])\\.\\/three\\.core\\.js\\1/g, JSON.stringify(coreUrl));
  const modUrl = URL.createObjectURL(new Blob([mod], { type: 'text/javascript' }));
  const im = document.createElement('script'); im.type = 'importmap';
  im.textContent = JSON.stringify({ imports: { three: modUrl } });
  document.currentScript.after(im);
})();
</script>`;
  importMap = '';
}
// NOTE: always replace with a function: code contains `$'`, `$&`… which String.replace treats as patterns.
const swap = (from, to) => {
  const hit = typeof from === 'string' ? player.includes(from) : from.test(player);
  if (!hit) throw new Error('player.html mudou e bundle_html.mjs não achou: ' + String(from).slice(0, 80));
  player = player.replace(from, () => to);
};
swap(/<script type="importmap">[\s\S]*?<\/script>/, offlinePrelude + importMap);
// 2) kits and style inline as inert text, executed from the module AFTER window.THREE exists (the kits read THREE
//    when they load, so plain <script> tags before the module would run too early)
const block = (name, js) => `<script type="text/x-estudio" data-name="${name}">${safe(js)}</script>`;
const inline = [block('stage.js', lib('stage.js')), block('sound.js', lib('sound.js'))];
if (needs.text3d) inline.push(block('text3d.js', lib('text3d.js')));
if (needs.strokefont) inline.push(block('strokefont.js', lib('strokefont.js')));
inline.push(block(basename(stylePath), style));
swap('<script type="module">', inline.join('\n') + '\n<script type="module">');
swap("for (const lib of ['lib/stage.js', 'lib/sound.js', 'lib/text3d.js', 'lib/strokefont.js']) await loadScript(lib);\n  const before = window.STYLES.length;\n  await loadScript(styleUrl);\n  if (window.STYLES.length === before) throw new Error('o arquivo de estilo não chamou registerStyle()');",
  "for (const s of document.querySelectorAll('script[type=\"text/x-estudio\"]')) { const e = document.createElement('script'); e.textContent = s.textContent + '\\n//# sourceURL=' + s.dataset.name; document.head.appendChild(e); }\n" +
  "  if (!window.STYLES || !window.STYLES.length) throw new Error('o estilo não chamou registerStyle()');");
swap("if (!styleUrl) throw new Error('falta ?style=caminho/do/estilo.js');", '');
const name = (/name:\s*['"]([^'"]+)['"]/.exec(style) || [])[1] || basename(stylePath, '.js');
swap(/<title>[^<]*<\/title>/, `<title>${name}</title>`);
const out = resolve(A.out || stylePath.replace(/\.js$/, '') + '.html');
writeFileSync(out, player);
console.log(`${out}  (${(Buffer.byteLength(player) / 1024).toFixed(0)} KB${A.offline ? ', offline' : ', three.js pelo CDN'})`);
