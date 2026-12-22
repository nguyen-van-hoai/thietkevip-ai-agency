import { test } from 'node:test';
import assert from 'node:assert/strict';
import { extract, findings, opportunityScore } from '../src/analyze.js';
import { robotsAllows } from '../src/fetcher.js';
import { toMarkdown } from '../src/report.js';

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

test('no PSI data => no fabricated Lighthouse findings', () => {
  const f = findings(extract(BAD, 'https://x/'), {});
  assert.ok(!ids(f).some((i) => i.startsWith('PSI-')));
});

test('PSI low scores produce findings', () => {
  const f = findings(extract(GOOD, 'https://abc.vn/'), { psi: { strategy: 'mobile', scores: { performance: 25, seo: 95 }, metricsText: 'LCP 6 s' } });
  assert.deepEqual(ids(f).filter((i) => i.startsWith('PSI-')), ['PSI-PERFORMANCE']);
});

test('robots.txt disallow respected; fetch failure tolerated', async () => {
  const fake = async () => ({ ok: true, text: async () => 'User-agent: *\nDisallow: /private/' });
  assert.equal((await robotsAllows('https://x.vn/private/a', fake)).allowed, false);
  assert.equal((await robotsAllows('https://x.vn/public', fake)).allowed, true);
  const boom = async () => { throw new Error('timeout'); };
  assert.equal((await robotsAllows('https://x.vn/', boom)).allowed, true);
});
