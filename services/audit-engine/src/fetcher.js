// Network layer: robots.txt-respecting fetch, sitemap discovery, and PageSpeed Insights v5.
const UA = 'ThietKeVIP-AuditBot/0.2 (+https://thietkevip.com)';

export function parseRobots(txt, pathname) {
  let applies = false;
  const dis = [];
  const sitemaps = [];
  for (const raw of txt.split(/\r?\n/)) {
    const line = raw.split('#')[0].trim();
    if (!line) continue;
    const [k, ...rest] = line.split(':');
    const v = rest.join(':').trim();
    if (/^sitemap$/i.test(k) && v) sitemaps.push(v);
    else if (/^user-agent$/i.test(k)) applies = v === '*' || /thietkevip/i.test(v);
    else if (applies && /^disallow$/i.test(k) && v) dis.push(v);
  }
  const blocked = dis.find((d) => pathname.startsWith(d));
  return { allowed: !blocked, note: blocked ? `Disallow ${blocked}` : 'allowed', sitemaps };
}

export async function robotsAllows(url, fetchImpl = fetch) {
  const u = new URL(url);
  try {
    const r = await fetchImpl(`${u.origin}/robots.txt`, { headers: { 'user-agent': UA }, signal: AbortSignal.timeout(10000) });
    if (!r.ok) return { allowed: true, note: `robots.txt HTTP ${r.status}`, sitemaps: [] };
    return parseRobots(await r.text(), u.pathname);
  } catch (e) {
    return { allowed: true, note: `robots.txt unreachable: ${e.message}`, sitemaps: [] };
  }
}

export function extractSitemapLocs(xml) {
  const isIndex = /<sitemapindex\b/i.test(xml);
  const locs = [...xml.matchAll(/<loc>\s*([\s\S]*?)\s*<\/loc>/gi)].map((m) => m[1].trim()).filter(Boolean);
  return { isIndex, locs };
}

export async function discoverSitemapUrls(originUrl, robotsSitemaps = [], maxUrls = 50, fetchImpl = fetch) {
  const origin = new URL(originUrl).origin;
  const candidates = robotsSitemaps.length
    ? robotsSitemaps
    : [`${origin}/wp-sitemap.xml`, `${origin}/sitemap_index.xml`, `${origin}/sitemap.xml`];
  const visitedMaps = new Set();
  const pageUrls = new Set();

  async function walk(mapUrl, depth) {
    if (depth > 2 || visitedMaps.has(mapUrl) || pageUrls.size >= maxUrls) return;
    visitedMaps.add(mapUrl);
    try {
      const r = await fetchImpl(mapUrl, { headers: { 'user-agent': UA }, signal: AbortSignal.timeout(15000) });
      if (!r.ok) return;
      const { isIndex, locs } = extractSitemapLocs(await r.text());
      if (isIndex) {
        for (const child of locs) await walk(child, depth + 1);
      } else {
        for (const loc of locs) {
          try {
            const u = new URL(loc);
            if (u.origin === origin && /^https?:$/.test(u.protocol)) {
              pageUrls.add(u.href);
              if (pageUrls.size >= maxUrls) break;
            }
          } catch {}
        }
      }
    } catch {}
  }

  for (const c of candidates) {
    await walk(c, 0);
    if (pageUrls.size > 0) break;
  }
  return { urls: [...pageUrls], sitemapsChecked: [...visitedMaps] };
}

export async function fetchPage(url, fetchImpl = fetch) {
  const t0 = Date.now();
  const r = await fetchImpl(url, { headers: { 'user-agent': UA }, redirect: 'follow', signal: AbortSignal.timeout(20000) });
  const html = await r.text();
  return { status: r.status, finalUrl: r.url || url, server: r.headers.get('server'), html, ttfbMsApprox: Date.now() - t0 };
}

export async function runPsi(url, strategy = 'mobile', key = process.env.PSI_API_KEY, fetchImpl = fetch) {
  if (!key) return { skipped: true, reason: 'PSI_API_KEY not set' };
  const q = new URLSearchParams({ url, strategy, key });
  for (const c of ['performance', 'seo', 'accessibility', 'best-practices']) q.append('category', c);
  const r = await fetchImpl(`https://www.googleapis.com/pagespeedonline/v5/runPagespeed?${q}`, { signal: AbortSignal.timeout(120000) });
  if (!r.ok) return { skipped: true, reason: `PSI HTTP ${r.status}` };
  const j = await r.json();
  const lr = j.lighthouseResult;
  const a = lr.audits;
  const scores = Object.fromEntries(Object.entries(lr.categories).map(([k, v]) => [k, Math.round(v.score * 100)]));
  const m = (id) => a[id]?.displayValue ?? 'n/a';
  const num = (id) => (typeof a[id]?.numericValue === 'number' ? a[id].numericValue : null);
  const metrics = {
    lcpMs: num('largest-contentful-paint'),
    cls: num('cumulative-layout-shift'),
    tbtMs: num('total-blocking-time'),
    fcpMs: num('first-contentful-paint'),
  };
  return {
    strategy,
    scores,
    metrics,
    metricsText: `LCP ${m('largest-contentful-paint')}, CLS ${m('cumulative-layout-shift')}, TBT ${m('total-blocking-time')}, FCP ${m('first-contentful-paint')}`,
    fetchedAt: lr.fetchTime,
  };
}
