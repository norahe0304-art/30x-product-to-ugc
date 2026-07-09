#!/usr/bin/env python3
# ============================================================
# ugc_transcribe.py — 本地词级转写 (faster-whisper, 无需 OPENAI key)
# ------------------------------------------------------------
# 用途: 转写 avatar 音轨拿词级时间戳 → words.json, 供 beat-lock + 卡拉OK字幕。
# 取代抢来的 video_captioner.py 的 whisper 段 (那段走 openai 云 whisper 要 key)。
# 输出 words.json: [{"w":"okay","start":0.12,"end":0.34}, ...] + 纯文本 transcript。
# ============================================================
import argparse, json, os, subprocess, sys


def extract_audio(video, wav):
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", video,
                    "-vn", "-ac", "1", "-ar", "16000", wav], check=True)
    return wav


def transcribe(wav, model_size="small"):
    from faster_whisper import WhisperModel
    m = WhisperModel(model_size, device="cpu", compute_type="int8")
    segments, info = m.transcribe(wav, word_timestamps=True, language="en")
    words, seg_list = [], []
    for seg in segments:
        seg_list.append({"start": seg.start, "end": seg.end, "text": seg.text.strip()})
        for w in (seg.words or []):
            words.append({"w": w.word.strip(), "start": round(w.start, 3), "end": round(w.end, 3)})
    return words, seg_list


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--out-dir", default=".")
    ap.add_argument("--model", default="small")
    a = ap.parse_args()

    os.makedirs(a.out_dir, exist_ok=True)
    wav = os.path.join(a.out_dir, "avatar_audio.wav")
    extract_audio(a.video, wav)
    words, segs = transcribe(wav, a.model)

    with open(os.path.join(a.out_dir, "words.json"), "w") as f:
        json.dump({"words": words, "segments": segs}, f, ensure_ascii=False, indent=1)
    text = " ".join(w["w"] for w in words)
    with open(os.path.join(a.out_dir, "transcript.txt"), "w") as f:
        f.write(text)

    dur = words[-1]["end"] if words else 0
    print(json.dumps({"RESULT": {"status": "succeeded", "n_words": len(words),
                                 "n_segments": len(segs), "audio_dur": dur,
                                 "words_json": os.path.join(a.out_dir, "words.json")}},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
