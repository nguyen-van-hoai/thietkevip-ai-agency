#!/usr/bin/env node
// Usage: node src/cli.js <url> [--out dir]
import { mkdir, writeFile } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import { robotsAllows, fetchPage, runPsi } from './fetcher.js';
import { extract, findings, opportunityScore } from './analyze.js';
import { toMarkdown } from './report.js';

const args = process.argv.slice(2);
const url = args[0];
const outDir = args.includes('--out') ? args[args.indexOf('--out') + 1] : 'out';
if (!url || !/^https?:\/\//.test(url)) { console.error('Usage: node src/cli.js <http(s)://url> [--out dir]'); process.exit(2); }

const robots = await robotsAllows(url);
if (!robots.allowed) { console.error(`Blocked by robots.txt: ${robots.note}`); process.exit(3); }
let page;
try { page = await fetchPage(url); } catch (e) { console.error(`Fetch failed: ${e.message}`); process.exit(4); }
const psi = await runPsi(page.finalUrl).catch((e) => ({ skipped: true, reason: e.message }));
const x = extract(page.html, page.finalUrl);
const f = findings(x, { finalUrl: page.finalUrl, psi: psi.skipped ? null : psi });
const auditedAt = new Date().toISOString();
const report = {
  schema: 'audit_report/v1', audit_id: createHash('sha256').update(page.finalUrl + auditedAt.slice(0, 10)).digest('hex').slice(0, 16),
  url, final_url: page.finalUrl, http_status: page.status, server: page.server, audited_at: auditedAt,
  scope: 'single_page', robots: robots.note, psi, extracted: x, findings: f,
  opportunity_score: opportunityScore(f), created_by: 'A03', status: 'needs_review',
};
await mkdir(outDir, { recursive: true });
const fu = new URL(page.finalUrl);
const slug = fu.pathname.replace(/[^a-z0-9]+/gi, '-').replace(/^-|-$/g, '') || 'home';
const base = `${outDir}/${fu.host}_${slug}_${auditedAt.slice(0, 10)}`;
await writeFile(`${base}.json`, JSON.stringify(report, null, 2));
await writeFile(`${base}.md`, toMarkdown(report));
console.log(JSON.stringify({ out: base, findings: f.length, opportunity_score: report.opportunity_score, psi: psi.skipped ? psi.reason : psi.scores }));
