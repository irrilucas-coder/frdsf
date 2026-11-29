---
name: audio-limpo
description: Normalização de áudio (-14 LUFS), remoção automática de silêncios e trilha de fundo com ducking sob a voz. Use quando o usuário pedir para limpar o áudio, deixar o volume igual, cortar pausas/silêncios, colocar música ou ruído branco de fundo.
---

# Áudio limpo

## Regras
- **Loudness final:** -14 LUFS integrado, pico real -1,5 dBTP (padrão de Reels, TikTok e YouTube). Toda entrega em `Export/` passa por isso.
- **Silêncios:** cortar pausas acima de 0,35 s abaixo de -35 dB, mantendo 80 ms de folga para a fala não ficar picotada. Em vídeo com música ambiente, subir o limiar para -30 dB.
- **Trilha/ruído branco:** volume base 0,15 e ducking automático quando a voz entra. Para gancho com ruído branco, deixe os 2 primeiros segundos sem voz e com o ruído mais alto (volume 0,5) antes de aplicar a trilha.
- Nunca cortar silêncio de cenas com ação sem fala (mordida, reação), só de cenas faladas.

## Comandos
```bash
tools/audio.sh normalizar ENTRADA.mp4 SAIDA.mp4
tools/audio.sh silencios ENTRADA.mp4 SAIDA.mp4            # padrão -35dB / 0.35 s
tools/audio.sh silencios ENTRADA.mp4 SAIDA.mp4 -30dB 0.5
tools/audio.sh trilha VIDEO.mp4 Audio_Voiceover/trilha.mp3 SAIDA.mp4 0.15
```
