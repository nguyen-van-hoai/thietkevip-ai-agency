# A03 – Website Audit Agent Spec (v0.1)

Status: **Implemented (prototype local, 8/8 unit test pass)** · Code: `services/audit-engine/` · Build đầy đủ: Phase 3 (B-303)

1. **ID/Tên:** A03 – Website Audit
2. **Mục tiêu:** Báo cáo audit có bằng chứng theo MP WF03.
3. **Trách nhiệm:** cấu trúc, SEO on-page, mobile, accessibility cơ bản, hiệu năng (PSI), kênh chuyển đổi, kỹ thuật (HTTPS, WordPress stack). **Loại trừ:** không đăng nhập, không quét lỗ hổng, không bịa điểm Lighthouse, không gọi là "full-site" khi chỉ kiểm tra một phần.
4. **Input:** `{url, scope: single_page|sitemap(max N), strategy: mobile|desktop}`
5. **Output:** `audit_report/v1` JSON + Markdown (xem `src/cli.js`): findings[{id, dimension, issue, evidence, severity, impact, recommendation, complexity, confidence, evidence_type}], opportunity_score 0–30, status `needs_review`.
6. **Tools:** HTTP GET (UA `ThietKeVIP-AuditBot`), robots.txt check, PageSpeed Insights API v5 (cần `PSI_API_KEY`), (sau) screenshot headless → GCS, Gemini cho tóm tắt định vị/UX (gắn `expert_judgment`).
7. **Quyền:** SA `sa-a03` – ghi audit_reports, GCS bucket audits; secret accessor chỉ cho `psi-api-key`.
8. **Quy tắc:** robots Disallow → dừng (exit 3); không có PSI → không tạo finding PSI; mức severity theo bảng trong `analyze.js`.
9. **Chất lượng:** 100% finding có đủ 8 trường; A09 kiểm tra trước khi gửi khách.
10. **Lỗi:** fetch lỗi → exit 4/`failed`, retry 2 lần; PSI 429/5xx → ghi `psi.skipped` và tiếp tục.
11. **Escalation:** site của khách hiện hữu cần đăng nhập → Founder cấp quyền.
12. **Logging:** url, http_status, thời gian, số finding, trạng thái PSI.
13. **Test:** `npm test` – 8 test (normal, bad, required fields, invalid, malicious, no-PSI-no-fabrication, PSI findings, robots/timeout). Thiếu: duplicate request, permission denial (sẽ thêm khi có Firestore).
14. **Lịch sử:** v0.1 2026-12-22 prototype single-page.

## Kết quả chạy thực tế (2026-12-22)
- thietkevip.com/ → 1 finding (PERF-SCRIPTS, observed/low) – khớp với kiểm tra thủ công E2.
- thietkevip.com/bang-gia/ → 3 finding: CRO-NO-FORM, SEO-H1-MULTI (2 H1), SEO-SCHEMA.
- Evidence: 10_REPORTS/evidence/audits/
