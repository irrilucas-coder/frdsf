#!/usr/bin/env bash
# Junta cenas curtas num vídeo só, no formato escolhido, com áudio normalizado.
#
# Uso:
#   tools/montar.sh SAIDA.mp4 [--horizontal] [--corte-inicio 0.3] [--corte-fim 0.3] cena1.mp4 cena2.mp4 ...
#
# - Padrão 9:16 (1080x1920); --horizontal gera 16:9 (1920x1080).
# - Cada cena é cortada no início/fim (respiros), redimensionada com preenchimento (crop, sem barras),
#   convertida para 30 fps e tem o áudio normalizado antes de juntar.
set -euo pipefail

saida="$1"; shift
W=1080; H=1920; ini=0.3; fim=0.3
cenas=()
while [ $# -gt 0 ]; do
  case "$1" in
    --horizontal) W=1920; H=1080 ;;
    --corte-inicio) ini="$2"; shift ;;
    --corte-fim) fim="$2"; shift ;;
    *) cenas+=("$1") ;;
  esac
  shift
done
[ ${#cenas[@]} -gt 0 ] || { echo "Passe ao menos uma cena."; exit 1; }

tmp=$(mktemp -d)
lista="$tmp/lista.txt"
i=0
for c in "${cenas[@]}"; do
  dur=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$c")
  len=$(python3 -c "print(max(0.5, $dur - $ini - $fim))")
  out="$tmp/c$i.mp4"
  if ffprobe -v error -select_streams a -show_entries stream=index -of csv=p=0 "$c" | grep -q .; then
    amap=(-map 0:a:0)
    af=(-af "loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000")
  else
    # cena sem áudio: gera silêncio para o concat não quebrar
    amap=(-map 1:a:0)
    af=(-af "aresample=48000")
  fi
  ffmpeg -y -v error -ss "$ini" -t "$len" -i "$c" -f lavfi -t "$len" -i anullsrc=r=48000:cl=stereo \
    -vf "scale=${W}:${H}:force_original_aspect_ratio=increase,crop=${W}:${H},fps=30,setsar=1" \
    -map 0:v:0 "${amap[@]}" "${af[@]}" -c:v libx264 -preset medium -crf 18 -pix_fmt yuv420p \
    -c:a aac -b:a 192k -ar 48000 -ac 2 -shortest "$out"
  echo "file '$out'" >> "$lista"
  i=$((i+1))
done

ffmpeg -y -v error -f concat -safe 0 -i "$lista" -c copy -movflags +faststart "$saida"
rm -rf "$tmp"
echo "OK: $saida (${W}x${H}, ${#cenas[@]} cenas)"
