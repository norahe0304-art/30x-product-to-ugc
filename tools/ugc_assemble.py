#!/usr/bin/env python3
# ============================================================
# ugc_assemble.py — BeautyF 骨架装配器 (分段时间线 + 黄pill贴纸 + 端卡)
# ------------------------------------------------------------
# 蓝图判例: Meta 爆款 BeautyF (jobs/*/swipe.md) — app UI 是主角且始终在动,
# 黄 pill 一次一条骑在动作上, 品牌渐变卡收尾, 口播脸时最小化。
# 与 ugc_compose.py 的区别: 不是"头像为底+截图开窗", 而是分段 concat:
#   segments.json: [{"type":"video|image|card", "src", "dur", ...}]
# 每段独立渲成 1080x1920/30fps 再 concat, 之后统一叠字幕+贴纸, 最后混 VO+BGM。
# 字幕 font-fit 修"切断"判例: 长词组超帧宽自动缩字号。
# ============================================================
import argparse, json, os, subprocess, tempfile

W, H, FPS = 1080, 1920, 30


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("ffmpeg failed:\n" + " ".join(cmd)[:300] + "\n" + r.stderr[-1200:])


def _font(size, bold=True):
    from PIL import ImageFont
    paths = ["/System/Library/Fonts/Supplemental/Arial Bold.ttf"] if bold else []
    paths += ["/System/Library/Fonts/HelveticaNeue.ttc", "/System/Library/Fonts/Supplemental/Arial.ttf"]
    for p in paths:
        try:
            return ImageFont.truetype(p, size)
        except Exception:
            continue
    return ImageFont.load_default()


# ── 字幕: karaoke=大写卡拉OK | jsx=小号白色小写整组 (抄赢家字幕样式, JSX 判例) ──
def build_caption_pngs(words, workdir, per=3, style="karaoke"):
    from PIL import Image, ImageDraw
    WHITE, YELLOW, STROKE = (255, 255, 255, 255), (255, 214, 10, 255), (12, 12, 16, 255)
    out, fi = [], 0
    if style == "jsx":
        # 小白字幕: ~5 词一组, 一组一张, 无逐词高亮
        per = 5
        groups = [words[i:i + per] for i in range(0, len(words), per)]
        f = _font(44, bold=False)
        for g in groups:
            text = " ".join(w["w"] for w in g).strip()
            img = Image.new("RGBA", (W, 160), (0, 0, 0, 0))
            d = ImageDraw.Draw(img)
            size = 44
            while size > 32 and d.textlength(text, font=_font(size, bold=False)) > W - 140:
                size -= 4
            fnt = _font(size, bold=False)
            d.text(((W - d.textlength(text, font=fnt)) / 2, 40), text, font=fnt,
                   fill=WHITE, stroke_width=5, stroke_fill=(10, 10, 14, 230))
            p = os.path.join(workdir, f"cap_{fi:03d}.png"); img.save(p)
            out.append({"png": p, "start": g[0]["start"], "end": g[-1]["end"]}); fi += 1
        for i in range(len(out) - 1):
            out[i]["end"] = out[i + 1]["start"]
        return out
    groups = [words[i:i + per] for i in range(0, len(words), per)]
    for g in groups:
        toks = [w["w"].upper().strip() for w in g]
        # font-fit: 从 66 往下试到 40, 直到组宽 <= W-100
        size = 66
        while size > 40:
            f = _font(size)
            d = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
            if sum(d.textlength(t + " ", font=f) for t in toks) <= W - 100:
                break
            size -= 4
        f = _font(size)
        for active in range(len(g)):
            img = Image.new("RGBA", (W, 200), (0, 0, 0, 0))
            d = ImageDraw.Draw(img)
            widths = [d.textlength(t + " ", font=f) for t in toks]
            x = (W - sum(widths)) / 2
            for j, t in enumerate(toks):
                d.text((x, 50), t, font=f, fill=(YELLOW if j == active else WHITE),
                       stroke_width=8, stroke_fill=STROKE)
                x += widths[j]
            p = os.path.join(workdir, f"cap_{fi:03d}.png"); img.save(p)
            out.append({"png": p, "start": g[active]["start"], "end": g[active]["end"]}); fi += 1
    for i in range(len(out) - 1):                     # hold 到下一词, 无缝
        out[i]["end"] = out[i + 1]["start"]
    return out


# ── 贴纸: pill=BeautyF 黄底黑字 | spec=SV Charter 白大写多行+关键词金 pill ──
def _spec_png(path, s):
    # SV Charter 判例 v2 (雇主毙掉黑圈描边): 整行一条半透明暗底棒 + 白字零描边
    # + 金 chip 与 cap 高对齐 + 字距 — 干净奢华
    from PIL import Image, ImageDraw
    size = s.get("size", 34)
    f = _font(size)
    TRACK = max(2, size // 12)                       # 字距
    lines = s["text"].split("\n")
    lh = int(size * 1.9)
    def parts(ln):
        segs, cur, hl = [], "", False
        for ch in ln:
            if ch == "^": segs.append((cur, hl)); cur = ""; hl = not hl
            else: cur += ch
        segs.append((cur, hl))
        return [(t, h) for t, h in segs if t]
    img = Image.new("RGBA", (W, lh * len(lines) + 48), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    GOLD = (199, 168, 110, 255); INK = (22, 20, 28, 255); WHITE = (250, 249, 246, 255)
    def tlen(t):
        return sum(d.textlength(ch, font=f) + TRACK for ch in t) - (TRACK if t else 0)
    def draw_tracked(x, y, t, fill):
        for ch in t:
            d.text((x, y), ch, font=f, fill=fill)
            x += d.textlength(ch, font=f) + TRACK
        return x
    for li, ln in enumerate(lines):
        ps = parts(ln.upper())
        total = sum(tlen(t) for t, _ in ps)
        x0 = (W - total) / 2; y = 24 + li * lh
        # 整行暗底棒 (一条, 不是每词一坨黑圈)
        d.rounded_rectangle([x0 - 26, y - 12, x0 + total + 26, y + size + 16],
                            radius=int((size + 28) / 2), fill=(12, 12, 18, 150))
        x = x0
        for t, hl in ps:
            tw = tlen(t)
            if hl:
                d.rounded_rectangle([x - 10, y - 6, x + tw + 10, y + size + 10],
                                    radius=int((size + 16) / 2), fill=GOLD)
                x = draw_tracked(x, y, t, INK)
            else:
                x = draw_tracked(x, y, t, WHITE)
    img.save(path)
    return img.size


def build_pill_pngs(stickers, workdir):
    from PIL import Image, ImageDraw
    out = []
    for i, s in enumerate(stickers):
        if s.get("png_src"):
            from PIL import Image as _I
            im=_I.open(s["png_src"])
            out.append({**s, "png": s["png_src"], "w": im.width, "h": im.height})
            continue
        if s.get("style") == "spec":
            p = os.path.join(workdir, f"pill_{i:02d}.png")
            w, h = _spec_png(p, s)
            out.append({**s, "png": p, "w": w, "h": h})
            continue
        f = _font(s.get("size", 54))
        d0 = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
        lines = s["text"].split("\n")
        tw = int(max(d0.textlength(ln, font=f) for ln in lines))
        lh = int(s.get("size", 54) * 1.32)
        padx, pady = 34, 20
        w, h = tw + padx * 2, lh * len(lines) + pady * 2
        img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([0, 0, w - 1, h - 1], radius=16, fill=(255, 212, 0, 255))
        for li, ln in enumerate(lines):
            d.text((padx, pady + li * lh), ln, font=f, fill=(16, 14, 12, 255))
        p = os.path.join(workdir, f"pill_{i:02d}.png"); img.save(p)
        out.append({**s, "png": p, "w": w, "h": h})
    return out


# ── 分段渲染: 每段 1080x1920/30fps 同规格, 供 concat ──────────────────────
def render_segment(seg, idx, workdir):
    o = os.path.join(workdir, f"seg_{idx}.mp4")
    dur = seg["dur"]
    common = ["-r", str(FPS), "-c:v", "libx264", "-preset", "fast", "-crf", "19",
              "-pix_fmt", "yuv420p", "-an", "-t", f"{dur:.3f}", o]
    if seg["type"] == "video":
        ss = seg.get("ss", 0); speed = seg.get("speed", 1.0)
        fit = seg.get("fit", "fill")
        if fit == "fill":
            vf = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}"
        else:  # blur-contain: 模糊垫底 + 原画居中
            fg_h = seg.get("fg_h", 1000)
            vf = (f"split[a][b];[a]scale={W}:{H}:force_original_aspect_ratio=increase,"
                  f"crop={W}:{H},gblur=sigma=32[bg];[b]scale=-2:{fg_h}[fg];"
                  f"[bg][fg]overlay=(W-w)/2:(H-h)/2")
        pre = f"setpts={1/speed:.4f}*PTS," if speed != 1.0 else ""
        # soften: AI 生成片"锐化过头"判例 (Veo, 雇主三次点名) — 手机前摄全仿真:
        # 0.62x 降采样回放(杀微观锐度) + tmix 轻拖影(手持快门) + 影调微洗(自动曝光灰)
        # + 时域噪点(传感器) + 轻柔化
        grade = ",eq=contrast=0.94:saturation=0.78:gamma=1.04,colorbalance=rm=.05:gm=.02:bm=-.05:rh=.03:bh=-.04,vignette=PI/4.6" if seg.get("grade")=="oldmoney" else ""
        post = (f",scale={int(W*0.62)}:{int(H*0.62)},scale={W}:{H}:flags=bilinear,"
                f"tmix=frames=2:weights='0.75 0.25',"
                f"eq=saturation=0.92:gamma=1.03:contrast=0.97,"
                f"unsharp=5:5:-0.3,noise=alls=6:allf=t+u") if seg.get("soften") else ""
        post = post + grade
        run(["ffmpeg", "-y", "-v", "error", "-ss", str(ss), "-i", seg["src"],
             "-vf", pre + vf + post + ",setsar=1", *common])
    elif seg["type"] == "image":
        # 抖动判例 (v4 雇主毙): 原生 zoompan 整数取整会抖 → 2x 超采样画布上推, 再出 1080
        zmax = seg.get("zoom", 1.16)
        frames = int(dur * FPS)
        vf = (f"scale={W*2}:{H*2}:force_original_aspect_ratio=increase,crop={W*2}:{H*2},"
              f"zoompan=z='1+({zmax}-1)*on/{frames}':x='iw/2-(iw/zoom/2)':"
              f"y='{seg.get('ypan', 'ih/3-(ih/zoom/3)')}':d={frames}:s={W}x{H}:fps={FPS},setsar=1")
        run(["ffmpeg", "-y", "-v", "error", "-loop", "1", "-i", seg["src"], "-vf", vf, *common])
    else:  # card: 纯静态 (抖动判例后, 收尾卡禁微推)
        vf = f"scale={W}:{H},setsar=1"
        run(["ffmpeg", "-y", "-v", "error", "-loop", "1", "-i", seg["src"], "-vf", vf, *common])
    return o


def _round_mask(path, w, h, radius=36):
    from PIL import Image, ImageDraw
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=255)
    Image.merge("RGBA", (Image.new("L", (w, h), 255),) * 3 + (m,)).save(path)


def assemble(segments, words, stickers, vo_src, bgm, out, bgm_vol=0.14, pip=None, caption_style="karaoke"):
    wd = tempfile.mkdtemp()
    segs = [render_segment(s, i, wd) for i, s in enumerate(segments)]

    # concat FILTER (非 demuxer-copy): 时间戳连续, 否则后段 enable 窗口永不命中 (v4 判例)
    caps = build_caption_pngs(words, wd, style=caption_style)
    pills = build_pill_pngs(stickers, wd)
    n = len(segs)
    inputs = []
    for s in segs: inputs += ["-i", s]
    for c in caps: inputs += ["-i", c["png"]]
    for p in pills: inputs += ["-i", p["png"]]
    pip_idx = None
    if pip:
        # 真人 PiP (伪人判例: 人像层=真实拍; 位置判例: 有人必住右下角)
        pw, ph = 360, 560
        mask = os.path.join(wd, "pipmask.png"); _round_mask(mask, pw, ph)
        pip_idx = n + len(caps) + len(pills)
        inputs += ["-ss", str(pip.get("ss", 0)), "-i", pip["src"], "-i", mask]
    fc = ["".join(f"[{i}:v]" for i in range(n)) + f"concat=n={n}:v=1:a=0[base]"]
    cur = "base"
    cap_y = H - 440
    for m, c in enumerate(caps):
        nxt = f"c{m}"
        fc.append(f"[{cur}][{n+m}:v]overlay=0:{cap_y}:enable='between(t,{c['start']:.3f},{c['end']:.3f})'[{nxt}]")
        cur = nxt
    for m, p in enumerate(pills):
        px = p.get("x", (W - p["w"]) // 2); py = p.get("y", 300)
        nxt = f"p{m}"
        fc.append(f"[{cur}][{n+len(caps)+m}:v]overlay={px}:{py}:enable='between(t,{p['start']},{p['end']})'[{nxt}]")
        cur = nxt
    if pip:
        pw, ph = 360, 560
        t0, t1 = pip["start"], pip["end"]
        px, py = W - pw - 40, cap_y - ph - 36        # 右下角, 抬离字幕带
        fc.append(f"[{pip_idx}:v]scale={pw}:{ph}:force_original_aspect_ratio=increase,"
                  f"crop={pw}:{ph},setpts=PTS-STARTPTS+{t0}/TB[pipv]")
        fc.append(f"[{pip_idx+1}:v]loop=loop=-1:size=1[pipm]")
        fc.append(f"[pipv][pipm]alphamerge[pipa]")
        fc.append(f"[{cur}][pipa]overlay={px}:{py}:enable='between(t,{t0},{t1})':eof_action=pass[wp]")
        cur = "wp"
    fc.append(f"[{cur}]null[vout]")
    vid = os.path.join(wd, "vid.mp4")
    run(["ffmpeg", "-y", "-v", "error"] + inputs + ["-filter_complex", ";".join(fc),
         "-map", "[vout]", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
         "-pix_fmt", "yuv420p", "-an", vid])

    if vo_src and vo_src != "none":
        # 音频: VO 全量 + BGM duck 常量, 长度锁 VO
        run(["ffmpeg", "-y", "-v", "error", "-i", vid, "-i", vo_src, "-i", bgm,
             "-filter_complex",
             f"[2:a]volume={bgm_vol},afade=t=in:d=0.8[m];[1:a][m]amix=inputs=2:duration=first:normalize=0,"
             f"afade=t=out:st=100:d=1,loudnorm=I=-16:TP=-1.5:LRA=11[aout]",
             "-map", "0:v", "-map", "[aout]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
             "-movflags", "+faststart", "-shortest", out])
    else:
        # 无 VO (SV Charter 判例): BGM 全量驱动
        run(["ffmpeg", "-y", "-v", "error", "-i", vid, "-i", bgm,
             "-filter_complex", "[1:a]afade=t=in:d=0.6,loudnorm=I=-16:TP=-1.5:LRA=11[aout]",
             "-map", "0:v", "-map", "[aout]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
             "-movflags", "+faststart", "-shortest", out])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--segments", required=True)
    ap.add_argument("--words", required=True)
    ap.add_argument("--stickers", required=True)
    ap.add_argument("--vo", required=True, help="VO 音源 (avatar mp4)")
    ap.add_argument("--bgm", required=True)
    ap.add_argument("--out", default="ugc_v4.mp4")
    ap.add_argument("--pip", help='JSON: {"src","ss","start","end"} 右下角真人 PiP')
    ap.add_argument("--caption-style", default="karaoke", choices=["karaoke","jsx"])
    a = ap.parse_args()
    out = assemble(json.load(open(a.segments)), json.load(open(a.words))["words"],
                   json.load(open(a.stickers)), a.vo, a.bgm, a.out,
                   pip=json.loads(a.pip) if a.pip else None, caption_style=a.caption_style)
    print(json.dumps({"RESULT": {"status": "succeeded", "path": out}}))


if __name__ == "__main__":
    main()
