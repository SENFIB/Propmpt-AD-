#!/usr/bin/env python3
"""ESMAIRO 80s 3D animated ad builder — 1080x1920 @30fps, 8 scenes x 10s."""
import os, subprocess, math, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import arabic_reshaper
from bidi.algorithm import get_display
from mutagen.mp3 import MP3

FF = "/usr/local/lib/python3.11/dist-packages/imageio_ffmpeg/binaries/ffmpeg-linux-x86_64-v9.0.2"
W, H, FPS, SEG = 1080, 1920, 30, 10
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

SCENES = [
    ("assets/scenes/scene1_opening.png", "به ESMAIRO خوش اومدید"),
    ("assets/scenes/scene2_barista.png", "قهوه تخصصی، لاته‌آرت باریستا"),
    ("assets/scenes/scene3_shop.png", "فضای شیک و دنج قهوه‌فروشی"),
    ("assets/scenes/scene4_drinks.png", "منوی کامل نوشیدنی‌های گرم و خنک"),
    ("assets/scenes/scene5_boutique.png", "بوتیک و فروشگاه سبک زندگی"),
    ("assets/scenes/scene6_laptop.png", "با لپ‌تاپت بیا، راحت کار کن"),
    ("assets/scenes/scene7_beans.png", "دانه‌های تازه و باکیفیت"),
    ("assets/scenes/scene8_final.png", "حس خوب هر روز — ESMAIRO"),
]

def sh(cmd):
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stderr[-3000:])
        raise SystemExit(f"FAILED: {cmd[:120]}")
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
        # center-crop to 9:16 then resize
        tw, th = W, H
        sw, sh_ = im.size
        if sw / sh_ > tw / th:
            nw = int(sh_ * tw / th); x0 = (sw - nw) // 2
            im = im.crop((x0, 0, x0 + nw, sh_))
        else:
            nh = int(sw * th / tw); y0 = (sh_ - nh) // 2
            im = im.crop((0, y0, sw, y0 + nh))
        im = im.resize((tw, th), Image.LANCZOS)
        ov = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)
        # logo top
        t = "ESMAIRO"
        bb = d.textbbox((0, 0), t, font=logo_font)
        lw, lh = bb[2] - bb[0], bb[3] - bb[1]
        lx, ly = (tw - lw) // 2, 140
        d.text((lx + 3, ly + 4), t, font=logo_font, fill=(40, 28, 8, 200))     # shadow
        d.text((lx, ly), t, font=logo_font, fill=(232, 196, 92, 255))          # gold
        st = "COFFEE & BOUTIQUE"
        bb2 = d.textbbox((0, 0), st, font=sub_font)
        sw2 = bb2[2] - bb2[0]
        d.text(((tw - sw2) // 2, ly + lh + 95), st, font=sub_font, fill=(240, 224, 170, 230))
        # gold divider under logo
        d.line([(tw // 2 - 150, ly + lh + 70), (tw // 2 + 150, ly + lh + 70)], fill=(212, 175, 55, 220), width=3)
        # caption pill bottom
        ct = reshape(cap)
        bb3 = d.textbbox((0, 0), ct, font=cap_font)
        cw, ch = bb3[2] - bb3[0], bb3[3] - bb3[1]
        pad_x, pad_y = 46, 26
        pw, ph = cw + 2 * pad_x, ch + 2 * pad_y
        px, py = (tw - pw) // 2, H - 240
        d.rounded_rectangle([px, py, px + pw, py + ph], radius=ph // 2, fill=(12, 9, 6, 190), outline=(212, 175, 55, 235), width=3)
        d.text((px + pad_x - bb3[0], py + pad_y - bb3[1]), ct, font=cap_font, fill=(255, 250, 240, 255))
        out = Image.alpha_composite(im.convert("RGBA"), ov).convert("RGB")
        out.save(f"temp/frames/scene{i}.jpg", quality=95)
        print(f"frame {i} ok")

def make_segments():
    for i in range(1, 9):
        sh(f'{FF} -y -i temp/frames/scene{i}.jpg -vf '
           f'"zoompan=z=\'min(zoom+0.0005,1.15)\':d={SEG*FPS}:x=\'iw/2-(iw/zoom/2)\':'
           f'y=\'ih/2-(ih/zoom/2)\':s={W}x{H}:fps={FPS},format=yuv420p" '
           f'-c:v libx264 -preset medium -crf 18 -r {FPS} -t {SEG} -movflags +faststart temp/seg{i}.mp4')
        print(f"seg {i} ok")

def concat_video():
    with open("temp/concat.txt", "w") as f:
        for i in range(1, 9):
            f.write(f"file 'seg{i}.mp4'\n")
    sh(f'{FF} -y -f concat -safe 0 -i temp/concat.txt -c copy temp/video_only.mp4')
    print("concat ok")

def make_narration():
    with open("temp/acat.txt", "w") as f:
        for i in range(1, 6):
            f.write(f"file '../assets/audio/part{i}.mp3'\n")
    sh(f'{FF} -y -f concat -safe 0 -i temp/acat.txt -c copy temp/narr_raw.mp3')
    total = sum(MP3(f"assets/audio/part{i}.mp3").info.length for i in range(1, 6))
    tempo = total / 80.0
    sh(f'{FF} -y -i temp/narr_raw.mp3 -filter:a "atempo={tempo:.6f}" -t 80 temp/narr.mp3')
    print(f"narration ok (total {total:.1f}s atempo={tempo:.4f})")

def make_music():
    sr, dur = 44100, 80
    n = sr * dur
    t = np.arange(n) / sr
    out = np.zeros(n)
    # warm Am - F - C - G progression, 4s per chord
    chords = [
        [220.00, 261.63, 329.63],   # Am
        [174.61, 220.00, 261.63],   # F
        [261.63, 329.63, 392.00],   # C
        [196.00, 246.94, 293.66],   # G
    ]
    roots = [110.00, 87.31, 130.81, 98.00]
    step = 4.0
    for ci in range(int(dur / step) + 1):
        s = int(ci * step * sr)
        e = min(s + int(step * sr), n)
        if s >= n: break
        seg_t = t[s:e] - ci * step
        L = e - s
        env = np.ones(L)
        a = int(0.5 * sr); r = int(0.8 * sr)
        if a > 0 and L > a + r:
            env[:a] = np.linspace(0, 1, a) ** 1.5
            env[-r:] = np.linspace(1, 0, r) ** 1.5
        # pad: chord tones with a soft 2nd harmonic
        pad = np.zeros(L)
        for f in chords[ci % 4]:
            pad += np.sin(2 * np.pi * f * seg_t) * 1.0
            pad += np.sin(2 * np.pi * f * 2 * seg_t) * 0.18
        pad /= 3.0
        # bass root
        bass = np.sin(2 * np.pi * roots[ci % 4] * seg_t) * 0.55
        # gentle eighth-note arpeggio (120 bpm)
        arp = np.zeros(L)
        note_len = 0.25
        tones = chords[ci % 4]
        k = 0
        while k * note_len < step:
            ns = int(k * note_len * sr)
            ne = min(ns + int(note_len * sr), L)
            if ns >= L: break
            nt = np.arange(ne - ns) / sr
            f = tones[k % 3] * 2
            dec = np.exp(-nt * 9.0)
            v = (np.sin(2 * np.pi * f * nt) + 0.35 * np.sin(4 * np.pi * f * nt)) * dec * 0.22
            arp[ns:ne] += v
            k += 1
        out[s:e] += (pad * 0.42 + bass * 0.35 + arp * 0.5) * env
    # tiny high sparkle: slow tremolo shimmer
    out *= (1.0 + 0.05 * np.sin(2 * np.pi * 0.35 * t))
    peak = np.max(np.abs(out)) or 1.0
    out = out / peak * 0.85
    data = (out * 32767).astype(np.int16)
    with wave.open("temp/music.wav", "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes(data.tobytes())
    print("music ok")

def mix_and_mux():
    sh(f'{FF} -y -i temp/narr.mp3 -i temp/music.wav -filter_complex '
       f'"[0:a]aresample=44100,volume=1.0[n];[1:a]volume=0.24[m];'
       f'[n][m]amix=inputs=2:duration=first:dropout_transition=0,alimiter=limit=0.95[a]" '
       f'-map "[a]" -c:a aac -b:a 192k -t 80 temp/mix.m4a')
    os.makedirs("output", exist_ok=True)
    sh(f'{FF} -y -i temp/video_only.mp4 -i temp/mix.m4a -c:v copy -c:a aac -b:a 192k '
       f'-t 80 -movflags +faststart output/ESMAIRO_80s_Ad.mp4')
    print("final ok")

if __name__ == "__main__":
    os.makedirs("temp", exist_ok=True)
    prep_frames()
    make_segments()
    concat_video()
    make_narration()
    make_music()
    mix_and_mux()
    print("DONE")
