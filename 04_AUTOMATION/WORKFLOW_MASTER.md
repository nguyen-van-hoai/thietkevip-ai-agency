# Workflow Master (v0.2)

| ID | Workflow | Trigger | Agents | Output | Gate Founder | Idempotency key | Phase | Status |
|---|---|---|---|---|---|---|---|---|
| WF01 | Lead Generation | API / Scheduler | A01, A02 | `companies`, `contacts`, `leads` (Firestore + Sheets) | Outreach | normalized domain | 3 | **Verified (core + live Firestore/Sheets)** |
| WF02 | Lead Qualification | `lead.created` / API | A02, A00 | score 0–100 + class A/B/C/D | — | `lead_id`+version | 3 | **Verified (unit + live pilot)** |
| WF03 | Website Audit | Lead A/B / API | A03, A09 | `audit_report/v1` + Docs | Gửi khách | `url`+strategy+date | 3 | **Verified (10/10 + 13/13 live + pilot)** |
| WF04 | Sales Proposal | `audit.approved` | A04, A10 | Docs proposal + email nháp + Approval Gate | Báo giá & gửi | `audit_id`+version | 3 | **Verified (unit + live Docs/Gmail/Firestore)** |
| WF05 | Customer Onboarding | HĐ xác nhận | A10 | customer, project, Drive | Email onboarding | `contract_id` | 5 | Not started |
| WF06 | Project Management | Sự kiện dự án | A00, A10 | tasks, milestones | Change scope | `event_id` | 5 | Not started |
| WF07 | UX/UI Production | Brief approved | A04–A06, A09 | UX/UI package | Duyệt design | `project_id`+stage | 4 | Not started |
| WF08 | WordPress Dev | Design frozen | A07 | Staging site | Production | `project_id`+build | 4 | Not started |
| WF09 | QA & Delivery | Staging ready | A09 | QA report | Release | `build_id` | 5 | Not started |
| WF10 | Maintenance | Scheduler | A10, A09 | maintenance report | Update rủi ro | `site`+period | 5 | Not started |

Mỗi workflow phải có: failure handling, retry policy, kiểm thử 10 kịch bản (MP §26). Spec chi tiết: `WF0x_*.md`.
