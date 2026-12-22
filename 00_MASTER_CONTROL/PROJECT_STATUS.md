# Project Status

- Project: THIETKEVIP AI AGENCY
- Current Phase: Phase 1 – Business Foundation & Master System Design
- Current Milestone: M1.1 – Phase 1 draft deliverables (chờ Founder review)
- Last Updated: 2026-12-22
- Overall Status: **In progress**

## Completed (Implemented – tài liệu nháp, chưa được Founder duyệt)
- [x] Kiểm tra môi trường (workspace trống; Node v26.15.0; gcloud có cài nhưng chưa đăng nhập; không có Git; không có Python) – xem Evidence E1
- [x] Kiểm tra công khai thietkevip.com (homepage, robots.txt, wp-sitemap) – Evidence E2
- [x] Tạo cấu trúc repo theo Master Plan §16
- [x] Nháp: Market Research, Competitors, ICP/Persona, Service Packages, Pricing, Sales Strategy
- [x] Nháp: thietkevip.com Audit & Improvement Backlog
- [x] Nháp: System Overview, Agent Architecture (11 agents), Workflow Master
- [x] Nháp: 90-day Backlog, Acceptance Tests, Risk Register, Decision Log
- [x] Phase 1 Review Report
- [x] Phase 2 (không tốn phí): spec A00–A03, schema Firestore v0.1
- [x] A03 audit engine prototype local (`services/audit-engine`) – **Verified**: 8/8 unit test pass; chạy thật trên thietkevip.com/ và /bang-gia/ (Evidence E3)

## In Progress
- [ ] Customer discovery: xác thực niche & giá (cần Founder phỏng vấn 5–10 doanh nghiệp)

## Blocked
- [ ] Git repository – Git chưa cài trên máy (BLK-01)
- [ ] Google Cloud inspection – `gcloud` chưa có active account (BLK-02)
- [ ] PageSpeed/Lighthouse đo thực tế – PSI API trả 429 khi không có API key (BLK-03)
- [ ] Phase 2 billing/project – cần Founder phê duyệt chi phí (BLK-04)

## Next Actions
1. Founder review & duyệt các quyết định DEC-002…DEC-007 (giá, niche, định vị).
2. Founder cài Git và chạy `gcloud auth login` (tương tác) → agent tiếp tục kiểm tra GCP.
3. Tạo PSI API key (miễn phí) lưu vào Secret Manager/biến môi trường để đo hiệu năng thật.
4. Thực hiện 5–10 cuộc phỏng vấn khách hàng theo script trong SALES_STRATEGY.md.

## Acceptance Status (Phase 1 – xem 08_TESTING/ACCEPTANCE_TESTS.md)
- Passed: 0 (chưa có review của Founder)
- Failed: 0
- Not tested / Pending review: P1-AC1 … P1-AC6

## Known Issues
- Audit engine mới chỉ audit 1 trang/lần, chưa có screenshot, chưa có PSI (chờ key).
- Phát hiện mới từ engine: /bang-gia/ không có form, có 2 H1, không có JSON-LD (thêm vào backlog TKV-09).
- Nghiên cứu thị trường dựa trên nguồn web thứ cấp (bài blog của agency), chưa có dữ liệu sơ cấp.
- Audit website mới kiểm tra trang chủ + sitemap; chưa đo hiệu năng.

## Evidence
- E1: Lệnh kiểm tra môi trường ngày 2026-12-22 (git/python không tìm thấy; `gcloud projects list` → "You do not currently have an active account selected").
- E2: 10_REPORTS/evidence/E2_thietkevip_homepage_inspection.md
- E3: `node --test test/` → tests 8, pass 8, fail 0 (2026-12-22); báo cáo trong 10_REPORTS/evidence/audits/
