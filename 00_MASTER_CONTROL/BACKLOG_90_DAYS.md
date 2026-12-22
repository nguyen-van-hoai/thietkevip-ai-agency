# 90-Day Implementation Backlog (Draft v0.1)

Bắt đầu: 2026-12-22 (Day 1). Owner: F = Founder, AI = AI Architect/agents. Status ban đầu = Not started trừ khi ghi khác.

| ID | Phase | Tuần | Task | Owner | Phụ thuộc | Acceptance | Status |
|---|---|---|---|---|---|---|---|
| B-101 | 1 | 1 | Nghiên cứu thị trường & đối thủ | AI | — | MARKET_RESEARCH có nguồn | Implemented |
| B-102 | 1 | 1 | ICP/persona | AI | B-101 | Có tiêu chí loại trừ | Implemented |
| B-103 | 1 | 1 | Audit thietkevip.com | AI | — | Có evidence | Implemented (partial) |
| B-104 | 1 | 1–2 | Gói dịch vụ & giá giả thuyết | AI/F | B-101 | Founder duyệt | Pending review |
| B-105 | 1 | 1–2 | Customer discovery 5–10 cuộc | F | B-104 | Ghi chú phỏng vấn | Not started |
| B-106 | 1 | 2 | Kiến trúc hệ thống + 11 agent | AI | — | Docs | Implemented |
| B-107 | 1 | 2 | Phase 1 review & Founder sign-off | F | all | Sign-off | Pending |
| B-108 | 1 | 1 | Cài Git, init repo, commit đầu | F/AI | — | `git log` | Blocked (BLK-01) |
| B-201 | 2 | 3 | Founder `gcloud auth login`; kiểm tra project/billing | F/AI | — | Danh sách project | Blocked (BLK-02) |
| B-202 | 2 | 3 | Tạo project dev + budget alert (cần duyệt chi phí) | F/AI | B-201 | Budget alert tồn tại | Blocked (BLK-04) |
| B-203 | 2 | 3 | Bật API, service account per agent, IAM matrix | AI | B-202 | SECURITY_ARCHITECTURE | Not started |
| B-204 | 2 | 3 | Firestore schema + R/W test | AI | B-203 | Test pass | Not started |
| B-205 | 2 | 4 | Secret Manager: Gemini key, PSI key | F/AI | B-203 | Không lộ secret | Not started |
| B-206 | 2 | 4 | Orchestrator skeleton (ADK) + deploy Cloud Run dev | AI | B-204 | /health 200, log có | Not started |
| B-207 | 2 | 4 | Workspace OAuth (Drive/Docs/Sheets/Gmail draft) | F/AI | B-201 | Tạo doc thử | Not started |
| B-301 | 3 | 5 | A01 + A02 + WF01 | AI | B-206 | Lead có source_url, dedup | Not started |
| B-302 | 3 | 5 | WF02 scoring | AI | B-301 | Test 10 kịch bản | Not started |
| B-303 | 3 | 6 | A03 audit engine (HTML + PSI + screenshot) + WF03 | AI | B-205 | Audit 3 site có evidence | Not started |
| B-304 | 3 | 7 | WF04 proposal Docs + approval inbox | AI | B-303 | Proposal từ dữ liệu duyệt | Not started |
| B-305 | 3 | 7 | CRM view Sheets | AI | B-301 | Sync đúng | Not started |
| B-306 | 2–3 | 3–6 | TKV-01..06 cải thiện thietkevip.com (staging → duyệt) | AI/F | B-104 | Founder duyệt production | Not started |
| B-401 | 4 | 9 | A04/A05/A06 + WF07 | AI | B-304 | Design approval recorded | Not started |
| B-402 | 4 | 10 | A07 + WordPress staging pipeline + WF08 | AI | B-401 | Staging usable | Not started |
| B-501 | 5 | 8 | WF05/WF06 onboarding & PM | AI | B-207 | Records nhất quán | Not started |
| B-502 | 5 | 11 | A08/A09 + WF09 | AI | B-402 | QA defects retest | Not started |
| B-503 | 5 | 12 | A10 + WF10 + Founder dashboard | AI | B-501 | Báo cáo bảo trì | Not started |
| B-601 | 6 | 13 | Test toàn bộ agent/workflow, security, backup/restore | AI | all | ≥90% critical pass | Not started |
| B-602 | 6 | 13 | 3 audit đánh giá đa ngành + 1 mô phỏng end-to-end | AI/F | B-601 | Báo cáo | Not started |
| B-603 | 6 | 13 | 90-day review, quyết định MVP | F | B-602 | Sign-off | Not started |
