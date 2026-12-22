const ORDER = { critical: 0, high: 1, medium: 2, low: 3 };
export function toMarkdown(r) {
  const x = r.extracted;
  const rows = [...r.findings].sort((a, b) => ORDER[a.severity] - ORDER[b.severity])
    .map((f) => `| ${f.id} | ${f.severity} | ${f.issue} | ${f.evidence.replace(/\|/g, '/')} | ${f.recommendation} | ${f.evidence_type}/${f.confidence} |`).join('\n');
  return `# Website Audit – ${r.final_url}

- Audit ID: ${r.audit_id} · Ngày: ${r.audited_at} · Agent: ${r.created_by} · Status: **${r.status}**
- Phạm vi: **chỉ 1 trang** (${r.scope}) – không phải audit toàn site
- HTTP ${r.http_status} · Server: ${r.server ?? 'n/a'} · robots: ${r.robots}
- PageSpeed: ${r.psi.skipped ? `**không đo** (${r.psi.reason})` : `${r.psi.strategy} ${JSON.stringify(r.psi.scores)} – ${r.psi.metricsText}`}
- Điểm cơ hội (WF02, 0–30): ${r.opportunity_score}

## Dữ liệu đo được
| Chỉ số | Giá trị |
|---|---|
| Title | ${x.title ?? '—'} |
| Meta description | ${x.description ?? '—'} |
| H1 | ${x.h1.join(' / ') || '—'} |
| Ảnh thiếu alt | ${x.imgNoAlt}/${x.imgCount} |
| Script / CSS | ${x.scriptCount} / ${x.stylesheetCount} |
| Form / tel / Zalo | ${x.formCount} / ${x.telLinks.length} / ${x.zalo ? 'có' : 'không'} |
| Số từ | ${x.wordCount} |
| WordPress | ${x.wordpress ? `có (theme: ${x.themes.join(', ') || '?'}; plugins: ${x.plugins.join(', ') || '?'})` : 'không phát hiện'} |
| Generator | ${x.generator ?? '—'} |

## Phát hiện
| ID | Mức | Vấn đề | Bằng chứng | Khuyến nghị | Loại/độ tin cậy |
|---|---|---|---|---|---|
${rows || '| — | — | Không phát hiện vấn đề tự động | — | — | — |'}

> Phát hiện tự động chỉ gồm kiểm tra kỹ thuật. Đánh giá định vị, UX và nội dung cần A04/chuyên gia bổ sung.
`;
}
