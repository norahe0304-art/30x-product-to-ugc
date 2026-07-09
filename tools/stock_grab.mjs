// ============================================================
// stock_grab.mjs — headless Pexels 真人实拍素材抓取
// ------------------------------------------------------------
// 伪人判例 (2026-07-09): HeyGen 脸被雇主判死, UGC 人像层必须真人实拍。
// Pexels 免费可商用无署名。headless 搜索页, 从 DOM/网络里挖 .mp4 直链。
// 用法: node stock_grab.mjs "<query>" <outdir> [n]
// ============================================================
import { chromium } from "playwright";
import fs from "fs";

const q = process.argv[2] || "woman skincare mirror";
const outdir = process.argv[3] || ".";
const n = parseInt(process.argv[4] || "3", 10);

const browser = await chromium.launch({ headless: true });
const page = await browser.newPage({ viewport: { width: 1400, height: 1000 } });
const urls = new Set();
page.on("response", (r) => {
  const u = r.url();
  if (u.includes("videos.pexels.com") && u.includes(".mp4")) urls.add(u.split("?")[0]);
});
await page.goto(`https://www.pexels.com/search/videos/${encodeURIComponent(q)}/?orientation=portrait`,
  { waitUntil: "domcontentloaded", timeout: 60000 });
await page.waitForTimeout(5000);
for (let i = 0; i < 4; i++) { await page.mouse.wheel(0, 2500); await page.waitForTimeout(2000); }
// DOM 里的 <source>/<video> 链接也收
const domUrls = await page.evaluate(() =>
  [...document.querySelectorAll("video source, video")].map((e) => e.src).filter((s) => s.includes(".mp4")));
domUrls.forEach((u) => urls.add(u.split("?")[0]));
await browser.close();

const list = [...urls].slice(0, n * 3);
console.error(`[stock] ${q} → ${list.length} 条直链`);
fs.writeFileSync(`${outdir}/stock-urls.txt`, list.join("\n"));
console.log(JSON.stringify({ query: q, urls: list.slice(0, n * 3) }));
