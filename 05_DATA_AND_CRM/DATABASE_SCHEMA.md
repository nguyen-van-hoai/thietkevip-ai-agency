# Firestore Database Schema (v1.0 – Mô hình 4 giai đoạn)

Trạng thái: **Verified (live trên Firestore Native `thietkevip`, `asia-southeast1`, `freeTier: true`)**. File này là nguồn chuẩn.

## Trường chung (mọi collection)
`id` · `created_at`, `updated_at` · `created_by` (`founder` | `A00`…`A10` | `system`) · `status` · `source` · `version` (int, optimistic locking) · `project_id`/`customer_id` khi áp dụng.

## ID & idempotency
| Collection | Doc ID | Lý do |
|---|---|---|
| companies | `sha256(normalized_domain)[:20]` | Dedup theo domain |
| leads | `lead_{company_id}` | 1 lead / công ty |
| audit_reports | `sha256(final_url + date)[:16]` (đã dùng trong audit engine) | Retry cùng ngày không trùng |
| demo_packs | `DEMO-{sha256("stage1:" + domain + ":v" + version)[:12]}` | 1 bản demo / domain / version (GĐ1) |
| change_requests | `CR-{sha256("wf12:" + project_id + ":" + summary + ":" + date)[:10]}` | Chống trùng yêu cầu GĐ4 cùng ngày |
| tasks | idempotency key từ workflow | |
| khác | ULID | Sắp theo thời gian |

## Collections
| Collection | Trường chính | Status | Retention |
|---|---|---|---|
| users | email, role, notification_prefs | active, disabled | Vô thời hạn |
| agents | agent_id, version, enabled, model, allowed_tools[] | enabled, disabled | — |
| agent_runs | agent_id, task_id, input_hash, output_ref, tokens_in/out, cost_estimate_vnd, duration_ms, error | running, completed, failed | 180 ngày |
| tasks | task_type, owner_agent, input_reference, expected_output, acceptance_criteria, priority, deadline, attempt, max_attempts, idempotency_key, audit_trail[] | pending, assigned, running, completed, blocked, failed, needs_review, cancelled | 1 năm |
| workflow_runs | workflow_id, trigger, task_ids[], started_at, ended_at, error | running, completed, failed, partial | 1 năm |
| companies | legal_name, domain, industry, province, tax_code?, size_hint, source_urls[], collected_at | active, invalid | Đến khi yêu cầu xoá |
| contacts | company_id, channel, value, is_personal, legal_basis, source_url | active, opted_out | Chỉ kênh DN; cá nhân xoá sau 12 tháng không tương tác |
| leads | company_id, niche, score, score_breakdown{}, class, latest_audit_id, next_action | new, qualified, contacted, call_booked, audit_sold, proposal, won, lost, disqualified | 2 năm |
| audit_reports | url, final_url, scope, robots, psi{}, extracted{}, findings[], opportunity_score, report_doc_url, reviewed_by | draft, needs_review, approved, sent, rejected | 2 năm; screenshot GCS 180 ngày |
| demo_packs | stage, domain, source_url, lead_id, niche, channel_id, content_source, demo_url, expires_at, old_audit_id, new_audit_id, comparison{}, report_doc_url, email_draft_id, approval_id, task_id | built, awaiting_founder_approval, approved_to_send, rejected, expired | Link Firebase hết hạn 30 ngày; metadata lưu 1 năm |
| proposals | lead_id, audit_id, package_code, line_items[], total_vnd, doc_url, email_draft_ref | draft, needs_review, approved, sent, accepted, rejected, expired | 5 năm |
| approvals | action_type, target_ref, impact, payload_ref, requested_by, decided_by, decided_at, note | pending, approved, rejected, expired | 5 năm, bất biến |
| customers | company_id, billing_name, tax_code, primary_contact_id | active, churned | Theo HĐ + luật kế toán |
| projects | customer_id, package_code, scope_ref, price_vnd, drive_folder_id, stage, start, due | onboarding, ux, ui, dev, qa, review, live, maintenance, closed | 5 năm |
| project_milestones | project_id, name, due, approval_id | pending, done, overdue | Theo project |
| communications | to_contact_id, channel, template_id, body_ref, approval_id, sent_at | draft, approved, sent, failed | 2 năm |
| maintenance_checks | project_id, url, http_status, ssl_expiry, form_ok, backup_ok, report_ref | ok, warning, incident | 1 năm |
| change_requests | stage (4), project_id, domain, request_summary, category, est_hours, included_in_care_plan, quote_vnd, proposed_solution, approval_id, qa_actor, returned_to_stage3, completed_at | awaiting_approval, approved, in_progress, done, rejected, cancelled | 5 năm (theo lịch sử bảo trì/nâng cấp) |
| expenses | category, amount_vnd, period, project_id? | recorded | 10 năm |
| kpi_snapshots | period, metrics{} (chỉ số thật) | — | Vô thời hạn |
| system_events | type, severity, actor, target_ref, details | — | 1 năm (bảo mật: 3 năm) |

## Indexes dự kiến
leads (class, status, updated_at desc), (niche, score desc) · tasks (status, owner_agent, priority), (status, deadline) · approvals (status, created_at) · audit_reports (url, audited_at desc)

## Nguyên tắc bảo mật
Chỉ Founder truy cập client (Firebase Auth/IAP); agent dùng service account phía server. Chỉ Founder đổi `approvals.status` → `approved`. Không đọc công khai.
