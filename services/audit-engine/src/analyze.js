// Pure HTML & CWV analysis for A03 Website Audit Agent. No network. Deterministic.
// Every finding: {id, dimension, issue, evidence, severity, impact, recommendation, complexity, confidence, evidence_type}

const strip = (s) => s.replace(/<[^>]+>/g, ' ').replace(/&nbsp;/g, ' ').replace(/\s+/g, ' ').trim();
const all = (re, s) => [...s.matchAll(re)];

export function extract(html, baseUrl) {
  const body = html.replace(/<script[\s\S]*?<\/script>/gi, '').replace(/<style[\s\S]*?<\/style>/gi, '');
  const metaContent = (name) => {
    const m = html.match(new RegExp(`<meta[^>]+(?:name|property)=["']${name}["'][^>]*>`, 'i'));
    if (!m) return null;
    const c = m[0].match(/content=["']([^"']*)["']/i);
    return c ? c[1] : '';
  };
  const imgs = all(/<img\b[^>]*>/gi, html).map((m) => m[0]);
  const links = all(/<a\b[^>]*href=["']([^"'#]+)["']/gi, html).map((m) => m[1]);
  let host = null;
  try { host = new URL(baseUrl).host; } catch {}
  const internal = new Set(), external = new Set();
  for (const l of links) {
    try {
      const u = new URL(l, baseUrl);
      if (!/^https?:$/.test(u.protocol)) continue;
      (u.host === host ? internal : external).add(u.origin + u.pathname);
    } catch {}
  }
  return {
    title: (html.match(/<title[^>]*>([\s\S]*?)<\/title>/i) || [])[1]?.trim() ?? null,
    description: metaContent('description'),
    viewport: metaContent('viewport'),
    robotsMeta: metaContent('robots'),
    ogTitle: metaContent('og:title'),
    generator: metaContent('generator'),
    canonical: (html.match(/<link[^>]+rel=["']canonical["'][^>]*href=["']([^"']+)["']/i) || [])[1] ?? null,
    lang: (html.match(/<html[^>]*\blang=["']([^"']+)["']/i) || [])[1] ?? null,
    h1: all(/<h1\b[^>]*>([\s\S]*?)<\/h1>/gi, html).map((m) => strip(m[1])),
    h2Count: all(/<h2\b/gi, html).length,
    imgCount: imgs.length,
    imgNoAlt: imgs.filter((t) => !/\balt=["'][^"']+["']/i.test(t)).length,
    scriptCount: all(/<script\b/gi, html).length,
    stylesheetCount: all(/rel=["']stylesheet["']/gi, html).length,
    formCount: all(/<form\b/gi, html).length,
    jsonLdCount: all(/application\/ld\+json/gi, html).length,
    telLinks: [...new Set(all(/href=["']tel:([^"']+)["']/gi, html).map((m) => m[1]))],
    mailtoLinks: [...new Set(all(/href=["']mailto:([^"'?]+)/gi, html).map((m) => m[1]))],
    zalo: /zalo\.me\//i.test(html),
    wordCount: strip(body).split(' ').filter(Boolean).length,
    internalLinks: internal.size,
    externalLinks: external.size,
    htmlBytes: Buffer.byteLength(html),
    wordpress: /wp-content\//i.test(html),
    themes: [...new Set(all(/wp-content\/themes\/([\w-]+)/gi, html).map((m) => m[1]))],
    plugins: [...new Set(all(/wp-content\/plugins\/([\w-]+)/gi, html).map((m) => m[1]))],
    copyrightYears: all(/(?:©|&copy;|copyright)\s*(?:\d{4}\s*[-–]\s*)?(\d{4})/gi, body).map((m) => +m[1]),
  };
}

export function findings(x, ctx = {}) {
  const f = [];
  const add = (o) => f.push({ evidence_type: 'measured', confidence: 'high', ...o });
  if (!x.title) add({ id: 'SEO-TITLE-MISSING', dimension: 'seo', issue: 'Thiếu thẻ <title>', evidence: 'Không tìm thấy <title>', severity: 'high', impact: 'Google không có tiêu đề hiển thị', recommendation: 'Thêm title 30–65 ký tự chứa dịch vụ chính', complexity: 'low' });
  else if (x.title.length < 20 || x.title.length > 70) add({ id: 'SEO-TITLE-LENGTH', dimension: 'seo', issue: 'Độ dài title chưa tối ưu', evidence: `Title ${x.title.length} ký tự: "${x.title}"`, severity: 'low', impact: 'Có thể bị cắt hoặc thiếu thông tin trên kết quả tìm kiếm', recommendation: 'Giữ 30–65 ký tự', complexity: 'low' });
  if (x.description == null || x.description === '') add({ id: 'SEO-DESC-MISSING', dimension: 'seo', issue: 'Thiếu meta description', evidence: 'Không có meta name=description', severity: 'medium', impact: 'Đoạn mô tả trên Google do máy tự chọn', recommendation: 'Viết mô tả 120–160 ký tự có lời kêu gọi', complexity: 'low' });
  if (!x.viewport) add({ id: 'MOB-VIEWPORT', dimension: 'mobile', issue: 'Thiếu meta viewport', evidence: 'Không có meta name=viewport', severity: 'high', impact: 'Trang hiển thị thu nhỏ trên điện thoại', recommendation: 'Thêm width=device-width, initial-scale=1', complexity: 'low' });
  if (x.h1.length === 0) add({ id: 'SEO-H1-MISSING', dimension: 'seo', issue: 'Không có H1', evidence: '0 thẻ H1', severity: 'medium', impact: 'Thông điệp chính không rõ với người và máy tìm kiếm', recommendation: 'Một H1 nêu rõ giá trị/dịch vụ', complexity: 'low' });
  if (x.h1.length > 1) add({ id: 'SEO-H1-MULTI', dimension: 'seo', issue: 'Nhiều H1', evidence: `${x.h1.length} H1: ${x.h1.slice(0, 3).join(' | ')}`, severity: 'low', impact: 'Phân cấp nội dung kém rõ', recommendation: 'Giữ một H1', complexity: 'low' });
  if (x.imgNoAlt > 0) add({ id: 'A11Y-IMG-ALT', dimension: 'accessibility', issue: 'Ảnh thiếu alt', evidence: `${x.imgNoAlt}/${x.imgCount} ảnh không có alt`, severity: x.imgNoAlt / Math.max(1, x.imgCount) > 0.3 ? 'medium' : 'low', impact: 'Giảm khả năng truy cập và SEO hình ảnh', recommendation: 'Thêm alt mô tả cho ảnh nội dung', complexity: 'low' });
  if (!x.canonical) add({ id: 'SEO-CANONICAL', dimension: 'seo', issue: 'Thiếu canonical', evidence: 'Không có link rel=canonical', severity: 'low', impact: 'Rủi ro trùng lặp URL', recommendation: 'Thêm canonical', complexity: 'low' });
  if (!x.lang) add({ id: 'A11Y-LANG', dimension: 'accessibility', issue: 'Thiếu thuộc tính lang', evidence: '<html> không có lang', severity: 'low', impact: 'Trình đọc màn hình đọc sai ngôn ngữ', recommendation: 'Đặt lang="vi"', complexity: 'low' });
  if (x.robotsMeta && /noindex/i.test(x.robotsMeta)) add({ id: 'SEO-NOINDEX', dimension: 'seo', issue: 'Trang đặt noindex', evidence: `meta robots="${x.robotsMeta}"`, severity: 'critical', impact: 'Trang không xuất hiện trên Google', recommendation: 'Bỏ noindex nếu là trang công khai', complexity: 'low' });
  if (x.jsonLdCount === 0) add({ id: 'SEO-SCHEMA', dimension: 'seo', issue: 'Không có dữ liệu có cấu trúc', evidence: '0 block JSON-LD', severity: 'low', impact: 'Mất cơ hội rich result / thông tin doanh nghiệp', recommendation: 'Thêm Organization/LocalBusiness schema', complexity: 'low' });
  if (x.formCount === 0 && x.telLinks.length === 0 && !x.zalo && x.mailtoLinks.length === 0) add({ id: 'CRO-NO-CONTACT', dimension: 'conversion', issue: 'Không có kênh liên hệ trực tiếp trên trang', evidence: '0 form, 0 tel:, 0 mailto:, không Zalo', severity: 'high', impact: 'Khách khó liên hệ → mất lead', recommendation: 'Thêm form ngắn, nút gọi, Zalo', complexity: 'low' });
  else if (x.formCount === 0) add({ id: 'CRO-NO-FORM', dimension: 'conversion', issue: 'Không có form trên trang', evidence: '0 thẻ <form>', severity: 'medium', impact: 'Khách không muốn gọi điện sẽ không có cách để lại yêu cầu', recommendation: 'Thêm form yêu cầu báo giá', complexity: 'low' });
  if (x.scriptCount > 20) add({ id: 'PERF-SCRIPTS', dimension: 'performance', issue: 'Nhiều thẻ script', evidence: `${x.scriptCount} thẻ <script>`, severity: 'medium', impact: 'Có thể làm chậm tải trên mobile', recommendation: 'Gộp/hoãn script không thiết yếu', complexity: 'medium', confidence: ctx.psi ? 'medium' : 'low', evidence_type: 'observed' });
  if (x.htmlBytes > 300_000) add({ id: 'PERF-HTML-SIZE', dimension: 'performance', issue: 'HTML lớn', evidence: `${Math.round(x.htmlBytes / 1024)} KB HTML`, severity: 'low', impact: 'Tăng thời gian tải', recommendation: 'Giảm DOM/inline CSS', complexity: 'medium' });
  const year = ctx.currentYear ?? new Date().getFullYear();
  const cy = x.copyrightYears.length ? Math.max(...x.copyrightYears) : null;
  if (cy && year - cy >= 2) add({ id: 'TECH-STALE-COPYRIGHT', dimension: 'technical', issue: 'Năm bản quyền cũ', evidence: `Copyright ${cy}`, severity: 'low', impact: 'Gợi ý site ít được cập nhật, giảm tin cậy', recommendation: 'Cập nhật footer tự động theo năm', complexity: 'low', confidence: 'medium' });
  if (ctx.finalUrl && !ctx.finalUrl.startsWith('https://')) add({ id: 'SEC-NO-HTTPS', dimension: 'technical', issue: 'Không dùng HTTPS', evidence: `URL cuối: ${ctx.finalUrl}`, severity: 'critical', impact: 'Trình duyệt cảnh báo "Không an toàn"', recommendation: 'Cài SSL và redirect 301 sang https', complexity: 'low' });

  if (ctx.psi && !ctx.psi.skipped) {
    const tag = ctx.psi.strategy;
    for (const [k, v] of Object.entries(ctx.psi.scores || {})) {
      if (v < 50) add({ id: `PSI-${k.toUpperCase()}`, dimension: k === 'performance' ? 'performance' : k, issue: `Điểm Lighthouse ${k} thấp (${tag})`, evidence: `PSI ${k}=${v}; ${ctx.psi.metricsText}`, severity: v < 30 ? 'high' : 'medium', impact: 'Trải nghiệm và SEO kém trên thiết bị đo', recommendation: 'Xem chi tiết đề xuất Lighthouse', complexity: 'medium' });
    }
    const m = ctx.psi.metrics || {};
    if (typeof m.lcpMs === 'number') {
      const s = (m.lcpMs / 1000).toFixed(1);
      if (m.lcpMs > 4000) add({ id: 'CWV-LCP-POOR', dimension: 'performance', issue: `LCP chậm (${tag}, ngưỡng Poor > 4.0s)`, evidence: `LCP = ${s}s (${tag}); ${ctx.psi.metricsText}`, severity: 'high', impact: 'Nội dung chính hiện chậm làm tăng tỷ lệ thoát và ảnh hưởng Core Web Vitals', recommendation: 'Tối ưu ảnh hero (WebP, preload, bỏ lazy-load ảnh trên fold), giảm render-blocking CSS/JS và bật tối ưu LiteSpeed Cache', complexity: 'medium' });
      else if (m.lcpMs > 2500) add({ id: 'CWV-LCP-NEEDS-IMPROVEMENT', dimension: 'performance', issue: `LCP cần cải thiện (${tag}, 2.5–4.0s)`, evidence: `LCP = ${s}s (${tag}); ${ctx.psi.metricsText}`, severity: 'medium', impact: 'Chưa đạt chuẩn Good (≤2.5s) của Core Web Vitals', recommendation: 'Preload ảnh/font chính trên fold và giảm kích thước CSS ban đầu', complexity: 'medium' });
    }
    if (typeof m.cls === 'number') {
      if (m.cls > 0.25) add({ id: 'CWV-CLS-POOR', dimension: 'performance', issue: `CLS cao (${tag}, Poor > 0.25)`, evidence: `CLS = ${m.cls.toFixed(3)} (${tag})`, severity: 'high', impact: 'Giao diện bị nhảy bố cục khi tải gây khó bấm trên di động', recommendation: 'Khai báo width/height cho ảnh/iframe và dự trữ chiều cao vùng động', complexity: 'low' });
      else if (m.cls > 0.1) add({ id: 'CWV-CLS-NEEDS-IMPROVEMENT', dimension: 'performance', issue: `CLS cần cải thiện (${tag}, 0.1–0.25)`, evidence: `CLS = ${m.cls.toFixed(3)} (${tag})`, severity: 'medium', impact: 'Còn dịch chuyển bố cục nhẹ khi tải', recommendation: 'Cố định kích thước phần tử ảnh và font fallback', complexity: 'low' });
    }
    if (typeof m.tbtMs === 'number') {
      if (m.tbtMs > 600) add({ id: 'CWV-TBT-POOR', dimension: 'performance', issue: `TBT cao (${tag}, Poor > 600ms)`, evidence: `TBT = ${Math.round(m.tbtMs)}ms (${tag})`, severity: 'high', impact: 'Trang bị đơ/chậm phản hồi tương tác đầu tiên', recommendation: 'Hoãn/tách JavaScript nặng và giảm plugin Elementor thừa', complexity: 'medium' });
      else if (m.tbtMs > 200) add({ id: 'CWV-TBT-NEEDS-IMPROVEMENT', dimension: 'performance', issue: `TBT cần cải thiện (${tag}, 200–600ms)`, evidence: `TBT = ${Math.round(m.tbtMs)}ms (${tag})`, severity: 'medium', impact: 'Độ trễ tương tác chưa tối ưu', recommendation: 'Defer script không thiết yếu', complexity: 'medium' });
    }
  }
  return f;
}

const W = { critical: 30, high: 15, medium: 7, low: 2 };
export function opportunityScore(f) {
  // 0-30 points for WF02 "Website improvement opportunity" (LEAD_SCORING.md)
  const highs = f.filter((x) => x.severity === 'high' || x.severity === 'critical').length;
  return Math.min(30, highs * 10);
}
export function severityTotal(f) { return f.reduce((s, x) => s + (W[x.severity] || 0), 0); }
