// Network layer: robots.txt-respecting fetch + optional PageSpeed Insights.
const UA = 'ThietKeVIP-AuditBot/0.1 (+https://thietkevip.com)';

export async function robotsAllows(url, fetchImpl = fetch) {
  const u = new URL(url);
  try {
    const r = await fetchImpl(`${u.origin}/robots.txt`, { headers: { 'user-agent': UA }, signal: AbortSignal.timeout(10000) });
    if (!r.ok) return { allowed: true, note: `robots.txt HTTP ${r.status}` };
    const txt = await r.text();
    let applies = false; const dis = [];
    for (const raw of txt.split(/\r?\n/)) {
      const line = raw.split('#')[0].trim(); if (!line) continue;
      const [k, ...rest] = line.split(':'); const v = rest.join(':').trim();
      if (/^user-agent$/i.test(k)) applies = v === '*' || /thietkevip/i.test(v);
      else if (applies && /^disallow$/i.test(k) && v) dis.push(v);
    }
    const blocked = dis.find((d) => u.pathname.startsWith(d));
    return { allowed: !blocked, note: blocked ? `Disallow ${blocked}` : 'allowed' };
  } catch (e) { return { allowed: true, note: `robots.txt unreachable: ${e.message}` }; }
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
  const j = await r.json(); const lr = j.lighthouseResult; const a = lr.audits;
  const scores = Object.fromEntries(Object.entries(lr.categories).map(([k, v]) => [k, Math.round(v.score * 100)]));
  const m = (id) => a[id]?.displayValue ?? 'n/a';
  return { strategy, scores, metricsText: `LCP ${m('largest-contentful-paint')}, CLS ${m('cumulative-layout-shift')}, TBT ${m('total-blocking-time')}, FCP ${m('first-contentful-paint')}`, fetchedAt: lr.fetchTime };
}
