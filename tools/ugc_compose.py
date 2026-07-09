#!/usr/bin/env python3
# ============================================================
# ugc_compose.py — 9:16 UGC 装配器 (头像 + 产品截图流)
# ------------------------------------------------------------
# 专为本 skill 的流手搓, 取代贴旧录屏流的 demo_video_composer.py。
# 布局 (1080x1920):
#   - 钩子段: 头像全屏
#   - 功能段: 产品截图全屏(填充+居中裁) + 头像底角圆角 PiP(reaction 布局)
#   - 卡拉OK字幕烧底(words.json 词级, 当前词高亮)
#   - 角落 AI 披露 badge(前 N 秒)
# beats.json: [{"start":s,"end":e,"asset":"path|null"}], asset=null → 头像全屏
# ============================================================
import argparse, json, os, subprocess, tempfile

W, H = 1080, 1920
PIP_W = 360                      # 底角 PiP 宽
PIP_MARGIN = 48
CAP_FONT = "Arial"


def _mask_png(path, w, h, radius):
    from PIL import Image, ImageDraw
    img = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=255)
    Image.merge("RGBA", (Image.new("L", (w, h), 255),) * 3 + (img,)).save(path)


def _badge_png(path, text="AI creator"):
    from PIL import Image, ImageDraw, ImageFont
    pad_x, pad_y, dot = 22, 12, 14
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 26)
    except Exception:
        font = ImageFont.load_default()
    tmp = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    tw = int(tmp.textlength(text, font=font)); th = 30
    w = pad_x * 2 + dot + 10 + tw; h = pad_y * 2 + th
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=h // 2, fill=(10, 18, 40, 235))
    d.ellipse([pad_x, h // 2 - dot // 2, pad_x + dot, h // 2 + dot // 2], fill=(255, 107, 44, 255))
    d.text((pad_x + dot + 10, pad_y - 2), text, font=font, fill=(255, 255, 255, 255))
    img.save(path)
    return w, h


def _cap_font(size):
    from PIL import ImageFont
    for p in ("/System/Library/Fonts/Supplemental/Arial Bold.ttf",
              "/System/Library/Fonts/HelveticaNeue.ttc",
              "/System/Library/Fonts/Supplemental/Arial.ttf"):
        try:
            return ImageFont.truetype(p, size)
        except Exception:
            continue
    return ImageFont.load_default()


def build_caption_pngs(words, workdir, per=3):
    # 无 libass: Pillow 渲字幕 PNG (每 per 词一组, 组内当前词黄高亮), 逐组 overlay
    # 返回 [{"png","start","end"}] — 每个词一帧 (组内高亮词随时间移动)
    from PIL import Image, ImageDraw
    font = _cap_font(66)
    cap_w, cap_h = W, 200
    WHITE, YELLOW, STROKE = (255, 255, 255, 255), (255, 214, 10, 255), (12, 12, 16, 255)
    out = []
    # 分组
    groups = [words[i:i + per] for i in range(0, len(words), per)]
    fi = 0
    for g in groups:
        toks = [w["w"].upper().strip() for w in g]
        for active in range(len(g)):
            img = Image.new("RGBA", (cap_w, cap_h), (0, 0, 0, 0))
            d = ImageDraw.Draw(img)
            widths = [d.textlength(t + " ", font=font) for t in toks]
            total = sum(widths)
            x = (cap_w - total) / 2
            y = 60
            for j, t in enumerate(toks):
                col = YELLOW if j == active else WHITE
                d.text((x, y), t, font=font, fill=col, stroke_width=9, stroke_fill=STROKE)
                x += widths[j]
            p = os.path.join(workdir, f"cap_{fi:03d}.png")
            img.save(p)
            out.append({"png": p, "start": g[active]["start"], "end": g[active]["end"]})
            fi += 1
    # 断帧修复: 每帧 hold 到下一词起点, 消除词间隙的字幕闪断
    for i in range(len(out) - 1):
        out[i]["end"] = out[i + 1]["start"]
    return out


def _sticker_png(path, text, style="pill"):
    # UGC 贴纸: pill=白底深字圆角贴纸; pop=大字描边(hook/CTA)
    from PIL import Image, ImageDraw, ImageFont
    def font(sz):
        for p in ("/System/Library/Fonts/Supplemental/Arial Bold.ttf",
                  "/System/Library/Fonts/HelveticaNeue.ttc"):
            try:
                return ImageFont.truetype(p, sz)
            except Exception:
                continue
        return ImageFont.load_default()
    if style == "pop":
        f = font(84)
        tmp = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
        lines = text.split("\n")
        tw = int(max(tmp.textlength(ln, font=f) for ln in lines))
        lh = 100
        w, h = tw + 80, lh * len(lines) + 50
        img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        for i, ln in enumerate(lines):
            lw = tmp.textlength(ln, font=f)
            d.text(((w - lw) / 2, 25 + i * lh), ln, font=f, fill=(255, 255, 255, 255),
                   stroke_width=11, stroke_fill=(12, 12, 16, 255))
        img.save(path)
        return img.size
    # pill
    f = font(52)
    tmp = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    tw = int(tmp.textlength(text, font=f))
    padx, pady = 40, 26
    w, h = tw + padx * 2, 52 + pady * 2
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=h // 2, fill=(255, 255, 255, 245))
    d.text((padx, pady - 4), text, font=f, fill=(20, 18, 30, 255))
    img.save(path)
    return img.size


def build_sticker_pngs(stickers, workdir):
    out = []
    for i, s in enumerate(stickers):
        p = os.path.join(workdir, f"stk_{i:02d}.png")
        w, h = _sticker_png(p, s["text"], s.get("style", "pill"))
        out.append({"png": p, "start": s["start"], "end": s["end"],
                    "pos": s.get("pos", "top"), "w": w, "h": h})
    return out


def _sticker_xy(s):
    sw, sh = s["w"], s["h"]
    pos = s["pos"]
    x = (W - sw) // 2
    y = {"top": 250, "high": 560, "center": int(H * 0.44), "cta": int(H * 0.46)}.get(pos, 250)
    return x, y


def compose(avatar, beats, words, out, badge_secs=4.0, stickers=None, workdir=None):
    workdir = workdir or tempfile.mkdtemp()
    mask = os.path.join(workdir, "pip_mask.png")
    badge = os.path.join(workdir, "badge.png")
    pip_h = int(PIP_W * H / W)                       # 保持 9:16 比例的 PiP
    _mask_png(mask, PIP_W, pip_h, radius=40)
    _badge_png(badge)
    caps = build_caption_pngs(words, workdir)
    stks = build_sticker_pngs(stickers or [], workdir)

    inputs = ["-i", avatar, "-i", mask, "-i", badge]
    asset_idx = {}
    for b in beats:
        a = b.get("asset")
        if a and a not in asset_idx:
            asset_idx[a] = len(inputs) // 2
            inputs += ["-i", a]
    cap_i0 = len(inputs) // 2                          # 字幕 PNG 输入起始下标
    for c in caps:
        inputs += ["-i", c["png"]]
    stk_i0 = len(inputs) // 2                          # 贴纸 PNG 输入起始下标
    for s in stks:
        inputs += ["-i", s["png"]]

    prod_beats = [b for b in beats if b.get("asset")]
    n_prod = len(prod_beats)

    fc = []
    # base = 头像填满 9:16
    fc.append(f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1[base]")
    # PiP = 头像缩到底角 + 圆角, split 成 n_prod 份 (filter 输出标签不能复用)
    fc.append(f"[0:v]scale={PIP_W}:{pip_h}:force_original_aspect_ratio=increase,crop={PIP_W}:{pip_h},setsar=1[pipc]")
    fc.append(f"[pipc][1:v]alphamerge[pipm]")
    if n_prod == 1:
        fc.append("[pipm]copy[pip0]")
    elif n_prod > 1:
        fc.append(f"[pipm]split={n_prod}" + "".join(f"[pip{i}]" for i in range(n_prod)))

    px = W - PIP_W - PIP_MARGIN
    py = H - pip_h - PIP_MARGIN - 300      # 抬离字幕带
    fg_top = 150                            # 清晰截图上边距
    fg_h = H - fg_top - 520                 # 给 PiP + 字幕留底

    cur = "base"
    k = 0
    for b in beats:
        a = b.get("asset")
        if not a:
            continue                        # 头像全屏段: base 已是头像
        t0, t1 = b["start"], b["end"]
        idx = asset_idx[a]
        # 模糊背景垫底 (藏升采) + 清晰截图 contain 居中 (不糊)
        fc.append(f"[{idx}:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},gblur=sigma=30,setsar=1[pbg{k}]")
        fc.append(f"[{idx}:v]scale={W-160}:{fg_h}:force_original_aspect_ratio=decrease,setsar=1[pfg{k}]")
        fc.append(f"[{cur}][pbg{k}]overlay=0:0:enable='between(t,{t0},{t1})'[pb{k}]")
        # 产品图轻推 (缓慢上飘, 消静态感)
        fc.append(f"[pb{k}][pfg{k}]overlay=x=(W-w)/2:y='{fg_top}-9*(t-{t0})':enable='between(t,{t0},{t1})'[pc{k}]")
        fc.append(f"[pc{k}][pip{k}]overlay={px}:{py}:enable='between(t,{t0},{t1})'[cur{k}]")
        cur = f"cur{k}"; k += 1

    # badge 前 badge_secs 秒
    fc.append(f"[{cur}][2:v]overlay=50:70:enable='between(t,0,{badge_secs})'[cur_b]")
    cur = "cur_b"
    # 字幕 PNG 逐帧 overlay (底部字幕带, 居中已在 PNG 内)
    cap_y = H - 470
    for m, c in enumerate(caps):
        src = f"{cap_i0 + m}:v"
        fc.append(f"[{cur}][{src}]overlay=0:{cap_y}:enable='between(t,{c['start']},{c['end']})'[capo{m}]")
        cur = f"capo{m}"
    # 贴纸层 (hook/圈数字/评分/CTA), 在字幕之上
    for m, s in enumerate(stks):
        src = f"{stk_i0 + m}:v"
        sx, sy = _sticker_xy(s)
        fc.append(f"[{cur}][{src}]overlay={sx}:{sy}:enable='between(t,{s['start']},{s['end']})'[stko{m}]")
        cur = f"stko{m}"
    fc.append(f"[{cur}]null[vout]")

    filtergraph = ";".join(fc)
    cmd = ["ffmpeg", "-y", "-v", "error"] + inputs + [
        "-filter_complex", filtergraph,
        "-map", "[vout]", "-map", "0:a",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", out,
    ]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("ffmpeg failed:\n" + r.stderr[-1500:])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--avatar", required=True)
    ap.add_argument("--beats", required=True, help="beats.json")
    ap.add_argument("--words", required=True, help="words.json")
    ap.add_argument("--out", default="ugc_final.mp4")
    ap.add_argument("--badge-secs", type=float, default=4.0)
    ap.add_argument("--stickers", help="stickers.json (可选)")
    a = ap.parse_args()
    beats = json.load(open(a.beats))
    words = json.load(open(a.words))["words"]
    stickers = json.load(open(a.stickers)) if a.stickers else []
    out = compose(a.avatar, beats, words, a.out, a.badge_secs, stickers)
    print(json.dumps({"RESULT": {"status": "succeeded", "path": out}}))


if __name__ == "__main__":
    main()
