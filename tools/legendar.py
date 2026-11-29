#!/usr/bin/env python3
"""Transcreve um vídeo em PT-BR com faster-whisper e queima legendas dinâmicas palavra por palavra.

Uso:
  python3 tools/legendar.py ENTRADA.mp4 SAIDA.mp4 [--modelo small] [--palavras 3] [--cor FFD400] [--idioma pt]
        [--audio SO_A_VOZ.mp4 --inicio 17.7] [--corrigir hamburgueira=hamburgueria]

Gera também SAIDA.ass (legenda editável) ao lado do vídeo.
Estilo: caixa alta, fonte grossa, contorno preto, palavra falada destacada em amarelo, terço inferior.
"""
import argparse
import os
import subprocess
import sys

import numpy as np
from faster_whisper import WhisperModel

FONTES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")


def ts(seg):
    h = int(seg // 3600)
    m = int(seg % 3600 // 60)
    s = seg % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def dimensoes(video):
    out = subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=width,height", "-of", "csv=p=0", video,
    ]).decode().strip()
    w, h = out.split(",")
    return int(w), int(h)


def carregar_audio(video):
    # decodifica com o FFmpeg do sistema (16 kHz mono) em vez do PyAV, que muda de API entre versões
    pcm = subprocess.check_output([
        "ffmpeg", "-v", "error", "-i", video, "-vn", "-ac", "1", "-ar", "16000", "-f", "s16le", "-",
    ])
    return np.frombuffer(pcm, np.int16).astype(np.float32) / 32768.0


def transcrever(video, modelo, idioma):
    model = WhisperModel(modelo, device="cpu", compute_type="int8")
    segs, _ = model.transcribe(carregar_audio(video), language=idioma, word_timestamps=True, vad_filter=True)
    palavras = []
    for s in segs:
        for w in s.words or []:
            texto = w.word.strip()
            if texto:
                palavras.append((w.start, w.end, texto))
    return palavras


def gerar_ass(palavras, w, h, por_bloco, cor):
    tam = int(h * 0.055)
    margem = int(h * 0.22)
    # cor ASS é &HBBGGRR
    destaque = f"&H00{cor[4:6]}{cor[2:4]}{cor[0:2]}"
    linhas = [
        "[Script Info]", "ScriptType: v4.00+", f"PlayResX: {w}", f"PlayResY: {h}", "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: Pop,Nunito Sans ExtraBold,{tam},&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,"
        f"-1,0,0,0,100,100,0,0,1,{max(4, tam // 12)},2,2,60,60,{margem},1",
        "", "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    # blocos de até `por_bloco` palavras, quebrando sempre no fim de frase
    blocos, atual = [], []
    for p in palavras:
        atual.append(p)
        if len(atual) == por_bloco or p[2].endswith((".", "!", "?")):
            blocos.append(atual)
            atual = []
    if atual:
        blocos.append(atual)
    for bloco in blocos:
        for j, (ini, fim, _) in enumerate(bloco):
            # cada palavra ganha seu próprio evento com ela destacada
            fim_evt = bloco[j + 1][0] if j + 1 < len(bloco) else fim
            partes = []
            for k, (_, _, t) in enumerate(bloco):
                t = t.upper().rstrip(".,")
                if k == j:
                    partes.append(r"{\c" + destaque + r"&\fscx110\fscy110}" + t + r"{\r}")
                else:
                    partes.append(t)
            linhas.append(f"Dialogue: 0,{ts(ini)},{ts(fim_evt)},Pop,,0,0,0,,{' '.join(partes)}")
    return "\n".join(linhas) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("entrada")
    ap.add_argument("saida")
    ap.add_argument("--modelo", default="small")
    ap.add_argument("--palavras", type=int, default=3)
    ap.add_argument("--cor", default="FFD400", help="cor de destaque em hex RRGGBB")
    ap.add_argument("--idioma", default="pt")
    ap.add_argument("--audio", help="transcrever deste arquivo (ex.: só a voz, sem música) em vez do vídeo")
    ap.add_argument("--inicio", type=float, default=0.0, help="segundos a somar nos tempos (onde a fala começa no vídeo)")
    ap.add_argument("--corrigir", action="append", default=[], metavar="ERRADO=CERTO",
                    help="troca palavras transcritas erradas (pode repetir)")
    a = ap.parse_args()

    palavras = transcrever(a.audio or a.entrada, a.modelo, a.idioma)
    trocas = dict(c.split("=", 1) for c in a.corrigir)
    palavras = [
        (ini + a.inicio, fim + a.inicio, trocas.get(t.strip(".,!?").lower(), None) and
         t.lower().replace(t.strip(".,!?").lower(), trocas[t.strip(".,!?").lower()]) or t)
        for ini, fim, t in palavras
    ]
    if not palavras:
        sys.exit("Nenhuma fala encontrada no vídeo.")
    w, h = dimensoes(a.entrada)
    ass = os.path.splitext(a.saida)[0] + ".ass"
    with open(ass, "w", encoding="utf-8") as f:
        f.write(gerar_ass(palavras, w, h, a.palavras, a.cor))
    filtro = f"ass={ass}:fontsdir={FONTES}"
    subprocess.check_call([
        "ffmpeg", "-y", "-v", "error", "-i", a.entrada, "-vf", filtro,
        "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
        "-c:a", "copy", a.saida,
    ])
    print(f"OK: {a.saida} ({len(palavras)} palavras) | legenda: {ass}")


if __name__ == "__main__":
    main()
