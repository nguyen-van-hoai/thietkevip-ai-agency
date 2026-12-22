import { test } from 'node:test';
import assert from 'node:assert/strict';
import { extract, findings, opportunityScore } from '../src/analyze.js';
import { robotsAllows, extractSitemapLocs, discoverSitemapUrls } from '../src/fetcher.js';
import { toMarkdown, toSiteMarkdown } from '../src/report.js';

const GOOD = `<html lang="vi"><head><title>Công ty ABC – Vật liệu xây dựng tại TP.HCM</title>
<meta name="description" content="Mô tả"><meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="canonical" href="https://abc.vn/"><script type="application/ld+json">{}</script></head>
<body><h1>Vật liệu XD</h1><img src="a.jpg" alt="Kho"><form></form><a href="tel:0900">Gọi</a> © 2026</body></html>`;
const BAD = `<html><head></head><body><h2>x</h2><img src="a"><img src="b"> Copyright 2019</body></html>`;
const ids = (f) => f.map((x) => x.id);

test('normal input: good page produces no high findings', () => {
  const f = findings(extract(GOOD, 'https://abc.vn/'), { finalUrl: 'https://abc.vn/', currentYear: 2026 });
  assert.equal(f.filter((x) => ['high', 'critical'].includes(x.severity)).length, 0);
  assert.equal(opportunityScore(f), 0);
});

test('bad page: detects missing title, viewport, h1, alt, contact, stale copyright, http', () => {
  const f = findings(extract(BAD, 'http://old.vn/'), { finalUrl: 'http://old.vn/', currentYear: 2026 });
  for (const id of ['SEO-TITLE-MISSING', 'MOB-VIEWPORT', 'SEO-H1-MISSING', 'A11Y-IMG-ALT', 'CRO-NO-CONTACT', 'TECH-STALE-COPYRIGHT', 'SEC-NO-HTTPS', 'A11Y-LANG'])
    assert.ok(ids(f).includes(id), id);
  assert.equal(opportunityScore(f), 30);
});

test('every finding has required evidence fields (MP WF03)', () => {
  const f = findings(extract(BAD, 'http://old.vn/'), { finalUrl: 'http://old.vn/' });
  for (const x of f) for (const k of ['issue', 'evidence', 'severity', 'impact', 'recommendation', 'complexity', 'confidence', 'evidence_type'])
    assert.ok(x[k], `${x.id} missing ${k}`);
});

test('invalid / empty input does not throw', () => {
  assert.doesNotThrow(() => findings(extract('', 'not a url'), {}));
  assert.doesNotThrow(() => findings(extract('<<<>>><h1', 'https://x/'), {}));
});

test('malicious input: script content is not counted as text, markdown pipes escaped', () => {
  const html = `<title>t</title><script>${'word '.repeat(1000)}</script><h1>a|b</h1>`;
  const x = extract(html, 'https://x.vn/');
  assert.ok(x.wordCount < 10);
  const md = toMarkdown({ audit_id: '1', final_url: 'https://x.vn/', audited_at: 'now', created_by: 'A03', status: 'needs_review', scope: 'single_page', http_status: 200, server: null, robots: 'allowed', psi: { skipped: true, reason: 'none' }, opportunity_score: 0, extracted: x, findings: [{ id: 'T', severity: 'low', issue: 'i', evidence: 'a|b', recommendation: 'r', evidence_type: 'measured', confidence: 'high' }] });
  assert.ok(md.includes('a/b'));
});

test('no PSI data => no fabricated Lighthouse or CWV findings', () => {
  const f = findings(extract(BAD, 'https://x/'), {});
  assert.ok(!ids(f).some((i) => i.startsWith('PSI-') || i.startsWith('CWV-')));
});

test('PSI low scores and poor CWV metrics (LCP > 4s, CLS > 0.25, TBT > 600ms) produce findings', () => {
  const f = findings(extract(GOOD, 'https://abc.vn/'), {
    psi: {
      strategy: 'mobile',
      scores: { performance: 79, seo: 100 },
      metrics: { lcpMs: 5200, cls: 0.3, tbtMs: 700, fcpMs: 1700 },
      metricsText: 'LCP 5.2 s, CLS 0.3, TBT 700 ms, FCP 1.7 s',
    },
  });
  for (const id of ['CWV-LCP-POOR', 'CWV-CLS-POOR', 'CWV-TBT-POOR']) assert.ok(ids(f).includes(id), id);
  assert.equal(opportunityScore(f), 30);
});

test('robots.txt disallow and sitemap extraction respected; fetch failure tolerated', async () => {
  const fake = async () => ({ ok: true, text: async () => 'User-agent: *\nDisallow: /private/\nSitemap: https://x.vn/wp-sitemap.xml' });
  const r1 = await robotsAllows('https://x.vn/private/a', fake);
  assert.equal(r1.allowed, false);
  assert.deepEqual(r1.sitemaps, ['https://x.vn/wp-sitemap.xml']);
  assert.equal((await robotsAllows('https://x.vn/public', fake)).allowed, true);
  const boom = async () => { throw new Error('timeout'); };
  assert.equal((await robotsAllows('https://x.vn/', boom)).allowed, true);
});

test('sitemap index & urlset discovery deduplicates and filters cross-origin', async () => {
  const idx = `<sitemapindex><sitemap><loc>https://x.vn/sub.xml</loc></sitemap></sitemapindex>`;
  const sub = `<urlset><url><loc>https://x.vn/</loc></url><url><loc>https://x.vn/</loc></url><url><loc>https://evil.com/</loc></url><url><loc>https://x.vn/a/</loc></url></urlset>`;
  assert.equal(extractSitemapLocs(idx).isIndex, true);
  const fake = async (u) => ({ ok: true, text: async () => (u.includes('sub.xml') ? sub : idx) });
  const res = await discoverSitemapUrls('https://x.vn', ['https://x.vn/wp-sitemap.xml'], 10, fake);
  assert.deepEqual(res.urls, ['https://x.vn/', 'https://x.vn/a/']);
});

test('site markdown summary aggregates findings accurately', () => {
  const p = { final_url: 'https://x.vn/a/', http_status: 200, psi: { skipped: true }, extracted: { formCount: 0, h1: ['Hi'] }, findings: [{ id: 'CRO-NO-FORM', severity: 'medium', issue: 'No form', recommendation: 'Add form' }] };
  const md = toSiteMarkdown({ audit_id: 's1', origin: 'https://x.vn', audited_at: '2026-12-22', created_by: 'A03', status: 'needs_review', scope: 'sitemap_all_discovered', strategy: 'mobile', sitemaps_checked: [], sitemap_urls_found: 1, pages_with_psi: 0, opportunity_score: 0, pages: [p] });
  assert.ok(md.includes('CRO-NO-FORM') && md.includes('1/1 trang'));
});
