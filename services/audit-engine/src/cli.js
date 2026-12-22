#!/usr/bin/env node
// Usage:
//   Single page: node src/cli.js <http(s)://url> [--strategy mobile|desktop] [--out dir]
//   Sitemap:     node src/cli.js <http(s)://url> --sitemap [--max-pages 20] [--psi-limit 5] [--delay-ms 300] [--strategy mobile|desktop] [--out dir]
import { mkdir, writeFile } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import { robotsAllows, discoverSitemapUrls, fetchPage, runPsi } from './fetcher.js';
import { extract, findings, opportunityScore } from './analyze.js';
import { toMarkdown, toSiteMarkdown } from './report.js';

const args = process.argv.slice(2);
const url = args[0];
const flagVal = (name, def) => (args.includes(name) ? args[args.indexOf(name) + 1] : def);
const outDir = flagVal('--out', 'out');
const strategy = flagVal('--strategy', 'mobile');
const isSitemap = args.includes('--sitemap');
const maxPages = Number(flagVal('--max-pages', '20'));
const psiLimit = Number(flagVal('--psi-limit', '5'));
const delayMs = Number(flagVal('--delay-ms', '300'));
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

if (!url || !/^https?:\/\//.test(url)) {
  console.error('Usage: node src/cli.js <http(s)://url> [--sitemap] [--max-pages N] [--psi-limit N] [--strategy mobile|desktop] [--out dir]');
  process.exit(2);
}

async function auditOne(targetUrl, withPsi) {
  const robots = await robotsAllows(targetUrl);
  if (!robots.allowed) return { url: targetUrl, skipped: true, reason: `robots.txt: ${robots.note}` };
  const page = await fetchPage(targetUrl);
  const psi = withPsi
    ? await runPsi(page.finalUrl, strategy).catch((e) => ({ skipped: true, reason: e.message }))
    : { skipped: true, reason: 'psi-limit reached' };
  const x = extract(page.html, page.finalUrl);
  const f = findings(x, { finalUrl: page.finalUrl, psi: psi.skipped ? null : psi });
  const auditedAt = new Date().toISOString();
  return {
    schema: 'audit_report/v1',
    audit_id: createHash('sha256').update(page.finalUrl + auditedAt.slice(0, 10)).digest('hex').slice(0, 16),
    url: targetUrl,
    final_url: page.finalUrl,
    http_status: page.status,
    server: page.server,
    audited_at: auditedAt,
    scope: 'single_page',
    robots: robots.note,
    psi,
    extracted: x,
    findings: f,
    opportunity_score: opportunityScore(f),
    created_by: 'A03',
    status: 'needs_review',
  };
}

await mkdir(outDir, { recursive: true });

if (!isSitemap) {
  const robots = await robotsAllows(url);
  if (!robots.allowed) { console.error(`Blocked by robots.txt: ${robots.note}`); process.exit(3); }
  let report;
  try { report = await auditOne(url, true); } catch (e) { console.error(`Fetch failed: ${e.message}`); process.exit(4); }
  const fu = new URL(report.final_url);
  const slug = fu.pathname.replace(/[^a-z0-9]+/gi, '-').replace(/^-|-$/g, '') || 'home';
  const base = `${outDir}/${fu.host}_${slug}_${strategy}_${report.audited_at.slice(0, 10)}`;
  await writeFile(`${base}.json`, JSON.stringify(report, null, 2));
  await writeFile(`${base}.md`, toMarkdown(report));
  console.log(JSON.stringify({ out: base, findings: report.findings.length, opportunity_score: report.opportunity_score, psi: report.psi.skipped ? report.psi.reason : report.psi.scores }));
} else {
  const rootRobots = await robotsAllows(url);
  const disc = await discoverSitemapUrls(url, rootRobots.sitemaps, maxPages);
  const targets = disc.urls.length ? disc.urls : [url];
  const pages = [];
  const errors = [];
  let psiDone = 0;
  for (let i = 0; i < targets.length; i++) {
    const t = targets[i];
    try {
      const res = await auditOne(t, psiDone < psiLimit);
      if (res.skipped) errors.push(res);
      else {
        if (res.psi && !res.psi.skipped) psiDone++;
        pages.push(res);
      }
    } catch (e) {
      errors.push({ url: t, error: e.message });
    }
    if (i < targets.length - 1 && delayMs > 0) await sleep(delayMs);
  }
  const origin = new URL(url).origin;
  const host = new URL(url).host;
  const auditedAt = new Date().toISOString();
  const allFindings = pages.flatMap((p) => p.findings);
  const uniqueHighIds = new Set(allFindings.filter((f) => f.severity === 'high' || f.severity === 'critical').map((f) => f.id));
  const summary = {
    schema: 'site_audit_report/v1',
    audit_id: createHash('sha256').update(`${origin}|site|${auditedAt.slice(0, 10)}`).digest('hex').slice(0, 16),
    origin,
    audited_at: auditedAt,
    scope: disc.urls.length >= maxPages ? `sitemap_subset_max_${maxPages}` : 'sitemap_all_discovered',
    strategy,
    sitemaps_checked: disc.sitemapsChecked,
    sitemap_urls_found: disc.urls.length,
    pages_audited: pages.length,
    pages_with_psi: psiDone,
    errors,
    opportunity_score: Math.min(30, uniqueHighIds.size * 10),
    created_by: 'A03',
    status: 'needs_review',
    pages,
  };
  const base = `${outDir}/${host}_site_${strategy}_${auditedAt.slice(0, 10)}`;
  await writeFile(`${base}.json`, JSON.stringify(summary, null, 2));
  await writeFile(`${base}.md`, toSiteMarkdown(summary));
  console.log(JSON.stringify({ out: base, pages: pages.length, psi: psiDone, errors: errors.length, opportunity_score: summary.opportunity_score }));
}
