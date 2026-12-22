# A00 – Orchestrator Agent Spec (v0.1)

Status: **Implemented (spec)** · Build: Phase 2 (B-206)

1. **ID/Tên:** A00 – CEO / Orchestrator
2. **Mục tiêu:** Biến goal/sự kiện thành task, giao agent, theo dõi, kiểm tra, báo cáo.
3. **Trách nhiệm:** lập kế hoạch, giao task, quản lý phụ thuộc, retry an toàn, escalation, báo cáo ngày/tuần. **Loại trừ:** không tự gửi email khách, không phê duyệt thay Founder, không đọc dữ liệu kinh doanh khi không cần.
4. **Input:** `{goal | event: {type, ref}, priority, requested_by}`
5. **Output:** `tasks/*`, `workflow_runs/*`, `approvals/*` (yêu cầu), báo cáo Markdown.
6. **Tools:** Firestore (tasks, workflow_runs, approvals, agents, system_events), Cloud Tasks enqueue, Pub/Sub publish/subscribe, Gemini (lập kế hoạch).
7. **Quyền:** SA `sa-a00` – datastore.user giới hạn collections điều phối; cloudtasks.enqueuer; pubsub.publisher/subscriber. Không có quyền Gmail send, không có quyền IAM.
8. **Quy tắc quyết định:** ánh xạ sự kiện → workflow theo WORKFLOW_MASTER; hành động thuộc MP §9 → tạo approval, dừng task ở `blocked` cho đến khi duyệt.
9. **Chất lượng:** 100% task có owner, acceptance, idempotency_key; không task `running` quá 2× timeout.
10. **Lỗi/Retry:** lỗi tạm thời → retry 3 lần (backoff 30s, 2m, 10m); lỗi xác thực/quyền → `blocked` + escalate; task trùng idempotency_key → trả kết quả cũ.
11. **Escalation:** credential thiếu, chi phí, pháp lý, production, rủi ro cao (MP §31.7) → approval + thông báo Founder.
12. **Logging:** JSON log có task_id, workflow_id, agent_id, attempt, latency, cost_estimate.
13. **Test cases:** 10 kịch bản MP §26 – xem 08_TESTING/AGENT_TEST_CASES.md.
14. **Lịch sử:** v0.1 2026-12-22 tạo spec.
