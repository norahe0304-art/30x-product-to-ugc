// ============================================================
// meta_swipe.mjs — headless Meta Ad Library 爆款抓取器
// ------------------------------------------------------------
// Stage 1.5 Meta swipe 的自动化: 给 query, headless 拉广告库(按曝光降序/视频),
// 拦截 GraphQL 响应, 抓每条广告的 video 直链 + 文案 + 变体数(collation_count=
// "N ads use this creative"=规模化赢家信号)。产出 meta-swipe.json。
// 全 headless, 不占屏, 可规模化。Meta Ad Library 公开无需登录。
//
// 用法: node meta_swipe.mjs "<query>" <out.json> [maxAds]
// 需在带 playwright 的目录跑(或设 NODE_PATH)。
// ============================================================
import { chromium } from "playwright";

const query = process.argv[2] || "skincare app";
const outPath = process.argv[3] || "meta-swipe.json";
const maxAds = parseInt(process.argv[4] || "24", 10);

const UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 " +
           "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36";

const URL = "https://www.facebook.com/ads/library/?active_status=active&ad_type=all" +
  "&country=US&media_type=video&search_type=keyword_unordered" +
  `&q=${encodeURIComponent(query)}` +
  "&sort_data[mode]=total_impressions&sort_data[direction]=desc";

const ads = new Map();  // key: video url, val: ad meta

function walk(node, onAd) {
  if (!node || typeof node !== "object") return;
  if (Array.isArray(node)) { node.forEach((n) => walk(n, onAd)); return; }
  // 广告快照: 有 videos 数组且带 video url
  if (node.snapshot && node.snapshot.videos && Array.isArray(node.snapshot.videos)) {
    onAd(node);
  }
  for (const k of Object.keys(node)) walk(node[k], onAd);
}

function collect(json) {
  walk(json, (ad) => {
    const s = ad.snapshot || {};
    for (const v of s.videos || []) {
      const url = v.video_hd_url || v.video_sd_url;
      if (!url || ads.has(url)) continue;
      ads.set(url, {
        page_name: s.page_name || ad.page_name || null,
        body: (s.body && s.body.text) ? s.body.text.slice(0, 300) : null,
        link_url: s.link_url || null,
        cta: s.cta_text || null,
        collation_count: ad.collation_count || ad.collationCount || null,  // 变体数=赢家信号
        ad_archive_id: ad.ad_archive_id || ad.adArchiveID || null,
        video_url: url,
        preview_image: v.video_preview_image_url || null,
      });
    }
  });
}

const browser = await chromium.launch({ headless: true });
const ctx = await browser.newContext({ userAgent: UA, viewport: { width: 1400, height: 1000 } });
const page = await ctx.newPage();

page.on("response", async (resp) => {
  const ct = resp.headers()["content-type"] || "";
  if (!ct.includes("json") && !resp.url().includes("/graphql")) return;
  try {
    const txt = await resp.text();
    if (!txt.includes("video_sd_url") && !txt.includes("video_hd_url")) return;
    // Meta 的 GraphQL 有时是多行 JSON 流
    for (const line of txt.split("\n")) {
      const t = line.trim();
      if (!t.startsWith("{")) continue;
      try { collect(JSON.parse(t)); } catch {}
    }
  } catch {}
});

console.error(`[meta_swipe] loading: ${query}`);
await page.goto(URL, { waitUntil: "domcontentloaded", timeout: 60000 });
await page.waitForTimeout(6000);
// 滚动加载更多 + 触发视频数据
for (let i = 0; i < 8 && ads.size < maxAds; i++) {
  await page.mouse.wheel(0, 4000);
  await page.waitForTimeout(2500);
}
await page.screenshot({ path: outPath.replace(/\.json$/, "-page.png") }).catch(() => {});
await browser.close();

const list = [...ads.values()]
  .sort((a, b) => (b.collation_count || 0) - (a.collation_count || 0))
  .slice(0, maxAds);
const fs = await import("fs");
fs.writeFileSync(outPath, JSON.stringify({ query, count: list.length, ads: list }, null, 2));
console.error(`[meta_swipe] 抓到 ${list.length} 条(总 ${ads.size})→ ${outPath}`);
for (const a of list.slice(0, 8)) {
  console.error(`  · ${a.page_name || "?"} | 变体×${a.collation_count || "?"} | ${(a.body || "").slice(0, 50).replace(/\n/g, " ")}`);
}
