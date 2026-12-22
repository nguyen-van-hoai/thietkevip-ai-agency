# System Overview – AI Agency Architecture (Draft v0.1)

Trạng thái: **Implemented (design)** – chưa triển khai hạ tầng. Công nghệ cần xác minh lại docs chính thức đầu Phase 2 (MP §31.2).

## 1. Kiến trúc logic
```mermaid
flowchart TD
  F["Founder"] --> FCC["Founder Control Center<br/>(Cloud Run web: dashboard, approval inbox)"]
  FCC --> ORC["A00 Orchestrator<br/>(ADK, Cloud Run)"]
  ORC -->|"Cloud Tasks"| AG["A01–A10 Agent services"]
  AG -->|"events"| PS["Pub/Sub topics"]
  PS --> ORC
  ORC --> FS[("Firestore<br/>source of truth")]
  AG --> FS
  AG --> GCS[("Cloud Storage<br/>screenshots, PDF")]
  AG --> GEM["Gemini API"]
  AG --> WS["Workspace: Drive, Docs, Sheets, Gmail, Calendar"]
  AG --> PSI["PageSpeed Insights API"]
  AG --> WP["WordPress staging"]
  SM["Secret Manager"] -.-> AG
  LOG["Cloud Logging / Monitoring"] -.-> ORC
```

## 2. Thành phần
| Thành phần | Công nghệ | Ghi chú |
|---|---|---|
| Orchestrator + agents | Python 3.11+, Google ADK, 1 service Cloud Run (monolith mô-đun) giai đoạn đầu | Tách service khi cần scale (DEC-006) |
| Hàng đợi | Cloud Tasks (retry, rate limit), Pub/Sub (sự kiện `lead.created`, `audit.completed`…) | Idempotency key = `task_id` |
| Lịch | Cloud Scheduler → endpoint WF01, WF10 | |
| Dữ liệu | Firestore Native mode | Schema: 05_DATA_AND_CRM |
| Tệp | Cloud Storage (bucket private, lifecycle 180 ngày cho screenshot) | |
| Tài liệu khách | Google Drive/Docs | Chỉ bản phát hành |
| Bí mật | Secret Manager | Không có key trong code |
| Quan sát | Cloud Logging (JSON có `task_id`, `agent_id`, `cost_estimate`) | |
| Môi trường | `tkv-dev`, `tkv-staging`, `tkv-prod` (project GCP riêng hoặc tiền tố) | Cần Founder duyệt |

## 3. Luồng mẫu: Lead → Audit → Proposal
1. Scheduler → WF01 → A02 tạo `leads/{domain_hash}` (idempotent theo domain).
2. Pub/Sub `lead.created` → WF02 chấm điểm.
3. Lead A/B → Cloud Task `audit.run` → A03 (HTTP fetch + PSI + screenshot) → `audit_reports/`.
4. A09 kiểm tra bằng chứng → `needs_review` → approval inbox.
5. Founder duyệt → A04/WF04 tạo proposal Docs + email nháp → Founder duyệt gửi.

## 4. Approval gates (MP §9)
Bản ghi `approvals/` với `action_type`, `payload_ref`, `impact`, `requested_by`, `status`; hành động nhạy cảm chỉ thực thi khi `status=approved` và `approved_by=founder`.

## 5. Ước tính chi phí
Chưa ước tính bằng số – cần tra bảng giá chính thức hiện hành ở Phase 2 (không bịa số liệu). Mục tiêu: dùng free tier Cloud Run/Firestore trong giai đoạn dev; budget alert bắt buộc.
