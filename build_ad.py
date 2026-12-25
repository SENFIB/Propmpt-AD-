#!/usr/bin/env python3
"""ESMAIRO 80s ad v4 — SUBJECT motion (floating beans, coffee ripple, steam),
smooth pan only (no zoom, no camera shake). Hijab scenes in place."""
import os, subprocess, math, wave, random
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import arabic_reshaper
from bidi.algorithm import get_display
from mutagen.mp3 import MP3

FF = "/usr/local/lib/python3.11/dist-packages/imageio_ffmpeg/binaries/ffmpeg-linux-x86_64-v9.0.2"
W, H, FPS, SEG = 1080, 1920, 30, 10
PW, PH = 1458, 2592        # panning canvas (1.35x)
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

SCENES = [
    ("assets/scenes/scene1_opening.png", "به ESMAIRO خوش اومدید"),
    ("assets/scenes/scene2_barista.png", "قهوه تخصصی با لاته‌آرت"),
    ("assets/scenes/scene3_shop.png", "فضای شیک و دنج قهوه‌فروشی"),
    ("assets/scenes/scene4_drinks.png", "قهوه، هات چاکلت، چایی و دمنوش"),
    ("assets/scenes/scene5_treats.png", "بستنی، شیک و دسرهای خوشمزه"),
    ("assets/scenes/scene6_laptop.png", "با لپ‌تاپت بیا، راحت کار کن"),
    ("assets/scenes/scene7_beans.png", "دانه‌های تازه و باکیفیت"),
    ("assets/scenes/scene8_final.png", "حس خوب هر روز — ESMAIRO"),
]
NARR = ["part1.mp3", "part2_new.mp3", "part3_new.mp3", "part4.mp3", "part5.mp3"]
STEAM_CFG = {1: (565, 745), 2: (632, 1305), 3: (616, 1460), 8: (577, 740)}   # cup rim anchors (bg-space)
RIPPLE_SCENES = (1, 8)                        # coffee-surface shimmer
BEAN_SCENES = (1, 3, 7, 8)                   # floating bean sprites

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
    for f in os.listdir("temp/frames"):
        if f.startswith("act"):
            os.remove(f"temp/frames/{f}")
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
    """Smooth constant-speed pan, alternating directions. No zoom, no shake."""
    k = (i - 1) % 4
    tw, th = PW - W, PH - H                      # 378, 672
    if k == 0:   return f"x='{tw}*t/{SEG}':y='{th//2}'"
    if k == 1:   return f"x='{tw//2}':y='{th}*t/{SEG}'"
    if k == 2:   return f"x='{tw}*(1-t/{SEG})':y='{th//2}'"
    return f"x='{tw//2}':y='{th}*(1-t/{SEG})'"

def detect_coffee(path):
    """Locate the dark coffee surface inside the gold rim (vision-free)."""
    a = np.asarray(Image.open(path).convert("RGB")).astype(int)
    R, G, B = a[:, :, 0], a[:, :, 1], a[:, :, 2]
    gold = (R > 185) & (G > 115) & (B < 115) & (R - B > 70)
    gold[:600] = False; gold[960:] = False
    gold[:, :280] = False; gold[:, 840:] = False
    rows = gold.sum(axis=1)
    if rows.max() < 60:
        return None
    band = np.nonzero(rows > 0.45 * rows.max())[0]
    ytop = int(band.min())
    cols = gold[band.min():band.max() + 1].sum(axis=0)
    gx = np.nonzero(cols > 0)[0]
    gx0, gx1 = int(gx.min()), int(gx.max())
    if gx1 - gx0 < 120:
        return None
    # dark coffee inside the opening
    luma = a.mean(axis=2)
    dark = luma < 85
    box = np.zeros_like(dark)
    box[ytop + 10:ytop + int((gx1 - gx0) * 0.5) + 20, gx0 + 14:gx1 - 14] = True
    sel = dark & box
    ys, xs = np.nonzero(sel)
    if len(xs) < 600:
        return None
    x0, x1 = int(np.percentile(xs, 3)), int(np.percentile(xs, 97))
    y0, y1 = int(np.percentile(ys, 5)), int(np.percentile(ys, 95))
    if x1 - x0 < 70 or y1 - y0 < 30:
        return None
    return x0, x1, y0, y1

def make_ripple():
    """Liquid shimmer on the coffee surface (baked into bg sequence)."""
    for i in RIPPLE_SCENES:
        box = detect_coffee(f"temp/frames/bg{i}.jpg")
        if not box:
            print(f"ripple {i}: skipped")
            continue
        x0, x1, y0, y1 = box
        base = np.asarray(Image.open(f"temp/frames/bg{i}.jpg").convert("RGB")).astype(np.float32)
        hh, ww = y1 - y0, x1 - x0
        edge = np.clip(np.minimum(np.arange(ww), ww - 1 - np.arange(ww)) / 8.0, 0, 1)[None, :, None]
        for f in range(SEG * FPS):
            t = f / FPS
            reg = base[y0:y1, x0:x1]
            out = reg.copy()
            for r in range(hh):
                env = math.sin(math.pi * (r + 0.5) / hh) ** 0.7
                if env < 0.05:
                    continue
                shift = 2.6 * env * math.sin(2 * math.pi * (r / 7.5) + t * 2 * math.pi * 1.15)
                if abs(shift) < 0.12:
                    continue
                xs = np.clip(np.arange(ww) + shift, 0, ww - 1)
                for c in range(3):
                    out[r, :, c] = np.interp(xs, np.arange(ww), reg[r, :, c])
            out = reg * (1 - edge) + out * edge
            frame = base.copy()
            frame[y0:y1, x0:x1] = out
            Image.fromarray(frame.astype(np.uint8)).save(
                f"temp/frames/seq{i}_{f:03d}.jpg", quality=95)
        print(f"ripple {i} ok box={box}")

def make_steam():
    """Rising white steam locked to the cup's pan path."""
    os.makedirs("temp/steamf", exist_ok=True)
    tw, th = PW - W, PH - H
    for i, (ax, ay) in STEAM_CFG.items():
        k = (i - 1) % 4
        cax, cay = ax * PW / W, ay * PH / H
        for f in range(SEG * FPS):
            t = f / FPS
            if k == 0:
                cropx, cropy = tw * t / SEG, th // 2
            elif k == 1:
                cropx, cropy = tw // 2, th * t / SEG
            elif k == 2:
                cropx, cropy = tw * (1 - t / SEG), th // 2
            else:
                cropx, cropy = tw // 2, th * (1 - t / SEG)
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

def make_beans():
    """Floating roasted-bean sprites drifting and rotating — real object motion."""
    os.makedirs("temp/beansf", exist_ok=True)
    rng = random.Random(21)
    beans = [dict(x=rng.uniform(0, W), y=rng.uniform(0, H),
                  vx=rng.uniform(12, 40) * (1 if rng.random() < 0.7 else -1),
                  vy=rng.uniform(-28, -8), L=rng.uniform(30, 64),
                  rot=rng.uniform(0, 360), vr=rng.uniform(-75, 75))
             for _ in range(7)]
    for f in range(SEG * FPS):
        t = f / FPS
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        for b in beans:
            x = (b["x"] + b["vx"] * t) % (W + 200) - 100
            y = (b["y"] + b["vy"] * t) % (H + 200) - 100
            L = int(b["L"]); S = int(L * 1.6)
            sp = Image.new("RGBA", (2 * S, S), (0, 0, 0, 0))
            d = ImageDraw.Draw(sp)
            d.ellipse([0.5 * S, 0.20 * S, 1.5 * S, 0.80 * S], fill=(74, 44, 24, 255))
            d.ellipse([0.62 * S, 0.28 * S, 1.38 * S, 0.64 * S], fill=(97, 61, 33, 255))
            d.line([0.78 * S, 0.50 * S, 1.22 * S, 0.50 * S],
                   fill=(44, 25, 13, 255), width=max(2, int(L * 0.08)))
            d.ellipse([0.82 * S, 0.32 * S, 1.06 * S, 0.44 * S], fill=(142, 100, 60, 255))
            sp = sp.rotate(b["rot"] + b["vr"] * t, resample=Image.BICUBIC)
            im.alpha_composite(sp, (int(x - S), int(y - S // 2)))
        im.save(f"temp/beansf/b{f:03d}.png")
    print("beans ok")

def _prep_variant(path):
    im = Image.open(path).convert("RGB")
    sw, sh_ = im.size
    if sw / sh_ > W / H:
        nw = int(sh_ * W / H); x0 = (sw - nw) // 2
        im = im.crop((x0, 0, x0 + nw, sh_))
    else:
        nh = int(sw * H / W); y0 = (sh_ - nh) // 2
        im = im.crop((0, y0, sw, y0 + nh))
    return np.asarray(im.resize((W, H), Image.LANCZOS)).astype(np.float32)

def _global_shift(ref, img):
    a, b = ref.mean(axis=2), img.mean(axis=2)
    A, B = np.fft.rfft2(a), np.fft.rfft2(b)
    R = A * np.conj(B); R /= (np.abs(R) + 1e-9)
    r = np.fft.irfft2(R, s=a.shape)
    dy, dx = np.unravel_index(np.argmax(r), r.shape)
    if dy > a.shape[0] // 2: dy -= a.shape[0]
    if dx > a.shape[1] // 2: dx -= a.shape[1]
    return int(dx), int(dy)

def _match(base, var, box, search=90):
    """Placement offset (dx,dy) of base's box content inside var (phase correlation,
    DC-invariant — raw correlation is biased to the corner on bright images)."""
    x0, y0, x1, y1 = box
    tpl = base[y0:y1, x0:x1].mean(axis=2)
    ht, wt = tpl.shape
    sx0, sy0 = max(0, x0 - search), max(0, y0 - search)
    sx1, sy1 = min(W, x1 + search), min(H, y1 + search)
    reg = var[sy0:sy1, sx0:sx1].mean(axis=2)
    H2, W2 = reg.shape
    if H2 < ht or W2 < wt:
        return 0, 0
    pad = np.zeros((H2, W2), dtype=np.float64)
    pad[:ht, :wt] = tpl
    F = np.fft.rfft2(reg, s=(H2, W2))
    T = np.fft.rfft2(pad, s=(H2, W2))
    R = F * np.conj(T)
    R /= (np.abs(R) + 1e-9)
    corr = np.fft.irfft2(R, s=(H2, W2))
    valid = corr[:H2 - ht + 1, :W2 - wt + 1]
    iy, ix = np.unravel_index(np.argmax(valid), valid.shape)
    return int(ix + sx0 - x0), int(iy + sy0 - y0)

def _alpha_box(box, blur=18):
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).rounded_rectangle(box, radius=28, fill=255)
    return np.asarray(m.filter(ImageFilter.GaussianBlur(blur))).astype(np.float32) / 255.0

def _paste(dst, src, alpha):
    dst[:] = dst * (1.0 - alpha[..., None]) + src * alpha[..., None]

def _typing_k(t):
    ph = (t % 0.44) / 0.44
    if ph < 0.30:
        return ph / 0.30
    if ph < 0.50:
        return 1.0
    if ph < 0.80:
        return 1.0 - (ph - 0.50) / 0.30
    return 0.0

def _diff_alpha(a, b, box, blur=7, thr=16):
    """Feathered box mask limited to pixels that actually differ between a and b
    (so only the moving part — lids, hands — is ever replaced)."""
    d = np.abs(a - b).max(axis=2)
    m = (d > thr).astype(np.uint8) * 255
    m = np.asarray(Image.fromarray(m).filter(ImageFilter.GaussianBlur(blur))).astype(np.float32) / 255.0
    return _alpha_box(box, blur=14) * np.clip(m * 1.4, 0.0, 1.0)

def make_action_seq():
    """v8: REAL motion, zero opacity fades. Typing hands physically travel ~150px
    up and back in stepped frames; blinks swap only the differing lid pixels;
    pitcher rotates solid; head/hand sway translate."""
    A = "assets/scenes"
    cfgs = {
        2: dict(variants={"blink": f"{A}/v2_blink.png"},
                align_box=(330, 400, 740, 700),
                tilt_box=(190, 1010, 480, 1370),
                hand_box=(220, 1055, 500, 1250),
                eye_box=(420, 480, 640, 610), blinks=[1.9, 3.4, 5.2, 7.0, 8.8]),
        3: dict(variants={"blink": f"{A}/v3_blink.png"},
                align_box=(320, 500, 700, 880),
                head_box=(290, 360, 715, 1080),
                eye_box=(455, 565, 680, 685), blinks=[1.6, 3.3, 5.1, 7.2, 9.0]),
        6: dict(variants={"blink": f"{A}/v6_blink.png", "typing": f"{A}/v6_typing.png"},
                align_box=(310, 280, 620, 690),
                hands_box=(235, 1330, 810, 1690),
                eye_box=(345, 460, 565, 550), blinks=[1.4, 3.0, 4.8, 6.6, 8.5]),
    }
    for i, cfg in cfgs.items():
        for f in os.listdir("temp/frames"):
            if f.startswith(f"act{i}_"):
                os.remove(f"temp/frames/{f}")
        base = np.asarray(Image.open(f"temp/frames/bg{i}.jpg").convert("RGB")).astype(np.float32)
        vars_ = {}
        typing_off = None
        for k, p in cfg["variants"].items():
            if not os.path.exists(p):
                continue
            v = _prep_variant(p)
            dx, dy = _global_shift(base, v)
            v = np.roll(v, (dy, dx), axis=(0, 1))
            if k == "typing":
                vars_[k] = v                    # keep the natural lifted pose
                typing_off = (5, -95)           # fingertips hover ~95px above the keys
            else:
                rx, ry = _match(base, v, cfg["align_box"])
                if abs(rx) > 25 or abs(ry) > 25:
                    rx, ry = 0, 0               # unreliable lock — trust global alignment
                vars_[k] = np.roll(v, (-ry, -rx), axis=(0, 1))
        if not vars_ and "head_box" not in cfg and "tilt_box" not in cfg:
            continue
        alphas = {}
        for k in vars_:
            if k == "blink":
                alphas[k] = _diff_alpha(base, vars_[k], cfg["eye_box"])
            else:  # typing: mask = only the pixels that actually differ (the hands)
                alphas[k] = _diff_alpha(base, vars_[k], cfg["hands_box"], blur=9)
        head_a = _alpha_box(cfg["head_box"], blur=20) if "head_box" in cfg else None
        hand_a = _alpha_box(cfg["hand_box"], blur=16) if "hand_box" in cfg else None
        tilt_a = _alpha_box(cfg["tilt_box"], blur=20) if "tilt_box" in cfg else None
        for f in range(SEG * FPS):
            t = f / FPS
            cur = base.copy()
            # 1) pitcher tips from upright into the pour (solid rotation, scene 2)
            if tilt_a is not None and t < 1.9:
                ang = 6.0 if t < 1.0 else 6.0 * (1.0 - (t - 1.0) / 0.9)
                if ang > 0.05:
                    bx0, by0, bx1, by1 = cfg["tilt_box"]
                    patch = Image.fromarray(np.clip(base[by0:by1, bx0:bx1], 0, 255).astype(np.uint8))
                    patch = patch.rotate(ang, resample=Image.BICUBIC)
                    placed = base.copy()
                    placed[by0:by1, bx0:bx1] = np.asarray(patch).astype(np.float32)
                    _paste(cur, placed, tilt_a)
            # 2) hand keeps shaking while pouring (scene 2)
            if hand_a is not None and t >= 1.5:
                sx = int(round(4.0 * math.sin(2 * math.pi * t / 1.2)))
                sy = int(round(2.5 * math.sin(2 * math.pi * t / 1.9 + 1.0)))
                if sx or sy:
                    _paste(cur, np.roll(base, (sy, sx), axis=(0, 1)), hand_a)
            # 3) head / upper-body sway (scene 3)
            if head_a is not None:
                sx = int(round(3.5 * math.sin(2 * math.pi * t / 3.0)))
                sy = int(round(2.5 * math.sin(2 * math.pi * t / 4.2 + 0.8)))
                if sx or sy:
                    _paste(cur, np.roll(base, (sy, sx), axis=(0, 1)), head_a)
            # 4) typing: hands PHYSICALLY travel from the keys up ~55% of the way
            #    to the lifted pose and back down, stepped (scene 6)
            if "typing" in vars_ and typing_off is not None:
                k = _typing_k(t)
                if k > 0.0:
                    s_y = int(round((k - 1.0) * typing_off[1]))
                    s_x = int(round((k - 1.0) * typing_off[0]))
                    src = np.roll(vars_["typing"], (s_y, s_x), axis=(0, 1))
                    _paste(cur, src, alphas["typing"])
            # 5) blinks: stepped animation — lids switch closed for 5 frames (5x per scene)
            if "blink" in vars_:
                for bt in cfg["blinks"]:
                    if bt <= t < bt + 0.18:
                        _paste(cur, vars_["blink"], alphas["blink"])
                        break
            Image.fromarray(np.clip(cur, 0, 255).astype(np.uint8)).save(
                f"temp/frames/act{i}_{f:03d}.jpg", quality=92)
        print(f"action seq {i} ok (variants: {sorted(vars_)})")

def make_object_seq():
    """v9: character-free REAL motion — pitcher tips into its pour with a
    traveling milk-stream pulse (scene 2); laptop screen glow breathes (scene 6)."""
    cfgs = {
        2: dict(tilt_box=(140, 490, 545, 1030),
                stream_box=(572, 800, 598, 1286)),
        6: dict(screen_box=(122, 1031, 877, 1496), glow=True),
    }
    for i, cfg in cfgs.items():
        for f in os.listdir("temp/frames"):
            if f.startswith(f"act{i}_"):
                os.remove(f"temp/frames/{f}")
        base = np.asarray(Image.open(f"temp/frames/bg{i}.jpg").convert("RGB")).astype(np.float32)
        tilt_a = _alpha_box(cfg["tilt_box"], blur=20) if "tilt_box" in cfg else None
        if "stream_box" in cfg:
            sx0, sy0, sx1, sy1 = cfg["stream_box"]
            sl = base[sy0:sy1, sx0:sx1].mean(axis=2)
            p20, p50, p80 = (float(np.percentile(sl, q)) for q in (20, 50, 80))
            amp = max(6.0, (p80 - p20) * 0.5)
            print(f"scene{i} stream lum p20={p20:.0f} p50={p50:.0f} p80={p80:.0f} amp={amp:.0f}")
        if cfg.get("glow"):
            gx0, gy0, gx1, gy1 = cfg["screen_box"]
            gyy, gxx = np.mgrid[0:gy1 - gy0, 0:gx1 - gx0].astype(np.float32)
            gphase = (gxx / (gx1 - gx0)) * 2.4 + gyy / 340.0
        for f in range(SEG * FPS):
            t = f / FPS
            cur = base.copy()
            # 1) pitcher tips from upright into the pour (solid rotation, 0-1.9s)
            if tilt_a is not None and t < 1.9:
                ang = 6.0 if t < 0.9 else 6.0 * (1.0 - (t - 0.9) / 1.0)
                if ang > 0.05:
                    bx0, by0, bx1, by1 = cfg["tilt_box"]
                    patch = Image.fromarray(np.clip(base[by0:by1, bx0:bx1], 0, 255).astype(np.uint8))
                    patch = patch.rotate(ang, resample=Image.BICUBIC)
                    placed = base.copy()
                    placed[by0:by1, bx0:bx1] = np.asarray(patch).astype(np.float32)
                    _paste(cur, placed, tilt_a)
            # 2) milk stream: traveling density bands — liquid flowing downward
            if "stream_box" in cfg:
                reg = cur[sy0:sy1, sx0:sx1]
                lum = reg.mean(axis=2)
                yy = np.arange(sy0, sy1, dtype=np.float32)[:, None]
                thr = p50 + amp * np.sin(2 * np.pi * 1.5 * t - yy / 60.0)
                m = lum > thr
                reg[~m] *= 0.78
                lift = m & (lum < p80)
                reg[lift] = np.minimum(255.0, reg[lift] + 20)
            # 3) laptop screen: light flows across it (diagonal traveling glow)
            if cfg.get("glow"):
                reg = cur[gy0:gy1, gx0:gx1]
                band = 0.5 + 0.5 * np.sin(2 * np.pi * 0.35 * t - gphase * np.pi)
                reg *= (0.84 + 0.26 * band)[..., None]
            Image.fromarray(np.clip(cur, 0, 255).astype(np.uint8)).save(
                f"temp/frames/act{i}_{f:03d}.jpg", quality=92)
        print(f"object seq {i} ok")

def make_segments():
    for i in range(1, 9):
        xy = pan_expr(i)
        ins, g = [], []
        idx = 0
        if i in RIPPLE_SCENES and os.path.exists(f"temp/frames/seq{i}_299.jpg"):
            ins.append(f"-framerate {FPS} -i temp/frames/seq{i}_%03d.jpg")
        elif os.path.exists(f"temp/frames/act{i}_299.jpg"):
            ins.append(f"-framerate {FPS} -i temp/frames/act{i}_%03d.jpg")
        else:
            ins.append(f"-loop 1 -framerate {FPS} -t {SEG} -i temp/frames/bg{i}.jpg")
        g.append(f"[0:v]scale={PW}:{PH}:flags=lanczos,crop={W}:{H}:{xy},format=yuv420p[bg]")
        cur, idx = "bg", 1
        if i in STEAM_CFG:
            ins.append(f"-i temp/steam{i}.mp4")
            g.append(f"[{cur}]format=gbrp[c0];[{idx}:v]format=gbrp[st];"
                     f"[c0][st]blend=all_mode=screen:shortest=1,format=yuv420p[bg2]")
            cur, idx = "bg2", idx + 1
        if i in BEAN_SCENES:
            ins.append(f"-framerate {FPS} -i temp/beansf/b%03d.png")
            g.append(f"[{cur}][{idx}:v]overlay=0:0,format=yuv420p[bg3]")
            cur, idx = "bg3", idx + 1
        ins.append(f"-loop 1 -framerate {FPS} -t {SEG} -i temp/frames/ov{i}.png")
        g.append(f"[{cur}][{idx}:v]overlay=0:0,format=yuv420p[v]")
        sh(f'{FF} -y {" ".join(ins)} -filter_complex "{ ";".join(g) }" -map "[v]" '
           f'-c:v libx264 -preset medium -crf 18 -r {FPS} -t {SEG} -movflags +faststart temp/seg{i}.mp4')
        print(f"seg {i} ok")

def concat_video():
    with open("temp/concat.txt", "w") as f:
        for i in range(1, 9):
            f.write(f"file 'seg{i}.mp4'\n")
    sh(f'{FF} -y -f concat -safe 0 -i temp/concat.txt -c copy temp/video_only.mp4')
    print("concat ok")

def make_particles():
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
    make_ripple()
    make_steam()
    make_beans()
    make_object_seq()
    make_segments()
    concat_video()
    make_particles()
    make_lightwobble()
    make_narration()
    make_music()
    mix_and_fx()
    print("DONE")
