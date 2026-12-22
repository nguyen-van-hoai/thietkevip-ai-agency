# KPI Report – Actuals vs Targets (2026-12-22)

> Nguyên tắc Master Plan §5 & §28: **Không bao giờ hiển thị số liệu mẫu/giả lập như số liệu thật.** Mọi con số dưới đây là dữ liệu đo thực tế từ Firestore & Audit Engine đến ngày 2026-12-22.

| KPI (MP §5) | Mục tiêu ban đầu (giả thuyết/tháng) | Thực tế hiện tại (Tuần 1) | Nguồn dữ liệu |
|---|---:|---:|---|
| New leads (sourced) | 100 | **3** (pilot 3 ngành B2B) | Firestore `leads/` |
| Websites audited (external + self) | 50 | **4** (`thietkevip.com` 13 trang + 3 DN B2B) | Firestore `audit_reports/` |
| Qualified leads (A/B/C) | 20 | **3** (3 hạng C; 0 hạng A/B) | Firestore `leads/` |
| Sales proposals drafted (pending approval) | 8–10 | **1** (`PROP-34bc41225e04` – `cokhitantai.com`, đang chờ duyệt `APR-34bc41225e04`) | Firestore `proposals/` |
| Paying customers | 2–4 | **0** (chưa outreach) | — |
| Completed website projects (commercial / simulation) | 2–3 | **0 thương mại** · **1 mô phỏng E2E** (`PRJ-SIM-9a85e38be5`, 7/7 milestones) | Firestore `projects/` |
| Automated test pass rate | ≥95% | **100%** (35/35 tests: 10 Node + 25 Python) | `AGENT_TEST_CASES.md` |
| GCP + AI monthly spend | Always Free ưu tiên | **0₫** | `COST_REPORT.md` |
