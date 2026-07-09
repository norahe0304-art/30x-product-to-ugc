// ============================================================
// Caylent.com 走查录制脚本 — playwright-recording skill 测试
// 叙事: 首页 hero → What We Do 服务区 → Customer Stories
//        → Generative AI 详情页 → 回到首页 CTA
// 输出: recordings/*.webm (1920x1080) + 每个叙事节拍的时间戳
// ============================================================
import { chromium } from 'playwright';
import * as fs from 'fs';

const beats = [];
let t0 = 0;
const mark = (name) => {
  const t = (Date.now() - t0) / 1000;
  beats.push({ name, t: +t.toFixed(2) });
  console.log(`[beat] ${t.toFixed(2)}s  ${name}`);
};

// ---- 弹窗清理: 先点 Accept, 再注入 CSS 双保险隐藏 ----
async function killPopups(page) {
  await page.addStyleTag({
    content: `
      #hs-eu-cookie-confirmation,
      #hs-banner-parent,
      [id*="hs-eu-cookie"],
      #hubspot-messages-iframe-container,
      [class*="cookie-banner"] { display: none !important; visibility: hidden !important; }
      ::-webkit-scrollbar { display: none; }
      html { scrollbar-width: none; }
    `,
  }).catch(() => {});
  try {
    const btn = page.locator('#hs-eu-confirmation-button-group button', { hasText: 'Accept' }).first();
    if (await btn.isVisible({ timeout: 300 })) await btn.click({ timeout: 500 });
  } catch { /* banner 已被 CSS 隐藏, 无碍 */ }
}

// ---- 类人平滑滚动: rAF 缓动到目标元素/位置 ----
async function smoothScrollTo(page, target, ms = 2200) {
  await page.evaluate(async ({ target, ms }) => {
    const el = target.startsWith('@') ? null : document.querySelector(target);
    let destY;
    if (el) {
      destY = el.getBoundingClientRect().top + window.scrollY - 120;
    } else {
      destY = parseFloat(target.slice(1)); // "@2400" 绝对像素
    }
    const startY = window.scrollY;
    const dist = destY - startY;
    const ease = (x) => (x < 0.5 ? 2 * x * x : 1 - Math.pow(-2 * x + 2, 2) / 2);
    await new Promise((done) => {
      const start = performance.now();
      const step = (now) => {
        const p = Math.min((now - start) / ms, 1);
        window.scrollTo(0, startY + dist * ease(p));
        p < 1 ? requestAnimationFrame(step) : done();
      };
      requestAnimationFrame(step);
    });
  }, { target, ms });
}

// 通过 h2 文本找到区块并平滑滚到它
async function scrollToHeading(page, text, ms = 2200) {
  const y = await page.evaluate((text) => {
    const h = [...document.querySelectorAll('h2')].find((e) => e.textContent.includes(text));
    return h ? h.getBoundingClientRect().top + window.scrollY - 140 : null;
  }, text);
  if (y !== null) await smoothScrollTo(page, `@${y}`, ms);
}

async function record() {
  const browser = await chromium.launch();
  const context = await browser.newContext({
    viewport: { width: 1920, height: 1080 },
    recordVideo: { dir: './recordings', size: { width: 1920, height: 1080 } },
  });
  const page = await context.newPage();
  t0 = Date.now(); // 录像大致从首个页面帧开始

  // ---- Beat 1: 首页 hero (含 cookie 清理) ----
  await page.goto('https://caylent.com', { waitUntil: 'domcontentloaded', timeout: 60000 });
  await killPopups(page);
  await page.waitForTimeout(1200);
  await killPopups(page); // banner 延迟弹出的兜底
  mark('hero');
  await page.waitForTimeout(6000);

  // ---- Beat 2: What We Do 服务区 ----
  mark('scroll-to-services');
  await scrollToHeading(page, 'What We Do', 2400);
  mark('services');
  await page.waitForTimeout(4200);
  // 缓慢下移浏览服务卡片
  await page.evaluate(() => window.scrollBy({ top: 500, behavior: 'smooth' }));
  await page.waitForTimeout(2600);

  // ---- Beat 3: Customer Stories ----
  mark('scroll-to-stories');
  await scrollToHeading(page, 'Customer Stories', 2400);
  mark('stories');
  await page.waitForTimeout(4500);
  await page.evaluate(() => window.scrollBy({ top: 450, behavior: 'smooth' }));
  await page.waitForTimeout(2500);

  // ---- Beat 4: Generative AI 详情页 ----
  mark('nav-genai');
  await page.goto('https://caylent.com/generative-ai-aws', { waitUntil: 'domcontentloaded', timeout: 60000 });
  await killPopups(page);
  await page.waitForTimeout(800);
  mark('genai');
  await page.waitForTimeout(4500);
  await smoothScrollTo(page, '@900', 2600);
  await page.waitForTimeout(2800);
  await smoothScrollTo(page, '@1900', 2600);
  await page.waitForTimeout(2800);

  // ---- Beat 5: 回首页 CTA ----
  mark('nav-home');
  await page.goto('https://caylent.com', { waitUntil: 'domcontentloaded', timeout: 60000 });
  await killPopups(page);
  await page.waitForTimeout(800);
  await scrollToHeading(page, "Let's Evolve Together", 2800);
  mark('cta');
  await page.waitForTimeout(6000);
  mark('end');

  await context.close();
  const videoPath = await page.video().path();
  await browser.close();

  fs.writeFileSync('./recordings/beats.json', JSON.stringify({ videoPath, beats }, null, 2));
  console.log(`\nRecording saved: ${videoPath}`);
}

record().catch((e) => { console.error(e); process.exit(1); });
