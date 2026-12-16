#!/usr/bin/env python3
"""contact_sheet.py - one JPG grid to LOOK at a storyboard, a frame folder or a finished video.

The agent reads this image (it is small) instead of opening dozens of full-HD frames. Every tile is labelled with
its frame number and time, so a correction can name the exact moment ("frame 212, the eyes look too early").

  python contact_sheet.py storyboard/                      # every PNG/JPG in the folder (sorted)
  python contact_sheet.py render_frames/ --count 24        # 24 frames spread evenly over the folder
  python contact_sheet.py video.mp4 --count 16 --fps 30    # 16 frames spread over the video (needs ffmpeg)
  python contact_sheet.py video.mp4 --times 0.5,2,3.2      # exact moments
  python contact_sheet.py a.png b.png c.png --out board.jpg --cols 3 --width 640

Options: --out FILE (default <input>_sheet.jpg)  --cols N (default 4)  --width PX per tile (default 480)
         --count N  --times t1,t2  --fps 30 (labels for folders)  --title "text"  --no-labels
Needs Pillow (pip install pillow). Without Pillow it falls back to ffmpeg's tile filter (no labels).
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

IMG = ('.png', '.jpg', '.jpeg', '.webp', '.bmp', '.exr', '.tif', '.tiff')
VID = ('.mp4', '.mov', '.mkv', '.webm', '.avi', '.m4v', '.gif')


def ffprobe_duration(path):
    out = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'json', path],
                         capture_output=True, text=True, check=True).stdout
    return float(json.loads(out)['format']['duration'])


def grab_video_frames(path, times, tmp):
    files = []
    for i, t in enumerate(times):
        f = os.path.join(tmp, f'g_{i:04d}.png')
        subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-ss', f'{t:.3f}', '-i', path, '-frames:v', '1', f],
                       check=True)
        if os.path.exists(f):
            files.append(f)
    return files


def frame_number(name):
    m = re.findall(r'(\d+)', os.path.basename(name))
    return int(m[-1]) if m else None


def spread(items, count):
    if not count or count >= len(items):
        return items
    if count == 1:
        return [items[len(items) // 2]]
    return [items[round(i * (len(items) - 1) / (count - 1))] for i in range(count)]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('inputs', nargs='+')
    ap.add_argument('--out')
    ap.add_argument('--cols', type=int, default=4)
    ap.add_argument('--width', type=int, default=480)
    ap.add_argument('--count', type=int, default=0)
    ap.add_argument('--times')
    ap.add_argument('--fps', type=float, default=30)
    ap.add_argument('--title')
    ap.add_argument('--no-labels', action='store_true')
    a = ap.parse_args()

    tmp = tempfile.mkdtemp(prefix='sheet_')
    labels = []
    try:
        first = a.inputs[0]
        if len(a.inputs) == 1 and os.path.isfile(first) and first.lower().endswith(VID):
            dur = ffprobe_duration(first)
            if a.times:
                times = [float(x) for x in a.times.split(',') if x.strip()]
            else:
                n = a.count or 12
                times = [(i + 0.5) * dur / n for i in range(n)]
            files = grab_video_frames(first, times, tmp)
            labels = [f'{t:6.2f}s  f{round(t * a.fps)}' for t in times[:len(files)]]
            base = os.path.splitext(first)[0]
        else:
            files = []
            for p in a.inputs:
                if os.path.isdir(p):
                    files += sorted(os.path.join(p, f) for f in os.listdir(p) if f.lower().endswith(IMG))
                elif os.path.isfile(p):
                    files.append(p)
            files = spread(files, a.count)
            for f in files:
                n = frame_number(f)
                m = re.search(r'_(\d+)s(\d+)', os.path.basename(f))  # still_03_2s50.png -> 2.50 s
                if m:
                    labels.append(f'{os.path.basename(f)}  {m.group(1)}.{m.group(2)}s')
                elif n is not None:
                    labels.append(f'f{n}  {n / a.fps:6.2f}s')
                else:
                    labels.append(os.path.basename(f))
            base = first.rstrip('/\\') if os.path.isdir(first) else os.path.splitext(first)[0]
        if not files:
            sys.exit('nenhuma imagem encontrada')
        out = a.out or base + '_sheet.jpg'

        try:
            from PIL import Image, ImageDraw, ImageFont
        except ImportError:
            print('Pillow ausente: usando ffmpeg tile (sem rótulos). pip install pillow para rótulos.')
            lst = os.path.join(tmp, 'list.txt')
            with open(lst, 'w', encoding='utf-8') as fh:
                for f in files:
                    fh.write(f"file '{os.path.abspath(f)}'\n")
            rows = (len(files) + a.cols - 1) // a.cols
            subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', lst, '-vf',
                            f'scale={a.width}:-1,tile={a.cols}x{rows}', '-frames:v', '1', out], check=True)
            print(out)
            return

        thumbs = []
        for f in files:
            im = Image.open(f)
            if im.mode not in ('RGB', 'RGBA'):
                im = im.convert('RGBA')
            if im.mode == 'RGBA':  # transparent renders: show them on a checker so holes are visible
                bg = Image.new('RGB', im.size, (60, 60, 60))
                ck = Image.new('RGB', (32, 32), (90, 90, 90))
                for y in range(0, im.size[1], 64):
                    for x in range(0, im.size[0], 64):
                        bg.paste(ck, (x, y)); bg.paste(ck, (x + 32, y + 32))
                bg.paste(im, mask=im.split()[3])
                im = bg
            h = round(im.size[1] * a.width / im.size[0])
            thumbs.append(im.resize((a.width, h), Image.LANCZOS))
        th = max(t.size[1] for t in thumbs)
        pad, lab = 6, (0 if a.no_labels else 22)
        top = 34 if a.title else 0
        cols = min(a.cols, len(thumbs))
        rows = (len(thumbs) + cols - 1) // cols
        sheet = Image.new('RGB', (cols * (a.width + pad) + pad, top + rows * (th + lab + pad) + pad), (18, 18, 20))
        d = ImageDraw.Draw(sheet)
        try:
            font = ImageFont.truetype('arial.ttf', 15)
            tfont = ImageFont.truetype('arial.ttf', 20)
        except OSError:
            font = tfont = ImageFont.load_default()
        if a.title:
            d.text((pad + 4, 7), a.title, fill=(235, 235, 235), font=tfont)
        for i, t in enumerate(thumbs):
            x = pad + (i % cols) * (a.width + pad)
            y = top + pad + (i // cols) * (th + lab + pad)
            sheet.paste(t, (x, y + lab))
            if lab:
                d.text((x + 3, y + 3), f'{i + 1:02d}  {labels[i] if i < len(labels) else ""}', fill=(220, 220, 220), font=font)
        sheet.save(out, quality=88)
        print(out)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    main()
