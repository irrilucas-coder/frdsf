import math, os, sys
W, H, FPS, DUR = 1080, 1920, 30, 10
out = sys.argv[1]

def clamp(x, a=0, b=1): return max(a, min(b, x))
def ease(t): t = clamp(t); return 1 - (1 - t) ** 3            # ease-out cubic
def back(t):                                                    # ease-out back (overshoot)
    t = clamp(t); c = 1.70158
    return 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2
def prog(t, start, length): return clamp((t - start) / length)

items = ["Texto animado", "Cores e transições", "Pronto para Reels"]

for f in range(FPS * DUR):
    t = f / FPS
    ang = 20 * t                                  # gradient slowly rotates
    fade_out = 1 - prog(t, DUR - 0.5, 0.5)
    fade_in = prog(t, 0, 0.4)
    g = []
    g.append(f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
<defs>
 <linearGradient id="bg" gradientUnits="objectBoundingBox" gradientTransform="rotate({ang:.2f} .5 .5)">
  <stop offset="0" stop-color="#1b1446"/><stop offset=".55" stop-color="#4a1d7a"/><stop offset="1" stop-color="#d1386b"/>
 </linearGradient>
 <filter id="blur" x="-100%" y="-100%" width="300%" height="300%"><feGaussianBlur stdDeviation="60"/></filter>
 <filter id="sh" x="-20%" y="-50%" width="140%" height="200%"><feDropShadow dx="0" dy="12" stdDeviation="18" flood-color="#000" flood-opacity=".35"/></filter>
</defs>
<rect width="{W}" height="{H}" fill="url(#bg)"/>''')
    # floating glow blobs
    for i, (cx, cy, r, col) in enumerate([(250, 400, 260, "#ff8a5b"), (850, 1100, 320, "#6c5cff"), (400, 1650, 280, "#ff4fa0")]):
        x = cx + 60 * math.sin(t * 0.8 + i * 2)
        y = cy + 80 * math.cos(t * 0.6 + i)
        g.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{col}" opacity=".45" filter="url(#blur)"/>')

    g.append(f'<g opacity="{fade_in * fade_out:.3f}">')

    # scene 1+2: title and list (exits around 6.3s)
    exit_p = ease(prog(t, 6.2, 0.5))
    p = ease(prog(t, 0.2, 0.8))
    ty = 560 + (1 - p) * 120 - exit_p * 200
    g.append(f'<g opacity="{p * (1 - exit_p):.3f}" font-family="Inter" text-anchor="middle" fill="#fff">'
             f'<text x="540" y="{ty:.1f}" font-size="58" font-weight="500" letter-spacing="8" opacity=".75">EXEMPLO</text>'
             f'<text x="540" y="{ty + 130:.1f}" font-size="124" font-weight="800">Seu vídeo</text>'
             f'<text x="540" y="{ty + 260:.1f}" font-size="124" font-weight="800" fill="#ffd166">aqui</text></g>')
    for i, label in enumerate(items):
        s = 1.6 + i * 0.9
        q = ease(prog(t, s, 0.6))
        if q <= 0: continue
        y = 1020 + i * 190
        x = 140 + (1 - q) * 300 - exit_p * 900
        op = q * (1 - exit_p)
        ck = ease(prog(t, s + 0.3, 0.4))           # checkmark draws in
        L = 60
        g.append(f'<g opacity="{op:.3f}" transform="translate({x:.1f} {y})" filter="url(#sh)">'
                 f'<rect width="800" height="150" rx="40" fill="#ffffff" fill-opacity=".14" stroke="#fff" stroke-opacity=".35" stroke-width="2"/>'
                 f'<circle cx="85" cy="75" r="42" fill="#ffd166"/>'
                 f'<path d="M64 76 L80 92 L108 60" fill="none" stroke="#2a1458" stroke-width="10" stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="{L}" stroke-dashoffset="{L * (1 - ck):.1f}"/>'
                 f'<text x="160" y="96" font-family="Inter" font-size="58" font-weight="600" fill="#fff">{label}</text></g>')

    # scene 3: call to action
    c = prog(t, 6.6, 0.7)
    if c > 0:
        sc = back(c) * (1 + 0.03 * math.sin((t - 7.3) * 5) * (t > 7.3))
        g.append(f'<g opacity="{ease(c):.3f}" transform="translate(540 900) scale({sc:.4f})" font-family="Inter" text-anchor="middle" fill="#fff">'
                 f'<text y="-40" font-size="112" font-weight="800">Vamos criar</text>'
                 f'<text y="90" font-size="112" font-weight="800" fill="#ffd166">o seu?</text></g>')
        u = ease(prog(t, 7.4, 0.6))
        g.append(f'<g opacity="{u:.3f}" font-family="Inter" text-anchor="middle">'
                 f'<rect x="{540 - 260 * u:.1f}" y="1130" width="{520 * u:.1f}" height="110" rx="55" fill="#fff"/>'
                 f'<text x="540" y="1203" font-size="48" font-weight="700" fill="#4a1d7a">Me diga a ideia</text></g>')

    # progress bar at the bottom
    g.append(f'<rect x="90" y="1780" width="900" height="8" rx="4" fill="#fff" fill-opacity=".2"/>'
             f'<rect x="90" y="1780" width="{900 * t / DUR:.1f}" height="8" rx="4" fill="#fff" fill-opacity=".8"/>')
    g.append('</g></svg>')
    open(os.path.join(out, f"f{f:04d}.svg"), "w").write("".join(g))
