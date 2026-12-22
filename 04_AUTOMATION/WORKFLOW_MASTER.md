# Workflow Master (Draft v0.1)

| ID | Workflow | Trigger | Agents | Output | Gate Founder | Idempotency key | Phase | Status |
|---|---|---|---|---|---|---|---|---|
| WF01 | Lead Generation | Scheduler (ngày) | A01, A02 | leads | — | normalized domain | 3 | Not started |
| WF02 | Lead Qualification | `lead.created` | A02, A00 | score + class | — | lead_id+version | 3 | Not started |
| WF03 | Website Audit | Lead A/B / yêu cầu | A03, A09 | audit_report | Gửi khách | url+date | 3 | Not started |
| WF04 | Sales Proposal | `audit.approved` | A04, A10 | Docs proposal + email nháp | Báo giá & gửi | audit_id+version | 3 | Not started |
| WF05 | Customer Onboarding | HĐ xác nhận | A10 | customer, project, Drive | Email onboarding | contract_id | 5 | Not started |
| WF06 | Project Management | Sự kiện dự án | A00, A10 | tasks, milestones | Change scope | event_id | 5 | Not started |
| WF07 | UX/UI Production | Brief approved | A04–A06, A09 | UX/UI package | Duyệt design | project_id+stage | 4 | Not started |
| WF08 | WordPress Dev | Design frozen | A07 | Staging site | Production | project_id+build | 4 | Not started |
| WF09 | QA & Delivery | Staging ready | A09 | QA report | Release | build_id | 5 | Not started |
| WF10 | Maintenance | Scheduler | A10, A09 | maintenance report | Update rủi ro | site+period | 5 | Not started |

Mỗi workflow phải có: failure handling, retry policy, test cases 10 kịch bản (MP §26). Spec chi tiết: `WF0x_*.md`.
