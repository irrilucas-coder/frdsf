# 🎬 Estúdio de vídeo — frdsf

Workspace para criar e editar vídeos verticais (9:16) e horizontais (16:9): anúncios UGC, Reels, TikTok e VSL.
Prompts de UGC (Nano Banana + Google Flow) ficam em `ugc/`; a personagem oficial é a Luana (`ugc/minha-ugc.md`, imagens `ugc/luana-*-v3.jpg`).

## Pastas
| Pasta | Uso |
|---|---|
| `Raw_Footage/` | Cenas brutas do Flow/Veo/Omni (`cena1.mp4`, `cena2.mp4`… na ordem do roteiro) |
| `Audio_Voiceover/` | Voz, trilha, ruído branco, efeitos |
| `Reference/` | Logo, capa do produto, fotos do cliente, vídeos de referência |
| `Export/` | Entregas finais (`NOME-9x16.mp4`, `NOME-16x9.mp4`) |
| `tools/` | Scripts de edição (abaixo) e fonte das legendas |

## Ferramentas
| Ferramenta | Versão | Para quê |
|---|---|---|
| FFmpeg / FFprobe | 6.1.1 | Corte, junção, áudio, legenda queimada, render MP4 |
| Node.js / npm | 22 / 10 | HyperFrames (`npx hyperframes`) |
| Python + faster-whisper | 3.13 / 1.2.1 | Transcrição PT-BR com tempo por palavra (modelos `base` e `small`) |
| HyperFrames (HeyGen) | 0.9.x | HTML → vídeo: textos animados, motion graphics, telas de CTA |

Ambiente de nuvem: **frdsf-estudio-video** (libera o Hugging Face para os modelos do Whisper e instala o faster-whisper no início de cada sessão).

## Skills
- Locais (`.claude/skills/`): `montagem-9x16`, `legendas-ptbr`, `audio-limpo`.
- HyperFrames (`.agents/skills/`, ligadas em `.claude/skills/`): `hyperframes` (leia primeiro para qualquer motion graphic), `hyperframes-cli`, `hyperframes-registry` (cerca de 450 blocos prontos: transições, títulos, kinetic type, legendas), `media-use`, `reverse-any-video`, `style-sampling`, `slideshow`, `figma`, `remotion-to-hyperframes`.

## Comandos rápidos
```bash
# 1. juntar cenas em 9:16 (corta 0,3 s de respiro de cada ponta, preenche o quadro, 30 fps, áudio -14 LUFS)
tools/montar.sh Export/anuncio-9x16.mp4 Raw_Footage/cena*.mp4
tools/montar.sh Export/anuncio-16x9.mp4 --horizontal Raw_Footage/cena*.mp4
tools/montar.sh Export/anuncio.mp4 --corte-inicio 0.8 Raw_Footage/cena*.mp4   # gancho mais seco

# 2. áudio
tools/audio.sh silencios ENTRADA.mp4 SAIDA.mp4              # corta pausas (-35 dB, 0,35 s)
tools/audio.sh normalizar ENTRADA.mp4 SAIDA.mp4             # -14 LUFS
tools/audio.sh trilha VIDEO.mp4 Audio_Voiceover/trilha.mp3 SAIDA.mp4 0.15   # música com ducking

# 3. legenda dinâmica PT-BR palavra por palavra (gera também o .ass editável)
python3 tools/legendar.py ENTRADA.mp4 SAIDA.mp4                    # modelo small, 3 palavras, amarelo
python3 tools/legendar.py ENTRADA.mp4 SAIDA.mp4 --modelo medium --palavras 2 --cor 00E5FF
ffmpeg -y -i ENTRADA.mp4 -vf "ass=SAIDA.ass:fontsdir=tools/fonts" -c:a copy SAIDA.mp4   # requeimar após corrigir

# 4. motion graphics / tela final (HyperFrames)
npx hyperframes init minha-tela --skip-skills     # depois editar index.html (data-width=1080 data-height=1920)
npx hyperframes render --quality draft -o tela.mp4          # rascunho
npx hyperframes render --quality delivery -o tela.mp4       # final

# conferir uma entrega
ffprobe -v error -show_entries format=duration:stream=width,height,codec_name -of default=nw=1 Export/ARQUIVO.mp4
```

## Fluxo padrão de um anúncio
1. Cenas em `Raw_Footage/` → `tools/montar.sh` (gancho nos 3 primeiros segundos, cenas de 8 a 15 s).
2. `tools/audio.sh silencios` só se houver pausas na fala; nunca em cenas de ação sem fala.
3. Trilha/ruído branco com `tools/audio.sh trilha` (se houver).
4. `tools/legendar.py` → revisar o `.ass` (marcas, preços, gírias) → requeimar.
5. Tela final de CTA com HyperFrames e juntar no fim com `tools/montar.sh`.
6. Entregar em `Export/` e conferir com `ffprobe`.

## Observações
- Vídeos do Flow vêm sem legenda (os prompts pedem "(no subtitles)"); a legenda é sempre feita na edição.
- O loudnorm em uma passada fica perto de -14 LUFS (±1 LU); para entrega crítica, rode `tools/audio.sh normalizar` por último.
- A renderização da HyperFrames neste ambiente usa captura por screenshot (mais lenta); o Docker está instalado, mas não roda.
