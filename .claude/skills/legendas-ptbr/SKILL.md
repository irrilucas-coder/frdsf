---
name: legendas-ptbr
description: Gera legendas dinâmicas em português do Brasil, sincronizadas palavra por palavra com faster-whisper, e queima no vídeo (estilo Reels/TikTok com a palavra falada destacada). Use quando o usuário pedir legenda, caption, texto da fala na tela ou legendagem automática.
---

# Legendas dinâmicas PT-BR

## Como funciona
`tools/legendar.py` transcreve com faster-whisper (`language="pt"`, `word_timestamps=True`, VAD ligado), agrupa 3 palavras por vez e destaca a palavra que está sendo falada. Gera um `.ass` editável ao lado do vídeo e queima com FFmpeg.

## Regras de estilo
- Caixa alta, fonte grossa (`tools/fonts/NunitoSans-ExtraBold.ttf`), branco com contorno preto, palavra ativa em amarelo `#FFD400` e 10% maior.
- Posição no terço inferior, acima da área dos botões do Reels/TikTok (margem de 22% da altura). Nunca cobrir rosto ou produto.
- 2 a 4 palavras por bloco (`--palavras`). Em fala rápida use 2; em fala calma, 3–4.
- Modelo `small` por padrão (bom em PT-BR no CPU). Use `medium` se errar nomes, `base` para teste rápido.
- Depois de gerar, leia o `.ass`, corrija nomes de marca, preços e gírias erradas e queime de novo com `ffmpeg -vf ass=ARQUIVO.ass:fontsdir=tools/fonts`.
- Vídeos do Flow gerados com "(no subtitles)" vêm sem legenda; a legenda é sempre colocada aqui, na edição.

## Comandos
```bash
python3 tools/legendar.py Export/anuncio-9x16.mp4 Export/anuncio-9x16-legendado.mp4
python3 tools/legendar.py ENTRADA.mp4 SAIDA.mp4 --modelo medium --palavras 2 --cor 00E5FF
# requeimar depois de corrigir o .ass
ffmpeg -y -i ENTRADA.mp4 -vf "ass=SAIDA.ass:fontsdir=tools/fonts" -c:a copy SAIDA.mp4
```
