# Agent Test Records

Theo chuẩn Master Plan §26 (10 kịch bản bắt buộc) và Appendix B.

---

## Agent Test Record – A00 Orchestrator (`services/orchestrator`)

- Agent ID: `A00`
- Version: `0.1.0` (Python 3.13.17 · FastAPI 0.168.4 · Google ADK 2.17.1)
- Test date: `2026-12-22`
- Test owner: AI Architect (automated `pytest` + live integration)

### Test cases
| ID | Scenario (MP §26) | Expected result | Actual result | Status | Evidence |
|---|---|---|---|---|---|
| TC-A00-01 | Normal input (create → run → complete + persistence + dashboard) | 200 OK, lưu JSON bền vững, success_rate=100% | Pass | **Verified** | `pytest::test_01_normal_task_lifecycle_and_dashboard` |
| TC-A00-02 | Missing required data | HTTP 422 validation error | Pass | **Verified** | `pytest::test_02_missing_required_fields_returns_422` |
| TC-A00-03 | Invalid agent / invalid state jump | HTTP 422 / 409 Conflict | Pass | **Verified** | `pytest::test_03_invalid_agent_and_invalid_state_transition` |
| TC-A00-04 | Duplicate request (`idempotency_key`) | Trả task cũ, `deduplicated=true`, count=1 | Pass | **Verified** | `pytest::test_04_duplicate_request_is_idempotent` |
| TC-A00-05 | External API failure | HTTP 502, task chuyển `failed` | Pass | **Verified** | `pytest::test_05_external_audit_failure_marks_task_failed` |
| TC-A00-06 | Timeout | HTTP 502, `failed`, `attempt=1` | Pass | **Verified** | `pytest::test_06_timeout_marks_task_failed_and_preserves_attempt` |
| TC-A00-07 | Permission denial (MP §9 Approval Gate & non-founder self-approve) | Task bị `blocked`, agent bị `403`, Founder duyệt mở khoá, approval bất biến (`409`) | Pass | **Verified** | `pytest::test_07_sensitive_action_blocked_and_agent_cannot_self_approve` |
| TC-A00-08 | Partial completion (`needs_review` + same-day dedup) | Dừng ở `needs_review`, gọi lại trong ngày trả cache | Pass | **Verified** | `pytest::test_08_wf03_partial_completion_holds_at_needs_review` |
| TC-A00-09 | Retry & recovery (`max_attempts` cap) | Retry được trong giới hạn, vượt cap trả `409` | Pass | **Verified** | `pytest::test_09_retry_and_recovery_respects_max_attempts` |
| TC-A00-10 | Malicious input (SSRF localhost/169.254.169.254/file:// + control chars) | Chặn với `400`/`422` | Pass | **Verified** | `pytest::test_10_malicious_inputs_blocked` |
| TC-A00-11 | Google ADK Agent tree construction (`a00_orchestrator -> a03_website_audit`) | Khởi tạo sạch trên Python 3.13 + ADK 2.17.1 | Pass | **Verified** | `pytest::test_11_google_adk_agent_hierarchy_constructs` |
| TC-A00-12 | Live E2E integration: `POST /workflows/wf03/audit` → Node `audit-engine` → PSI thật trên `thietkevip.com/lien-he/` + gọi lại lần 2 dedup | 200 OK, `needs_review`, PSI thật, lần 2 `deduplicated=true` | Pass (14 s, 4 findings, Perf 80 / SEO 100) | **Verified** | Live TestClient run 2026-12-22 |

### Defects
- Chưa kết nối Firestore/Cloud Run thật (đang chạy local `StateStore`, chờ Founder duyệt bật API & project Phase 2).
- Chưa chạy gọi LLM thật của ADK vì chưa đặt `GEMINI_API_KEY`.

### Release recommendation
- **Conditional (Local MVP Pass)** – Đủ điều kiện triển khai lên Cloud Run dev ngay khi Founder phê duyệt hạ tầng Phase 2.

---

## Agent Test Record – A03 Website Audit (`services/audit-engine`)

- Agent ID: `A03`
- Version: `0.2.0` (Node.js v26.15.0, zero external npm dependencies)
- Test date: `2026-12-22`
- Test owner: AI Architect

### Test cases
| ID | Scenario | Expected result | Actual result | Status | Evidence |
|---|---|---|---|---|---|
| TC-A03-01..10 | 10 unit tests: good/bad HTML, 8 required evidence fields, malformed HTML, XSS/pipe escape, no-PSI-no-fabrication, CWV Poor thresholds, robots.txt, sitemap index dedup + cross-origin filter, site summary | 10/10 pass | 10/10 pass (56 ms) | **Verified** | `node --test test/` |
| TC-A03-11 | Live 13-page sitemap + Mobile PSI trên `https://thietkevip.com` | Audit 13/13 trang, 0 lỗi, số đo thật | 13/13 trang, 13/13 PSI, 0 lỗi | **Verified** | `10_REPORTS/evidence/audits/thietkevip.com_site_mobile_2026-12-22.md` |

### Defects
- Chưa chụp ảnh màn hình headless browser lưu GCS (dự kiến bổ sung Phase 3).
- Chưa có đánh giá định vị/UX bằng LLM (chờ `GEMINI_API_KEY`).

### Release recommendation
- **Pass (Technical Audit Engine v0.2)**
