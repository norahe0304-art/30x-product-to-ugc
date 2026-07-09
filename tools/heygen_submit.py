#!/usr/bin/env python3
# ============================================================
# heygen_submit.py — proven HeyGen path for the UGC skill
# ------------------------------------------------------------
# 取代 super-video-maker 失修的 heygen_client.py。
# 判例来源: test-outputs/avatar-explainer-prep/submit_avatar.py
#   skill 原生 /v2/videos client 超时/不支持 talking_photo/端点过时,
#   官方 /v2/video/generate + talking_photo 结构才出片。此处只走 proven 路径。
#
# 用法:
#   submit   → 提交脚本, 回 video_id (立即返回, 不阻塞)
#   poll     → 查 video_id 状态, completed 时回下载 url (rule#20: 断线用 id 恢复,不重生成)
#   download → 拉成片到本地
#   run      → submit + poll(直到完成) + download 一条龙
#
# 竖屏 UGC 默认 1080x1920。avatar/voice 是两个独立 ID (SKILL rule: 刻意匹配)。
# ============================================================
import argparse, json, os, sys, time
import urllib.request, urllib.error

API = "https://api.heygen.com"

# ------------------------------------------------------------
# 选角是 UGC 命根: 创作者要像目标客户。头像不锁死,按产品受众选。
# PRESETS 只是常用起点;真正选角走 `list-avatars`/`list-voices` 挑库存,
# 或传 --avatar-id/--voice-id 用任意头像。两种 character 类型都支持:
#   talking_photo — 照片/克隆头像
#   avatar        — HeyGen 库存数字人 (character.type=avatar)
# ------------------------------------------------------------
PRESETS = {
    # name: (avatar_id, voice_id, avatar_type)
    # 占位符 — 换成你自己的照片/克隆头像+配套声音, 或每次传 --avatar-id/--voice-id
    "default": ("YOUR_HEYGEN_AVATAR_ID",
                "YOUR_HEYGEN_VOICE_ID", "talking_photo"),
}
DEFAULT_PRESET = "default"


def _key():
    k = os.environ.get("HEYGEN_API_KEY")
    if not k:
        sys.exit("[heygen] 缺 HEYGEN_API_KEY 环境变量 / Missing HEYGEN_API_KEY environment variable")
    return k


def _post(path, payload):
    req = urllib.request.Request(
        API + path,
        data=json.dumps(payload).encode(),
        headers={"X-Api-Key": _key(), "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode())


def _get(path):
    req = urllib.request.Request(path if path.startswith("http") else API + path,
                                 headers={"X-Api-Key": _key()})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode())


def _character(avatar_id, avatar_type):
    if avatar_type == "talking_photo":
        return {"type": "talking_photo", "talking_photo_id": avatar_id}
    return {"type": "avatar", "avatar_id": avatar_id, "avatar_style": "normal"}


def list_avatars():
    # 库存数字人 + 你的照片头像, 用来选角
    d = _get("/v2/avatars").get("data", {})
    out = [{"id": a.get("avatar_id"), "name": a.get("avatar_name"), "type": "avatar",
            "gender": a.get("gender")} for a in d.get("avatars", [])]
    out += [{"id": t.get("talking_photo_id"), "name": t.get("talking_photo_name"),
             "type": "talking_photo"} for t in d.get("talking_photos", [])]
    return out


def list_voices():
    d = _get("/v2/voices").get("data", {})
    return [{"id": v.get("voice_id"), "name": v.get("name"), "gender": v.get("gender"),
             "lang": v.get("language")} for v in d.get("voices", [])]


def submit(script, avatar_id, voice_id, width, height, background, title, avatar_type):
    # 官方 /v2/video/generate — proven; character 按类型构造 (talking_photo | avatar)
    payload = {
        "title": title,
        "dimension": {"width": width, "height": height},
        "video_inputs": [{
            "character": _character(avatar_id, avatar_type),
            "voice": {"type": "text", "input_text": script, "voice_id": voice_id},
            "background": {"type": "color", "value": background},
        }],
    }
    data = _post("/v2/video/generate", payload)
    vid = data.get("data", {}).get("video_id")
    if not vid:
        sys.exit(f"[heygen] submit 无 video_id: {json.dumps(data)[:400]}")
    return vid


def poll(video_id, interval=15, timeout=1800):
    # rule#20: 用 video_id 查状态, 断线恢复不重生成 (省 credit)
    t0 = time.time()
    while time.time() - t0 < timeout:
        d = _get(f"/v1/video_status.get?video_id={video_id}").get("data", {})
        st = d.get("status")
        if st == "completed":
            return {"status": "completed", "url": d.get("video_url"), "duration": d.get("duration")}
        if st in ("failed", "error"):
            return {"status": "failed", "error": d.get("error") or d}
        print(f"[heygen] {video_id} → {st} ({int(time.time()-t0)}s)", flush=True)
        time.sleep(interval)
    return {"status": "timeout", "video_id": video_id}


def download(url, out_path):
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    urllib.request.urlretrieve(url, out_path)
    return out_path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["submit", "poll", "download", "run", "list-avatars", "list-voices"])
    ap.add_argument("--script")
    ap.add_argument("--script-file", help="从文件读脚本 (优先于 --script)")
    ap.add_argument("--preset", default=DEFAULT_PRESET, choices=list(PRESETS),
                    help="命名选角起点; --avatar-id/--voice-id 覆盖之")
    ap.add_argument("--avatar-id", help="覆盖 preset; 选角命根,按产品受众挑")
    ap.add_argument("--voice-id", help="覆盖 preset")
    ap.add_argument("--avatar-type", choices=["talking_photo", "avatar"],
                    help="talking_photo=照片/克隆头像; avatar=HeyGen 库存数字人")
    ap.add_argument("--width", type=int, default=1080)    # 竖屏 UGC 默认
    ap.add_argument("--height", type=int, default=1920)
    ap.add_argument("--background", default="#0A1228")
    ap.add_argument("--title", default="UGC avatar review")
    ap.add_argument("--video-id")
    ap.add_argument("--url")
    ap.add_argument("--out", default="avatar_raw.mp4")
    a = ap.parse_args()

    if a.cmd == "list-avatars":
        print(json.dumps({"RESULT": {"avatars": list_avatars()}}, ensure_ascii=False))
        return
    if a.cmd == "list-voices":
        print(json.dumps({"RESULT": {"voices": list_voices()}}, ensure_ascii=False))
        return

    # 选角解析: preset 打底, 显式 --avatar-id/--voice-id/--avatar-type 覆盖
    p_avatar, p_voice, p_type = PRESETS[a.preset]
    avatar_id = a.avatar_id or p_avatar
    voice_id = a.voice_id or p_voice
    avatar_type = a.avatar_type or (p_type if not a.avatar_id else "avatar")
    if avatar_id.startswith("YOUR_") or voice_id.startswith("YOUR_"):
        sys.exit("[heygen] preset 还是占位符 — 传 --avatar-id/--voice-id, 或编辑 PRESETS "
                 "填入你自己的 HeyGen 头像/声音 ID (用 list-avatars / list-voices 浏览)")

    script = a.script
    if a.script_file:
        with open(a.script_file) as f:
            script = f.read().strip()

    if a.cmd == "submit":
        vid = submit(script, avatar_id, voice_id, a.width, a.height, a.background, a.title, avatar_type)
        print(json.dumps({"RESULT": {"status": "succeeded", "video_id": vid}}))
    elif a.cmd == "poll":
        print(json.dumps({"RESULT": poll(a.video_id)}))
    elif a.cmd == "download":
        p = download(a.url, a.out)
        print(json.dumps({"RESULT": {"status": "succeeded", "path": p}}))
    elif a.cmd == "run":
        vid = submit(script, avatar_id, voice_id, a.width, a.height, a.background, a.title, avatar_type)
        print(f"[heygen] submitted → {vid}", flush=True)
        res = poll(vid)
        if res["status"] != "completed":
            print(json.dumps({"RESULT": {"status": "failed", "video_id": vid, "detail": res}}))
            sys.exit(1)
        p = download(res["url"], a.out)
        print(json.dumps({"RESULT": {"status": "succeeded", "video_id": vid, "path": p,
                                     "duration": res.get("duration")}}))


if __name__ == "__main__":
    main()
