const ORDER = { critical: 0, high: 1, medium: 2, low: 3 };
const esc = (s) => String(s ?? '').replace(/\|/g, '/').replace(/\r?\n/g, ' ');

export function toMarkdown(r) {
  const x = r.extracted;
  const rows = [...r.findings].sort((a, b) => ORDER[a.severity] - ORDER[b.severity])
    .map((f) => `| ${f.id} | ${f.severity} | ${esc(f.issue)} | ${esc(f.evidence)} | ${esc(f.recommendation)} | ${f.evidence_type}/${f.confidence} |`).join('\n');
  return `# Website Audit – ${r.final_url}

- Audit ID: ${r.audit_id} · Ngày: ${r.audited_at} · Agent: ${r.created_by} · Status: **${r.status}**
- Phạm vi: **chỉ 1 trang** (${r.scope}) – không phải audit toàn site
- HTTP ${r.http_status} · Server: ${r.server ?? 'n/a'} · robots: ${r.robots}
- PageSpeed: ${r.psi.skipped ? `**không đo** (${r.psi.reason})` : `${r.psi.strategy} ${JSON.stringify(r.psi.scores)} – ${r.psi.metricsText}`}
- Điểm cơ hội (WF02, 0–30): ${r.opportunity_score}

## Dữ liệu đo được
| Chỉ số | Giá trị |
|---|---|
| Title | ${esc(x.title ?? '—')} |
| Meta description | ${esc(x.description ?? '—')} |
| H1 | ${esc(x.h1.join(' / ') || '—')} |
| Ảnh thiếu alt | ${x.imgNoAlt}/${x.imgCount} |
| Script / CSS | ${x.scriptCount} / ${x.stylesheetCount} |
| Form / tel / Zalo | ${x.formCount} / ${x.telLinks.length} / ${x.zalo ? 'có' : 'không'} |
| Số từ | ${x.wordCount} |
| WordPress | ${x.wordpress ? `có (theme: ${x.themes.join(', ') || '?'}; plugins: ${x.plugins.join(', ') || '?'})` : 'không phát hiện'} |
| Generator | ${esc(x.generator ?? '—')} |

## Phát hiện
| ID | Mức | Vấn đề | Bằng chứng | Khuyến nghị | Loại/độ tin cậy |
|---|---|---|---|---|---|
${rows || '| — | — | Không phát hiện vấn đề tự động | — | — | — |'}

> Phát hiện tự động chỉ gồm kiểm tra kỹ thuật. Đánh giá định vị, UX và nội dung cần A04/chuyên gia bổ sung.
`;
}

export function toSiteMarkdown(s) {
  const pageRows = s.pages.map((p) => {
    const perf = p.psi && !p.psi.skipped ? p.psi.scores.performance : 'n/a';
    const seo = p.psi && !p.psi.skipped ? p.psi.scores.seo : 'n/a';
    const a11y = p.psi && !p.psi.skipped ? p.psi.scores.accessibility : 'n/a';
    const lcp = p.psi && !p.psi.skipped && typeof p.psi.metrics?.lcpMs === 'number'
      ? `${(p.psi.metrics.lcpMs / 1000).toFixed(1)}s` : 'n/a';
    const highCnt = p.findings.filter((f) => f.severity === 'high' || f.severity === 'critical').length;
    const path = (() => { try { return new URL(p.final_url).pathname; } catch { return p.url; } })();
    return `| ${esc(path)} | ${p.http_status} | ${perf} | ${lcp} | ${seo} | ${a11y} | ${p.extracted.formCount} | ${p.extracted.h1.length} | ${p.findings.length} (${highCnt} high+) |`;
  }).join('\n');

  const aggMap = new Map();
  for (const p of s.pages) {
    const path = (() => { try { return new URL(p.final_url).pathname; } catch { return p.url; } })();
    for (const f of p.findings) {
      if (!aggMap.has(f.id)) aggMap.set(f.id, { ...f, pages: [] });
      aggMap.get(f.id).pages.push(path);
    }
  }
  const aggRows = [...aggMap.values()]
    .sort((a, b) => ORDER[a.severity] - ORDER[b.severity] || b.pages.length - a.pages.length)
    .map((f) => `| ${f.id} | ${f.severity} | ${esc(f.issue)} | ${f.pages.length}/${s.pages.length} trang (${esc(f.pages.slice(0, 5).join(', '))}${f.pages.length > 5 ? ', …' : ''}) | ${esc(f.recommendation)} |`)
    .join('\n');

  return `# Multi-Page Website Audit – ${s.origin}

- Audit ID: ${s.audit_id} · Ngày: ${s.audited_at} · Agent: ${s.created_by} · Status: **${s.status}**
- Phạm vi: **${s.pages.length}/${s.sitemap_urls_found} URL từ sitemap** (chế độ \`${s.scope}\`; ${s.pages_with_psi}/${s.pages.length} trang đo PSI \`${s.strategy}\`)
- Điểm cơ hội tổng hợp (WF02, 0–30): **${s.opportunity_score}**
- Sitemaps đã kiểm tra: ${s.sitemaps_checked.join(', ') || 'none'}

## Tổng hợp từng trang
| Đường dẫn | HTTP | Perf | LCP | SEO | A11y | Form | H1 | Findings |
|---|---:|---:|---:|---:|---:|---:|---:|---|
${pageRows}

## Tổng hợp phát hiện toàn site
| ID | Mức | Vấn đề | Phạm vi ảnh hưởng | Khuyến nghị |
|---|---|---|---|---|
${aggRows || '| — | — | Không có phát hiện tự động | — | — |'}

> Số liệu hiệu năng chỉ báo cáo cho trang đã đo thật qua PageSpeed Insights API; không suy diễn cho trang chưa đo.
`;
}
