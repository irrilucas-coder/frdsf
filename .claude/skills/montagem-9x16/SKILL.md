---
name: montagem-9x16
description: Montagem e corte automático de cenas curtas (8 a 15 s) em vídeo vertical 9:16 (ou 16:9) com gancho nos 3 primeiros segundos. Use quando o usuário pedir para montar, juntar, cortar ou editar cenas do Flow/Veo/Omni em um anúncio, Reels, TikTok ou VSL.
---

# Montagem 9:16 com gancho

## Entrada e saída
- Cenas brutas em `Raw_Footage/` (nomeie `cena1.mp4`, `cena2.mp4`… na ordem do roteiro).
- Voz/trilha em `Audio_Voiceover/`, referências (logo, capa, produto) em `Reference/`.
- Tudo que for entregue vai para `Export/` como `NOME-9x16.mp4` (1080x1920, 30 fps, H.264, AAC, -14 LUFS).

## Regras
1. **Gancho em até 3 s:** a primeira cena precisa abrir já em ação ou fala (sem respiro, sem logo no início). Se a cena 1 tem silêncio no começo, corte com `--corte-inicio` maior ou use `tools/audio.sh silencios`.
2. **Cenas de 8 a 15 s:** corte 0,2–0,4 s de respiro no início e fim de cada clipe (padrão 0,3 s). Nunca deixe uma cena passar de 15 s; divida se precisar.
3. **Sem barras pretas:** sempre preencher o quadro (scale com crop), nunca letterbox.
4. **Ordem:** gancho → problema/desejo → produto/prova → oferta → chamada (CTA). A tela final com CTA fica nos últimos 2–3 s.
5. **Depois de montar:** normalize o áudio, aplique legendas (skill `legendas-ptbr`) e confira com `ffprobe` duração, resolução e loudness.
6. **Motion graphics / telas de texto animadas:** use a skill `hyperframes` (HTML → MP4) e junte o MP4 resultante como uma cena.

## Comandos
```bash
# juntar cenas em 9:16, cortando 0,3 s de cada ponta
tools/montar.sh Export/anuncio-9x16.mp4 Raw_Footage/cena*.mp4
# versão horizontal 16:9
tools/montar.sh Export/anuncio-16x9.mp4 --horizontal Raw_Footage/cena*.mp4
# gancho mais seco: corta 0,8 s do começo de cada cena
tools/montar.sh Export/anuncio.mp4 --corte-inicio 0.8 Raw_Footage/cena*.mp4
# conferir
ffprobe -v error -show_entries format=duration:stream=width,height -of default=nw=1 Export/anuncio-9x16.mp4
```
