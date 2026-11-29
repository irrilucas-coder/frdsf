#!/usr/bin/env bash
# Limpa o áudio de um vídeo ou arquivo de voz.
#
# Uso:
#   tools/audio.sh normalizar ENTRADA SAIDA            # loudness -14 LUFS (padrão Reels/TikTok/YouTube)
#   tools/audio.sh silencios ENTRADA SAIDA [-35dB] [0.35]  # corta silêncios (vídeo e áudio juntos)
#   tools/audio.sh trilha VIDEO MUSICA SAIDA [0.15]     # música de fundo abaixando sob a voz (ducking)
set -euo pipefail
modo="$1"; shift

case "$modo" in
  normalizar)
    in="$1"; out="$2"
    if ffprobe -v error -select_streams v -show_entries stream=index -of csv=p=0 "$in" | grep -q .; then
      ffmpeg -y -v error -i "$in" -c:v copy -af "loudnorm=I=-14:TP=-1.5:LRA=11" -c:a aac -b:a 192k "$out"
    else
      ffmpeg -y -v error -i "$in" -af "loudnorm=I=-14:TP=-1.5:LRA=11" "$out"
    fi
    ;;
  silencios)
    in="$1"; out="$2"; lim="${3:--35dB}"; min="${4:-0.35}"
    # detecta trechos falados e mantém só eles, cortando vídeo e áudio nos mesmos pontos
    trechos=$(ffmpeg -v info -i "$in" -af "silencedetect=noise=${lim}:d=${min}" -f null - 2>&1 | \
      python3 -c "
import re,sys,subprocess
log=sys.stdin.read()
dur=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0','$in']).decode())
ini=[float(x) for x in re.findall(r'silence_start: ([\d.]+)',log)]
fim=[float(x) for x in re.findall(r'silence_end: ([\d.]+)',log)]
pad=0.08; keep=[]; t=0.0
for s,e in zip(ini,fim+[dur]*(len(ini)-len(fim))):
    if s-t>0.05: keep.append((max(0,t-pad),min(dur,s+pad)))
    t=e
if dur-t>0.05: keep.append((max(0,t-pad),dur))
print(';'.join(f'{a:.3f},{b:.3f}' for a,b in keep))
")
    [ -n "$trechos" ] || { echo "Nada para manter."; exit 1; }
    sel=$(echo "$trechos" | tr ';' '\n' | awk -F, '{printf "%sbetween(t,%s,%s)", (NR>1?"+":""), $1, $2}')
    ffmpeg -y -v error -i "$in" \
      -vf "select='$sel',setpts=N/FRAME_RATE/TB" -af "aselect='$sel',asetpts=N/SR/TB" \
      -c:v libx264 -preset medium -crf 18 -pix_fmt yuv420p -c:a aac -b:a 192k "$out"
    ;;
  trilha)
    vid="$1"; mus="$2"; out="$3"; vol="${4:-0.15}"
    ffmpeg -y -v error -i "$vid" -stream_loop -1 -i "$mus" -filter_complex \
      "[0:a]asplit=2[voz][chave];[1:a]volume=${vol}[m];[m][chave]sidechaincompress=threshold=0.05:ratio=8:attack=20:release=300[duck];[voz][duck]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11[a]" \
      -map 0:v -map "[a]" -c:v copy -c:a aac -b:a 192k -shortest "$out"
    ;;
  *) echo "Modos: normalizar | silencios | trilha"; exit 1 ;;
esac
echo "OK"
