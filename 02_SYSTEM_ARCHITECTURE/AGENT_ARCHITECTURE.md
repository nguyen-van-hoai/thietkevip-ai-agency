# Agent Architecture – 11-Agent Operating Model (Draft v0.1)

Trạng thái: **Implemented (design)**. Spec chi tiết từng agent (14 mục theo MP §11) được viết vào `03_AI_AGENTS/*.md` ở phase xây dựng tương ứng.

## 1. Mô hình
| ID | Agent | Kích hoạt | Input chính | Output | Quyền (least privilege) | Model gợi ý | Gate Founder | Phase build |
|---|---|---|---|---|---|---|---|---|
| A00 | Orchestrator | Mọi sự kiện/goal | Goal, task | Plan, task, report, approval request | R/W tasks, workflow_runs, approvals | Gemini Pro-class | Escalation | 2 |
| A01 | Business Research | WF01, yêu cầu | Niche, vùng | Research report (có nguồn) | Web công khai, write research | Flash + grounding | — | 3 |
| A02 | Lead Generation | WF01 | Niche đã duyệt | Lead records + source_url + collected_at | W leads/companies | Flash | Outreach | 3 |
| A03 | Website Audit | WF03 | URL | Audit report + evidence | HTTP GET, PSI, GCS write | Flash (+Pro tóm tắt) | Gửi khách | 3 |
| A04 | Business Strategy | Audit approved | Audit, brief | Redesign strategy, scope | R audits | Pro | Báo giá | 4 |
| A05 | UX Research | Brief approved | Brief, strategy | Sitemap, flows, wireframe spec | R projects, W ux_artifacts | Pro | — | 4 |
| A06 | UI Design | UX approved | UX package | UI spec, Figma (nếu có quyền) | Design files | Pro | Duyệt design khách | 4 |
| A07 | Web Development | Design frozen | UI spec | WordPress staging | Repo, staging only | Pro | **Production deploy** | 4 |
| A08 | SEO & Content | Theo dự án | Site, keywords | SEO package, nội dung nháp | R site | Flash | Nội dung công khai | 5 |
| A09 | QA & Testing | Mọi output quan trọng | Artifact | QA report, defects | Test env | Flash + deterministic | Release | 5 (QA audit từ 3) |
| A10 | Operations & Customer | Sự kiện dự án | Project state | Updates, lịch, báo cáo | Projects, Drive, Calendar, Gmail draft | Flash | Gửi email khách | 5 |

## 2. Giao thức
Theo MP §12: message JSON có `task_id, project_id, from_agent, to_agent, task_type, status, priority, input_reference, output_reference, evidence[], requires_review, idempotency_key, attempt`. Trạng thái: pending → assigned → running → completed | blocked | failed | needs_review | cancelled.

## 3. Quy tắc chung
- Retry: tối đa 3 lần, exponential backoff, chỉ cho lỗi tạm thời.
- Mọi phát hiện/claim phải có `evidence` hoặc `confidence` + loại (`measured | observed | expert_judgment | assumption`).
- A09 kiểm tra độc lập output của A03/A04/A07 trước khi tới khách.
- Log: `agent_runs/` lưu input hash, output ref, token usage, chi phí ước tính, thời gian.
