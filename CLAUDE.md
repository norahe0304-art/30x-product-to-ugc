# 30x-product-to-ugc/
> L2 | 父级: 无(独立 skill,与 30x-web-to-video 平行、法典互斥)

一个产品进,一条 9:16 创作者 review 广告出。抢自 super-video-maker 的 38 条 UGC doctrine(扔掉失修的 API 层),焊上 proven 的 HeyGen 官方直连 + Nora 的 Playwright 采集 rig。反 agency:看起来像真人手机拍的才对。

成员清单
- `SKILL.md`: 主入口,5 阶段 + 3 证据门工作流(harvest → review 脚本 → HeyGen avatar + Playwright 录产品 → 9:16 装配 → QC)
- `rules/ugc-codex.md`: 哲学层法典,38 条手艺重指向竖屏 review,含 UGC 专属反 slop 黑名单
- `tools/heygen_submit.py`: **唯一新写**,取代失修的 heygen_client.py;官方 /v2/video/generate + talking_photo(proven);submit/poll/download/run;默认 preset 为占位符,需自行配置 HeyGen avatar/voice + 1080×1920
- `tools/*.py`: 11 个抢来的自足工具(captioner/compose/broll-qc/ffmpeg-qc/screen-rec/…),无一 import 烂掉的 heygen_client
- `tools/capture/`: Nora 的 Playwright 采集 rig(record-walkthrough.mjs + probe.mjs),四条实战坑已编码
- `reference/`: 抢来的 doctrine 文档(REFERENCE/FFMPEG_PLAYBOOK/WORKFLOW_EXAMPLES/REMOTION_VIDEO_GUIDE)

法则: 真实感 > 一致性(与 web-to-video 相反);钩子 1.5s 立住;产品录屏是证据非墙纸;头像入声轨披露。

[PROTOCOL]: 变更时更新此头部，然后检查 SKILL.md
