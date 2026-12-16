# 10 · Motor three.js: explicativos estilizados em minutos

Use quando o pedido cabe num dos 8 visuais (`06-estilos.md`), quando a entrega é um HTML interativo, ou quando a
velocidade importa mais que a física do Cycles. Um vídeo de 8–12 s com som sai em ~1 minuto numa GPU comum.

Requisitos: Node 22+, Chrome ou Edge, ffmpeg (o `doctor` confere). three.js 0.187.0 vem junto
(`assets/threejs/vendor/`, licença MIT): nada é baixado para renderizar.

## 1. Fluxo (o mesmo dos prompts originais)

1. **Conteúdo.** Sem tema/roteiro? Peça antes de construir.
2. **Storyboard primeiro**, e espere o OK:
   - uma grade de painéis, um por batida (3–6), cada um um still do quadro-chave daquela batida, renderizado com o kit
     STAGE a partir de um bloqueio da cena (formas simples nas posições, câmera e luz finais, textos no lugar);
   - embaixo de cada painel: número da batida, início e fim, texto exato na tela, o que muda em relação ao painel
     anterior, o que a câmera faz e os sons principais; abaixo da grade, os fatos e números que você supôs;
   - mostre como página HTML (artefato) se o agente puder, senão a folha de contato + tabela.
   ```
   node <skill>/scripts/threejs/render_threejs.mjs --style meu-estilo.js --storyboard 5 --outdir storyboard/ --samples 16
   node <skill>/scripts/threejs/render_threejs.mjs --style meu-estilo.js --stills 0.8,2.6,4.4,6.9 --outdir storyboard/
   ```
3. **Depois do OK**, construa a animação completa exatamente como no storyboard, reaproveitando o código da cena.
4. **Entregas**: um HTML autocontido (canvas 1920×1080 escalado para caber, barra com play/pause, linha do tempo,
   tempo, som liga/desliga, loop ligado) e o MP4.
   ```
   node <skill>/scripts/threejs/bundle_html.mjs --style meu-estilo.js --out explicativo.html [--offline]
   node <skill>/scripts/threejs/render_threejs.mjs --style meu-estilo.js --out explicativo.mp4 [--samples 64]
   python <skill>/scripts/estudio.py qa explicativo.mp4
   ```
   `--offline` embute o three.js (~2,4 MB, funciona sem internet); sem ele o HTML carrega o three.js 0.187.0 do
   jsDelivr por import map (~130 KB). Fontes do Google são carregadas pela página (sem internet, use `--fonts off`
   no render e fontes do sistema).

## 2. Escrevendo um estilo

Comece copiando a referência do visual (`assets/threejs/styles/<id>.js`) para a pasta do projeto e troque o bloco de
conteúdo e o `build`. Estrutura:

```js
// STYLE meu-tema | uses: lib/stage.js + lib/sound.js [+ lib/text3d.js | lib/strokefont.js] | Google Fonts: Fredoka
{
  // ---- conteúdo (o único bloco que muda de tema para tema)
  const STEPS = ['...'];
  // ---- um único relógio para imagem e som (segundos)
  const T = { a: 1.2, b: 2.6, fim: 8 };

  registerStyle({
    id: 'meu-tema', name: 'Meu tema',
    look: '...', light: '...', materials: '...', camera: '...', post: '...', explains: '...',
    duration: 8,
    fonts: ['700 150px "Fredoka"'],
    render: { samples: 64, shutter: 0.5, tone: 'neutral', exposure: 1, bloom: 0.3, vignette: 0.2, grain: 0.02,
              fov: 30, background: '#f3eadf' },
    build(S) {
      const { THREE, K, scene, camera } = S;
      // monte TUDO aqui (geometria, materiais, luzes, K.env(...)); nada carregado de fora
      return {
        update(t) {            // PURA: a cena inteira em função de t (qualquer quadro, em qualquer ordem)
          K.look(camera, camPath(t), aimPath(t));
          K.focus(camera, focusPath(t), 0.05);
        },
        // overlay(ctx, t, W, H) { ... }   // opcional: canvas 2D por cima (legendas nítidas)
      };
    },
    sound(k) {                 // mesmo relógio T
      k.bed('room', 0, T.fim);
      k.play('pop', T.a, { gain: 0.8 });
    },
  });
}
```

Regras que fazem funcionar:
- `update(t)` é **pura**: nenhum estado acumulado entre quadros; tudo calculado a partir de `t` (o render pula e
  repete quadros, e cada quadro é a média de N sub-renders para motion blur e DOF reais).
- Imagem e som leem a mesma tabela `T`; um som começa no quadro exato do evento.
- Nada baixado (modelos, imagens, HDRIs, texturas): geometria e texturas em código (`K.canvasTex`).
- Câmera contínua com `K.path` (passa pelos pontos sem parar) e `K.track` (para em cada chave); nunca totalmente parada.
- Texto que importa: grande, nítido, tempo para ler; legendas pequenas, nunca o assunto.

## 3. Kits (classic scripts, globais)

**STAGE** (`lib/stage.js`, global `K` + `registerStyle`): renderização de cinema por acumulação (cada quadro = média de
N sub-renders → motion blur, anti-aliasing, DOF e sombras de luz de área reais), bloom HDR, tone mapping
(`filmic`, `neutral` = Khronos PBR Neutral, `agx`), vinheta, grão, aberração cromática, overlay 2D.
- Tempo: `K.seg(t, a, b, ease)` (progresso 0..1 numa janela), `K.ease.{linear,in,out,inOut,outQuint,inOutQuint,
  outExpo,inExpo,outBack,inBack,outElastic,outBounce}`, `K.spring(t, freq, damp)`, `K.track(chaves)`,
  `K.path(chaves)`, `K.smooth`, `K.map`, `K.lerp`, `K.clamp`.
- Aleatório: `K.rng(seed)`, `K.hash(x,y,z)`, `K.noise(seed)`, `K.halton`.
- Geometria/texto: `K.roundedBox(w,h,d,r)`, `K.roundedRect(w,h,r)`, `K.tube(pts, r)`, `K.place(instanced, i, p, r, s)`,
  `K.textPlane(texto, {font, color, height, glow, lit})`, `K.canvasTex(w, h, desenhar)`.
- Luz: `K.env(S, {top, horizon, bottom, panels, intensity})` (ambiente para reflexos, sem HDRI), `K.spot(S, {...soft})`,
  `K.sun(S, {...})`, `K.skyLight(S, {...})` (oclusão física), `K.mirrorFloor(S, {...})` (chão espelhado/molhado).
- Câmera: `K.look(camera, pos, alvo, fov, roll)`, `K.focus(camera, distância_ou_ponto, abertura)`.
- Opções `render: {...}`: `samples, shutter, fps, exposure, tone, bloom, bloomThreshold, bloomRadius, vignette, grain,
  ca, saturation, contrast, lift, fov, near, far, background, shadows`.

**SOUND** (`lib/sound.js`): síntese Web Audio determinística, o mesmo código toca ao vivo e renderiza offline.
`k.play(nome, t, {gain, pan, f, dur, ...})`, `k.bed(nome, t0, t1, {gain})`, `k.music(nome, t0, t1, {bpm, chords,
gain})`, `k.tone(t, {...})`, `k.noise(t, {...})`, `k.withMinor(fn)`, modo narração `{voiceover: true}`. Catálogo em
`07-som.md`.

**TEXT3D** (`lib/text3d.js`, carregar depois do STAGE): letras 3D sólidas de qualquer fonte CSS, sem biblioteca de
fontes. `K.text3d(texto, {font, size, depth, bevel, align, lineHeight, letterSpacing})` → uma geometria;
`K.text3dLetters(...)` → uma geometria por letra (animar letra a letra); `K.textShapes(...)`.

**STROKEFONT** (`lib/strokefont.js`, global `STROKEFONT`): fonte de traço único arredondada para letreiros de tubo
(neon, blueprint). `STROKEFONT.layout(texto, {size, spacing, align, round, step})` → `{strokes: [{points, closed}],
width, height, glyphs}`; passe os pontos para `K.tube`.

## 4. Renderizar (`render_threejs.mjs`)

```
node render_threejs.mjs --style s.js --out v.mp4 [--samples 64] [--fps 30] [--width 1080 --height 1920]
node render_threejs.mjs --style s.js --out v.mp4 --preview                  # 4 amostras, 1 quadro a cada 2: rascunho
node render_threejs.mjs --style s.js --out v.mp4 --frames 120-180           # refaz só esses quadros e reencoda
node render_threejs.mjs --page pagina.html --out v.mp4                      # qualquer página com window.seek(t) + DURATION
```
Opções: `--keep-frames`, `--frames-dir`, `--no-audio`, `--lufs -14`, `--crf 16`, `--jpeg`, `--gpu swiftshader` (sem GPU,
lento), `--chrome CAMINHO`, `--fonts off`, `--grade "eq=saturation=1.05"`, `--timeout 300`, `--verbose`.
Também via CLI: `python <skill>/scripts/estudio.py three --style s.js --out v.mp4`.

Notas de máquina:
- Windows usa ANGLE/Direct3D 11. Estilos com shaders grandes (Neon Sign) compilam por 1–2 min no primeiro render; o
  renderizador mostra "compilando shaders…" e guarda o cache num perfil persistente (`~/.cache/estudio-3d/chrome`), então
  os próximos são rápidos. `ESTUDIO_TEMP_PROFILE=1` usa perfil temporário.
- Se o Chrome perder o contexto WebGL, o render para com erro claro; tente `--gpu swiftshader` (CPU) para confirmar.
- Os quadros vão do navegador para o disco por upload binário local; nada sai da máquina.

## 5. Páginas HTML como camadas (títulos, legendas, telas de app)

`html_to_png.mjs` transforma HTML/CSS em PNG ou em sequência/vídeo com alfa:
```
node html_to_png.mjs cartela.html --out cartela.png
node html_to_png.mjs legenda.html --out legenda.png --transparent
node html_to_png.mjs tela_app.html --out tela.png --width 1170 --height 2532        # para mapear numa tela 3D
node html_to_png.mjs titulo.html --seq --duration 3 --fps 30 --out titulo.mov --transparent   # ProRes 4444
```
Animações CSS (`@keyframes`) são congeladas e posicionadas quadro a quadro (ou a página expõe `window.seek(t)`).
Use para: interfaces que vão numa tela dentro do 3D (`st.M.image(png, emissive=True)`), cartela final, legendas.
Prefira texto DENTRO do 3D; camadas 2D por cima só quando a tipografia exige (`assemble --overlay titulo.mov@1.5`).

## 6. Exemplos de referência (código original, um tema de exemplo cada)

| Arquivo | Tema de exemplo | Kits |
|---|---|---|
| `low-poly.js` | o ciclo da água | stage, sound |
| `paper-pop-up.js` | da flor ao pote de mel | stage, sound |
| `soft-clay.js` | juros compostos | stage, sound, text3d |
| `tiny-diorama.js` | como a encomenda chega | stage, sound |
| `blueprint-build.js` | mesa ergonômica | stage, sound, strokefont |
| `spotlight-stage.js` | o primeiro voo motorizado | stage, sound |
| `neon-sign.js` | como o arco-íris se forma | stage, sound, strokefont |
| `floating-screens.js` | pedir pão numa padaria em 3 passos | stage, sound |

Abra o player para ver ao vivo: sirva a pasta `assets/threejs` (`python -m http.server` dentro dela) e abra
`player.html?style=styles/low-poly.js`, ou gere o HTML autocontido com `bundle_html.mjs`.
