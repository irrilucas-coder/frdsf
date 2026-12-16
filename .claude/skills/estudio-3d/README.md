# estudio-3d

Skill de agente para fazer **vídeos com 3D de verdade** no lugar de geradores de vídeo por IA (Seedance, Veo,
Kling...): o agente escreve a cena em código, o **Blender renderiza no Cycles** (luz física, profundidade de campo
e motion blur reais) ou o **three.js** faz explicativos estilizados em minutos, e o som sai sincronizado no quadro
exato, mixado a -14 LUFS. Cada etapa passa por aprovação e por revisão das folhas de contato.

Faz: comerciais, vídeos de produto, mascotes e robôs animados no estilo Pixar, explicativos, motion graphics 3D,
logos em vidro, intros, stop-motion de massinha, os 8 visuais three.js (low-poly, papel pop-up, massinha,
diorama, blueprint, palco, neon, telas flutuantes), animatics com voz guia, e três formatos de comercial prontos
(The Claw, The Launch Crew, The Next Leap).

Trabalha **do zero** (tudo modelado em código, nada baixado) **ou com os seus arquivos**: modelo 3D do produto ou
personagem (GLB, FBX, OBJ, STL, USD, BLEND), arte da embalagem ou do rótulo, logo em SVG, fotos, gravação de tela,
fonte da marca, locução e trilha. O comando `inspect` olha cada arquivo, renderiza vistas dos modelos e diz como
usá-lo.

## Requisitos

| Item | Para quê | Obrigatório? |
|---|---|---|
| Python 3.8+ | a CLI `scripts/estudio.py` (só biblioteca padrão) | sim |
| Blender 4.2+ (testado só no 5.3) | cenas e render Cycles | para o motor Blender |
| ffmpeg + ffprobe | montar vídeo, som, QA | sim |
| Node 22+ e Chrome ou Edge | motor three.js e síntese de som | para three.js e para os efeitos sonoros |
| GPU (NVIDIA/AMD/Apple) | Cycles rápido | recomendado |
| Pillow | rótulos nas folhas de contato | opcional |

`python scripts/estudio.py doctor` confere tudo. three.js 0.187.0 vem junto (`assets/threejs/vendor/`, MIT).
A skill nunca instala, baixa ou paga nada sem perguntar.

## Instalar

A skill é esta pasta inteira (`SKILL.md` + `references/` + `scripts/` + `assets/`). Copie-a para a pasta de
skills do seu agente:

| Agente | Pasta |
|---|---|
| Claude Code | `~/.claude/skills/estudio-3d/` |
| Codex (OpenAI) | `~/.codex/skills/estudio-3d/` |
| OpenCode | `~/.config/opencode/skills/estudio-3d/` (também lê `~/.claude/skills/`) |
| Agentes que seguem o padrão aberto | `~/.agents/skills/estudio-3d/` |
| Google Antigravity (Gemini) | `~/.gemini/config/skills/estudio-3d/` (raiz global de customizações) |
| Gemini CLI | `~/.gemini/skills/estudio-3d/` nas versões com suporte a skills; nas outras, ponha em `~/.gemini/GEMINI.md` uma linha `@/caminho/absoluto/estudio-3d/AGENTS.md` |
| Qualquer outro | abra a pasta no agente: o `AGENTS.md` aponta para o `SKILL.md` |

Windows (PowerShell), a partir da pasta que contém `estudio-3d`:
```powershell
foreach ($d in "$HOME\.claude\skills", "$HOME\.codex\skills", "$HOME\.agents\skills", "$HOME\.config\opencode\skills", "$HOME\.gemini\config\skills") { New-Item -ItemType Directory -Force $d | Out-Null; Copy-Item -Recurse -Force .\estudio-3d "$d\" }
```
macOS/Linux:
```bash
for d in ~/.claude/skills ~/.codex/skills ~/.agents/skills ~/.config/opencode/skills ~/.gemini/config/skills; do mkdir -p "$d" && cp -R estudio-3d "$d/"; done
```
Depois, uma vez: `python ~/.claude/skills/estudio-3d/scripts/estudio.py doctor` (ou o caminho onde instalou).
Se o Blender não for encontrado: `doctor --blender "C:/caminho/blender.exe" --save`.

## Usar

Peça em linguagem normal; a skill entra sozinha. Exemplos:
- "Faz um vídeo de 8 s de um mascote laranja abrindo um presente, estilo Pixar."
- "Comercial de 15 s do meu perfume, vidro e dourado, fundo escuro. O logo está em `logo.svg`."
- "Explicativo de 3 passos sobre como pedir pão numa padaria, estilo telas flutuantes."
- "Comercial de 10 s do meu tênis. O modelo está em `assets/tenis.glb` (28 cm de comprimento) e a caixa em
  `assets/caixa_*.png`."
- "Vídeo do meu app: o celular gira e mostra a gravação de tela `assets/app.mp4`."
- Cole um dos pedidos de `references/11-formatos-comerciais.md` preenchido com a sua marca.

O agente vai: perguntar o briefing → escrever o roteiro com tempo → mostrar stills de teste → storyboard →
prévia com som → render final → QA. Para corrigir, diga: "Em [segundo], [o que vê]. Quero [resultado]. Não mude
o resto."

## Mapa

```
SKILL.md                 instruções principais (o agente lê primeiro)
AGENTS.md                ponte para agentes sem suporte a skills
references/01..12        direção, roteiro, API do Blender, animação, materiais, estilos, som, QA, arquivos do
                         usuário, three.js, formatos de comercial, nuvem
scripts/estudio.py       CLI: doctor new inspect build stills preview estimate render sound mix assemble qa
                         sheet three voz animatic
scripts/studio/          biblioteca Python que roda dentro do Blender (formas, materiais, luz, câmera,
                         movimento, personagens, som, render)
scripts/threejs/         render headless do three.js, som offline, HTML autocontido, HTML→PNG
assets/templates/        cenas testadas (mascote, produto, explicativo, vazio), briefing, roteiro, nuvem (Modal)
assets/threejs/          kits STAGE/SOUND/TEXT3D/STROKEFONT, 8 estilos de referência, three.js
```

## Notas

- O modelo de render na nuvem (`assets/templates/modal_render.py`) precisa de conta paga no Modal e não foi
  executado aqui; a skill sempre pede OK e roda um bloco de teste antes.
- A voz do comando `voz` é o sintetizador do sistema, feita para medir tempo e montar animatics; a voz final é
  gravada pelo usuário ou feita por um serviço que ele aprovar.
