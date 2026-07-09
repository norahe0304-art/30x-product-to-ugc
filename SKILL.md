---
name: 30x-product-to-ugc
description: >
  One product in. A scroll-native UGC ad out. Give it a product (AI software is the
  sweet spot) and it harvests the product, writes a creator-voice review script,
  records the real product doing the thing via Playwright, generates a talking
  avatar delivering the review (HeyGen), and assembles a 9:16 vertical UGC ad with
  karaoke captions, product-capture cutaways as proof, trend-bed audio, and a soft
  CTA. Built for Nora (biuty.ai) to make review/testimonial ads at scale without
  filming. NOT for agency brand films (use 30x-web-to-video) or long-video clipping.
metadata:
  requires:
    env:
      - HEYGEN_API_KEY          # 必需 — avatar 口播
    optional_env:
      - ELEVENLABS_API_KEY      # trend-bed / VO 备选
      - OPENAI_API_KEY          # whisper 对齐 + 兜底配图
      - REPLICATE_API_TOKEN     # Seedance b-roll (最后手段)
---

# 30x Product → UGC

Turn a product URL into a **creator-style UGC review ad** — the format that converts on
TikTok / Reels / Shorts because it looks like a real person filmed it, not like an ad.

This skill is the **inverse discipline** of `30x-web-to-video`. That skill's whole value is
"looks like a $50k agency made it." This skill's whole value is **"looks like a real person
made it on their phone for free."** Polish is the enemy here. The two skills share zero
codex — mixing them poisons both. See [rules/ugc-codex.md](rules/ugc-codex.md).

## When to use

User names a product (ideally AI software) and wants a UGC / review / testimonial ad —
vertical, creator-voiced, native to paid social.

**NOT for:** brand launch films / agency cinema (→ `30x-web-to-video`), extracting clips from
an existing long video (→ a shorts/recut skill), or captioning existing talking-head footage.

## Core lineage (what this is welded from)

Three proven rigs, one rotten one thrown away:

| Piece | Source | Status |
|-------|--------|--------|
| UGC/avatar doctrine (38 laws) | super-video-maker SKILL.md | ✅ brain grabbed, re-pointed news→UGC |
| Working tools (captions, compose, layout-QC, ffmpeg-QC…) | super-video-maker `tools/` | ✅ 11 tools, standalone, no rot |
| HeyGen submit path | `tools/heygen_submit.py` | ✅ rewrote the ONE rotten file — official `/v2/video/generate` + `talking_photo` (proven) |
| Product screen capture | `tools/capture/` (Nora's Playwright rig) | ✅ 4 lessons encoded (掐 1.3s 白屏 / 25fps / cookie 双保险 / beat 时间戳录制时记) |
| ~~heygen_client.py~~ | super-video-maker | ❌ 失修 (超时/不支持 talking_photo/端点过时) — NOT copied |

**Casting is not fixed to one person.** The creator must look like the *product's* target
customer, so the avatar is cast per product (see the casting law in the codex). The `default`
preset ships as placeholders (`YOUR_HEYGEN_AVATAR_ID` / `YOUR_HEYGEN_VOICE_ID`) — 填入你自己的头像/声音即可 —
but a beauty product may want a relatable young woman, a dev tool a techy presenter, etc. Pick
from HeyGen's stock library (`heygen_submit.py list-avatars`) or any custom/photo avatar.

## The output

- **9:16 vertical**, 20–45s, MP4 (H.264/AAC/yuv420p), loudness `I=-16:TP=-1.5:LRA=11`.
- **Avatar** delivers the review: fullscreen for the hook, then bottom-corner rounded PiP
  ("reaction" layout) over the product screen-rec for every feature beat.
- **Product capture** is the b-roll — the review says a feature, we cut to the product
  actually doing it. Proof, never decoration.
- **Karaoke captions** burned in, 2–3 word groups, active word highlighted, mobile-legible.
- **Trend-bed audio** ducked under the VO; soft spoken CTA tail.

## Workflow (5 stages + 3 evidence gates)

Same evidence-gate spine as `30x-web-to-video`: verify by rendering/looking, never by grep.

### Stage 1 — Harvest the product (MANDATORY, CLAUDE runs it)

Lightweight harvest — just enough to write a believable review and know what to record:
brand name, what it actually does, 2–4 hero features, the exact flow to screen-record,
computed colors, logo. Reuse `30x-web-to-video`'s orchestrator harvest if handy, or a
targeted Playwright pass. **Sanity-check orchestrator output against the real site** —
Shopify/template junk titles and misjudged categories are the #1 harvest bug (see the
Kimomi/Cofounder case law in `30x-web-to-video/rules/media-resolve.md`).

**Gate 1 — Product truth:** write `product-truth.md` — what the product is, who it's for,
the 2–4 features the review will name, and the exact screen-record shot list (per feature:
what URL/state, what action reveals it, what the "after" proves). No fabricated features.

### Stage 1.5 — Meta swipe: 扒爆款,抄骨架 (核心闭环)

**这是 skill 的心脏(雇主定义):不套通用法则,每个产品都去 Meta 广告库实时扒它品类的当红赢家,
把赢家的骨架抄成咱们自己的。**

1. 打开 Meta Ad Library(`facebook.com/ads/library`),按产品品类搜关键词(如 "skincare app"),
   **media_type=video、按 total_impressions 降序**(曝光=最爆代理);跑量创意会标 "N ads use this
   creative"(同脚本多变体规模化=已验证赢家)。
2. 拆 3–5 个赢家的**骨架**(不是抄画面,是抄结构):钩子怎么开的、几秒切一次、字幕/贴纸什么风格、
   产品怎么露、CTA 怎么收。记进 `swipe.md`。
3. 用这套赢家骨架当**本片蓝图**:咱们的产品/创作者填进赢家的结构里。对齐 `rules/ugc-viral-benchmark.md`
   的十维。**抄的是打法,产物必须是咱们产品的新片**(同 creative-moves 的"招式可复用,产物必须新")。

### Stage 2 — Cast the creator + write the review script (the UGC brain)

**Cast first.** From `product-truth.md`'s "who it's for", pick the avatar+voice whose
demographic *matches the target customer* — `heygen_submit.py list-avatars` / `list-voices`
to browse, or use a preset. A mismatched persona kills authenticity no matter how good the
script. Record the choice (avatar_id, voice_id, avatar_type, why-this-persona) in `casting.md`.

Then write the spoken script in that persona's creator voice, not brand voice. Structure:

1. **Hook (first 1.5s):** scroll-stop. A real reaction, a pain, a bold claim. Not "Introducing X."
2. **Synthetic disclosure — method depends on persona (codex law):** founder/self persona may
   say it in-voice ("quick heads up, this is my digital avatar"); a **customer/素人 persona must
   NOT** — a stranger saying "my digital avatar" blows the testimonial instantly. Customer
   personas disclose via a small corner badge at assembly, never in-voice.
3. **The pain:** the thing that sucked before.
4. **"So I tried [product]":** the turn.
5. **Show it working:** name features → each maps to a product-capture beat (proof).
6. **The payoff:** the after-state, the result.
7. **Soft CTA tail (spoken):** "link's in bio / try it at <domain>."

Every beat gets a visual job: **proof / mechanism / consequence / action** (drop "news beat" —
that was the explainer format). Every product-capture beat must show a real state change, not
scrolling wallpaper. Full script rules + reject-lists: [rules/ugc-codex.md](rules/ugc-codex.md).

### Stage 3 — Generate assets

- **Avatar:** `python3 tools/heygen_submit.py run --script-file review.txt --avatar-id <cast>
  --voice-id <cast> --avatar-type <avatar|talking_photo> --out avatar_raw.mp4`
  (uses the `casting.md` choice; omit ids to fall back to a preset. 1080×1920, navy bg for
  later compositing).
- **Product capture:** `tools/capture/record-walkthrough.mjs` per the Stage-1 shot list —
  掐开头白屏, record at true fps, click cookie banners, log beat timestamps live.
- **B-roll fallback ladder** (only if a beat has no product surface): real screenshot Ken Burns
  → OpenAI still → generated (last resort, documentary-realism only). Never abstract AI-slop.

### Stage 4 — Align + assemble

1. Extract avatar audio, **Whisper word-level transcribe** (`tools/video_captioner.py`).
   Verify brand-word spelling (whisper mis-hears product names — clean it).
2. **HeyGen dup check:** if the render repeated the script, trim to the first unique pass.
3. **Beat-lock:** pin every product-capture cut, caption, and PiP change to the actual
   second its words appear. Land cuts on sentence breaks.
4. **Assemble 9:16** (`tools/demo_video_composer.py`): avatar fullscreen hook → bottom-corner
   PiP over product capture for feature beats → karaoke captions bottom band → outro card.
   Zone map: disclosure top (hook only), PiP bottom-corner (never in caption band), captions
   bottom. Trend-bed ducked, loudness-normalized.

### Stage 5 — QC + export

- **Gate 2 — Layout QC:** `tools/broll_layout_qc.py` on every capture/b-roll asset → review
  contact sheets → fix anything with content under the PiP or in the caption band.
- **Gate 3 — Playback QC:** `tools/ffmpeg_qc.py` (stream/res/audio/duration/codec) **and**
  actually watch it — hook lands in 1.5s? captions synced? avatar not uncanny? product-capture
  proves the claim? No black frames?
- Export 9:16 master + platform variants.

## The one rule that overrides taste

If it looks polished/agency, it **failed** — it reads as an ad and stops converting. Curated
imperfection is the goal. When in doubt, make it feel more handheld, more real, less designed.
