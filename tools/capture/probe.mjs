// Quick structural probe of caylent.com — no recording, just selector discovery.
import { chromium } from 'playwright';

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
await page.goto('https://caylent.com', { waitUntil: 'domcontentloaded', timeout: 60000 });
await page.waitForTimeout(4000);

const info = await page.evaluate(() => {
  const out = {};
  out.title = document.title;
  // Cookie banner candidates
  out.cookieish = [...document.querySelectorAll('[id*="cookie" i],[class*="cookie" i],[id*="consent" i],[class*="consent" i],[id*="onetrust" i],[id*="hs-eu" i]')]
    .slice(0, 10).map(e => ({ tag: e.tagName, id: e.id, cls: (e.className || '').toString().slice(0, 80), visible: e.offsetParent !== null }));
  // Headings
  out.h1 = [...document.querySelectorAll('h1')].map(e => e.textContent.trim().slice(0, 100));
  out.h2 = [...document.querySelectorAll('h2')].slice(0, 15).map(e => e.textContent.trim().slice(0, 80));
  // Nav links
  out.navLinks = [...document.querySelectorAll('nav a, header a')].slice(0, 40)
    .map(a => ({ text: a.textContent.trim().replace(/\s+/g, ' ').slice(0, 50), href: a.getAttribute('href') }))
    .filter(l => l.text);
  // CTA buttons
  out.ctas = [...document.querySelectorAll('a[class*="btn" i], a[class*="button" i], button')].slice(0, 15)
    .map(e => ({ text: e.textContent.trim().replace(/\s+/g, ' ').slice(0, 50), href: e.getAttribute?.('href') }));
  out.pageHeight = document.body.scrollHeight;
  return out;
});
console.log(JSON.stringify(info, null, 2));
await browser.close();
