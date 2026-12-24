#!/usr/bin/env python3
"""ESMAIRO 80s ad v3 — alive motion: pan + handheld sway + rotation, steam on cups,
light flicker, floating dust. NO zoom in/out."""
import os, subprocess, math, wave, random
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import arabic_reshaper
from bidi.algorithm import get_display
from mutagen.mp3 import MP3

FF = "/usr/local/lib/python3.11/dist-packages/imageio_ffmpeg/binaries/ffmpeg-linux-x86_64-v9.0.2"
W, H, FPS, SEG = 1080, 1920, 30, 10
PW, PH = 1458, 2592        # panning canvas (1.35x) -> faster travel
INSET = 24                 # keeps rotate's black corners out of frame
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

SCENES = [
    ("assets/scenes/scene1_opening.png", "به ESMAIRO خوش اومدید"),
    ("assets/scenes/scene2_barista.png", "قهوه تخصصی، لاته‌آرت باریستا"),
    ("assets/scenes/scene3_shop.png", "فضای شیک و دنج قهوه‌فروشی"),
    ("assets/scenes/scene4_drinks.png", "قهوه، هات چاکلت، چایی و دمنوش"),
    ("assets/scenes/scene5_treats.png", "بستنی، شیک و دسرهای خوشمزه"),
    ("assets/scenes/scene6_laptop.png", "با لپ‌تاپت بیا، راحت کار کن"),
    ("assets/scenes/scene7_beans.png", "دانه‌های تازه و باکیفیت"),
    ("assets/scenes/scene8_final.png", "حس خوب هر روز — ESMAIRO"),
]
NARR = ["part1.mp3", "part2_new.mp3", "part3_new.mp3", "part4.mp3", "part5.mp3"]
# steam anchors: cup rim in bg-space of scene1 / scene8
STEAM_CFG = {1: (565, 745), 8: (577, 740)}

def sh(cmd):
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stderr[-3000:])
        raise SystemExit(f"FAILED: {cmd[:150]}")
    return r.stdout

def reshape(t):
    return get_display(arabic_reshaper.reshape(t))

def prep_frames():
    os.makedirs("temp/frames", exist_ok=True)
    logo_font = ImageFont.truetype(FONT, 76)
    sub_font = ImageFont.truetype(FONT, 30)
    cap_font = ImageFont.truetype(FONT, 52)
    for i, (path, cap) in enumerate(SCENES, 1):
        im = Image.open(path).convert("RGB")
        sw, sh_ = im.size
        if sw / sh_ > W / H:
            nw = int(sh_ * W / H); x0 = (sw - nw) // 2
            im = im.crop((x0, 0, x0 + nw, sh_))
        else:
            nh = int(sw * H / W); y0 = (sh_ - nh) // 2
            im = im.crop((0, y0, sw, y0 + nh))
        im = im.resize((W, H), Image.LANCZOS)
        im.save(f"temp/frames/bg{i}.jpg", quality=95)
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        if i == 5:
            # cinematic bottom fade — conceals stock-photo badge/watermark
            ys = np.arange(H, dtype=np.float64)
            a = np.zeros(H)
            m = (ys >= 1080) & (ys < 1240)
            a[m] = (ys[m] - 1080) / 160 * 0.82
            m = (ys >= 1240) & (ys < 1450)
            a[m] = 0.82 + (ys[m] - 1240) / 210 * 0.10
            m = ys >= 1450
            a[m] = 0.92 + (ys[m] - 1450) / 470 * 0.04
            mask = Image.fromarray((a[:, None] * np.ones((1, W)) * 255).astype(np.uint8), "L")
            fade = Image.new("RGBA", (W, H), (6, 4, 3, 255))
            fade.putalpha(mask)
            ov = fade
        d = ImageDraw.Draw(ov)
        t = "ESMAIRO"
        bb = d.textbbox((0, 0), t, font=logo_font)
        lw, lh = bb[2] - bb[0], bb[3] - bb[1]
        lx, ly = (W - lw) // 2, 140
        d.text((lx + 3, ly + 4), t, font=logo_font, fill=(40, 28, 8, 200))
        d.text((lx, ly), t, font=logo_font, fill=(232, 196, 92, 255))
        st = "COFFEE & BOUTIQUE"
        bb2 = d.textbbox((0, 0), st, font=sub_font)
        sw2 = bb2[2] - bb2[0]
        d.text(((W - sw2) // 2, ly + lh + 95), st, font=sub_font, fill=(240, 224, 170, 230))
        d.line([(W // 2 - 150, ly + lh + 70), (W // 2 + 150, ly + lh + 70)], fill=(212, 175, 55, 220), width=3)
        ct = reshape(cap)
        bb3 = d.textbbox((0, 0), ct, font=cap_font)
        cw, ch = bb3[2] - bb3[0], bb3[3] - bb3[1]
        pad_x, pad_y = 46, 26
        pw, ph = cw + 2 * pad_x, ch + 2 * pad_y
        px, py = (W - pw) // 2, H - 240
        d.rounded_rectangle([px, py, px + pw, py + ph], radius=ph // 2,
                            fill=(12, 9, 6, 190), outline=(212, 175, 55, 235), width=3)
        d.text((px + pad_x - bb3[0], py + pad_y - bb3[1]), ct, font=cap_font, fill=(255, 250, 240, 255))
        ov.save(f"temp/frames/ov{i}.png")
        print(f"frame {i} ok")

def pan_expr(i):
    """Constant-speed pan + handheld micro-wobble, alternating directions, NO zoom."""
    k = (i - 1) % 4
    tw, th = PW - W - 2 * INSET, PH - H - 2 * INSET      # 330, 624
    wx = "+7*sin(2*PI*t/4.3)+4*sin(2*PI*t/1.9+1)"
    wy = "+6*sin(2*PI*t/5.1+2)+3*sin(2*PI*t/2.2)"
    cx, cy = INSET + tw // 2, INSET + th // 2
    if k == 0:   x, y = f"{INSET}+{tw}*t/{SEG}{wx}", f"{cy}{wy}"
    elif k == 1: x, y = f"{cx}{wx}", f"{INSET}+{th}*t/{SEG}{wy}"
    elif k == 2: x, y = f"{INSET}+{tw}*(1-t/{SEG}){wx}", f"{cy}{wy}"
    else:        x, y = f"{cx}{wx}", f"{INSET}+{th}*(1-t/{SEG}){wy}"
    xe = f"min(max({x},{INSET}),{PW - W - INSET})"
    ye = f"min(max({y},{INSET}),{PH - H - INSET})"
    return f"x='{xe}':y='{ye}'"

def make_steam():
    """White rising steam locked to the cup's pan path (screen-blended in segs)."""
    os.makedirs("temp/steamf", exist_ok=True)
    tw, th = PW - W - 2 * INSET, PH - H - 2 * INSET
    for i, (ax, ay) in STEAM_CFG.items():
        k = (i - 1) % 4
        cax, cay = ax * PW / W, ay * PH / H
        for f in range(SEG * FPS):
            t = f / FPS
            if k == 0:
                cropx, cropy = INSET + tw * t / SEG, INSET + th // 2
            else:  # k == 3
                cropx, cropy = INSET + tw // 2, INSET + th * (1 - t / SEG)
            sx, sy = cax - cropx, cay - cropy
            im = Image.new("RGB", (W, H), (0, 0, 0))
            d = ImageDraw.Draw(im, "RGBA")
            for j in range(16):
                ph = ((t * 0.20) + j / 16) % 1.0
                yb = sy - ph * 540
                if yb < -90:
                    continue
                xb = sx + 36 * math.sin(ph * 5.0 + j * 1.7 + t * 0.7) * (0.35 + 0.65 * ph)
                r = 22 + 70 * ph
                a = int(78 * (1 - ph) ** 1.3 * (0.55 + 0.45 * math.sin(j * 2.1 + t * 2.0)))
                if a <= 2:
                    continue
                d.ellipse([xb - r * 0.75, yb - r, xb + r * 0.75, yb + r], fill=(255, 247, 236, a))
            im = im.filter(ImageFilter.GaussianBlur(9))
            im.save(f"temp/steamf/s{i}_{f:03d}.png")
        sh(f'{FF} -y -framerate {FPS} -i temp/steamf/s{i}_%03d.png -c:v libx264 '
           f'-preset medium -crf 12 -pix_fmt yuv420p temp/steam{i}.mp4')
        print(f"steam {i} ok")

def make_segments():
    for i in range(1, 9):
        xy = pan_expr(i)
        base = (f'{FF} -y -loop 1 -framerate {FPS} -t {SEG} -i temp/frames/bg{i}.jpg '
                f'-loop 1 -framerate {FPS} -t {SEG} -i temp/frames/ov{i}.png')
        chain = (f'[0:v]scale={PW}:{PH}:flags=lanczos,'
                 f"rotate=a='0.005*sin(2*PI*t/5.3)+0.0035*sin(2*PI*t/2.3+1.7)':c=black,"
                 f'crop={W}:{H}:{xy},format=yuv420p[bg];[bg][1:v]overlay=0:0[vo]')
        if i in STEAM_CFG:
            base += f' -i temp/steam{i}.mp4'
            chain += (';[vo]format=gbrp[v0];[2:v]format=gbrp[st];'
                      '[v0][st]blend=all_mode=screen:shortest=1,format=yuv420p[v]')
        else:
            chain += ';[vo]format=yuv420p[v]'
        sh(f'{base} -filter_complex "{chain}" -map "[v]" '
           f'-c:v libx264 -preset medium -crf 18 -r {FPS} -t {SEG} -movflags +faststart temp/seg{i}.mp4')
        print(f"seg {i} ok")

def concat_video():
    with open("temp/concat.txt", "w") as f:
        for i in range(1, 9):
            f.write(f"file 'seg{i}.mp4'\n")
    sh(f'{FF} -y -f concat -safe 0 -i temp/concat.txt -c copy temp/video_only.mp4')
    print("concat ok")

def make_particles():
    """10s seamless loop of soft warm dust drifting up (screen-blended later)."""
    w, h, fps, n = 540, 960, 30, 300
    rng = random.Random(7)
    ps = [dict(x=rng.uniform(0, w), y=rng.uniform(0, h), r=rng.uniform(1.6, 5.5),
               vy=rng.uniform(9, 24), sway=rng.uniform(5, 18), per=rng.uniform(2.5, 5.5),
               ph=rng.uniform(0, 6.28), a=rng.uniform(30, 95),
               col=rng.choice([(255, 240, 215), (255, 226, 168), (255, 255, 255)]),
               fl=rng.uniform(0.4, 1.5)) for _ in range(36)]
    os.makedirs("temp/ppart", exist_ok=True)
    for f in range(n):
        t = f / fps
        im = Image.new("RGB", (w, h), (0, 0, 0))
        d = ImageDraw.Draw(im, "RGBA")
        for p in ps:
            y = (p["y"] - p["vy"] * t) % (h + 40) - 20
            x = p["x"] + p["sway"] * math.sin(2 * math.pi * t / p["per"] + p["ph"])
            a = int(p["a"] * (0.7 + 0.3 * math.sin(2 * math.pi * p["fl"] * t + p["ph"])))
            r = p["r"]
            d.ellipse([x - r, y - r, x + r, y + r], fill=p["col"] + (a,))
        im = im.filter(ImageFilter.GaussianBlur(1.5))
        im.save(f"temp/ppart/p{f:03d}.png")
    sh(f'{FF} -y -framerate {FPS} -i temp/ppart/p%03d.png -c:v libx264 -preset medium '
       f'-crf 12 -pix_fmt yuv420p temp/particles.mp4')
    print("particles ok")

def make_lightwobble():
    """Subtle global light flicker (screen-blended at the end)."""
    os.makedirs("temp/wob", exist_ok=True)
    for f in range(SEG * FPS):
        t = f / FPS
        g = int(max(0, min(16, 7 + 4 * math.sin(2 * math.pi * t / 4.1)
                           + 2.5 * math.sin(2 * math.pi * t / 1.7 + 1.2))))
        Image.new("RGB", (64, 64), (g, g, g)).save(f"temp/wob/w{f:03d}.png")
    sh(f'{FF} -y -framerate {FPS} -i temp/wob/w%03d.png -c:v libx264 -preset medium '
       f'-crf 12 -pix_fmt yuv420p temp/wobble.mp4')
    print("wobble ok")

def make_narration():
    with open("temp/acat.txt", "w") as f:
        for p in NARR:
            f.write(f"file '../assets/audio/{p}'\n")
    sh(f'{FF} -y -f concat -safe 0 -i temp/acat.txt -c copy temp/narr_raw.mp3')
    total = sum(MP3(f"assets/audio/{p}").info.length for p in NARR)
    tempo = total / 80.0
    sh(f'{FF} -y -i temp/narr_raw.mp3 -filter:a "atempo={tempo:.6f}" -t 80 temp/narr.mp3')
    print(f"narration ok (total {total:.1f}s atempo={tempo:.4f})")

def make_music():
    sr, dur = 44100, 80
    n = sr * dur
    t = np.arange(n) / sr
    out = np.zeros(n)
    chords = [[220.00, 261.63, 329.63], [174.61, 220.00, 261.63],
              [261.63, 329.63, 392.00], [196.00, 246.94, 293.66]]
    roots = [110.00, 87.31, 130.81, 98.00]
    step = 4.0
    for ci in range(int(dur / step) + 1):
        s = int(ci * step * sr)
        e = min(s + int(step * sr), n)
        if s >= n: break
        seg_t = t[s:e] - ci * step
        L = e - s
        env = np.ones(L)
        a, r = int(0.5 * sr), int(0.8 * sr)
        if a > 0 and L > a + r:
            env[:a] = np.linspace(0, 1, a) ** 1.5
            env[-r:] = np.linspace(1, 0, r) ** 1.5
        pad = np.zeros(L)
        for f in chords[ci % 4]:
            pad += np.sin(2 * np.pi * f * seg_t)
            pad += np.sin(2 * np.pi * f * 2 * seg_t) * 0.18
        pad /= 3.0
        bass = np.sin(2 * np.pi * roots[ci % 4] * seg_t) * 0.55
        arp = np.zeros(L)
        tones = chords[ci % 4]
        k = 0
        while k * 0.25 < step:
            ns = int(k * 0.25 * sr)
            ne = min(ns + int(0.25 * sr), L)
            if ns >= L: break
            nt = np.arange(ne - ns) / sr
            f = tones[k % 3] * 2
            dec = np.exp(-nt * 9.0)
            arp[ns:ne] += (np.sin(2 * np.pi * f * nt) + 0.35 * np.sin(4 * np.pi * f * nt)) * dec * 0.22
            k += 1
        out[s:e] += (pad * 0.42 + bass * 0.35 + arp * 0.5) * env
    out *= (1.0 + 0.05 * np.sin(2 * np.pi * 0.35 * t))
    peak = np.max(np.abs(out)) or 1.0
    out = out / peak * 0.85
    with wave.open("temp/music.wav", "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((out * 32767).astype(np.int16).tobytes())
    print("music ok")

def mix_and_fx():
    sh(f'{FF} -y -i temp/narr.mp3 -i temp/music.wav -filter_complex '
       f'"[0:a]aresample=44100,volume=1.0[n];[1:a]volume=0.24[m];'
       f'[n][m]amix=inputs=2:duration=first:dropout_transition=0,alimiter=limit=0.95[a]" '
       f'-map "[a]" -c:a aac -b:a 192k -t 80 temp/mix.m4a')
    # floating dust + light flicker over the whole video
    sh(f'{FF} -y -i temp/video_only.mp4 -stream_loop 7 -i temp/particles.mp4 '
       f'-stream_loop 7 -i temp/wobble.mp4 -filter_complex '
       f'"[1:v]scale={W}:{H}:flags=bilinear,format=gbrp[p];'
       f'[2:v]scale={W}:{H}:flags=bilinear,format=gbrp[w];'
       f'[0:v]format=gbrp[b];[b][p]blend=all_mode=screen:shortest=0[bp];'
       f'[bp][w]blend=all_mode=screen:shortest=0,format=yuv420p[v]" '
       f'-map "[v]" -c:v libx264 -preset medium -crf 18 -r {FPS} -t 80 temp/video_fx.mp4')
    os.makedirs("output", exist_ok=True)
    sh(f'{FF} -y -i temp/video_fx.mp4 -i temp/mix.m4a -c:v copy -c:a aac -b:a 192k '
       f'-t 80 -movflags +faststart output/ESMAIRO_80s_Ad.mp4')
    print("final ok")

if __name__ == "__main__":
    os.makedirs("temp", exist_ok=True)
    prep_frames()
    make_steam()
    make_segments()
    concat_video()
    make_particles()
    make_lightwobble()
    make_narration()
    make_music()
    mix_and_fx()
    print("DONE")
