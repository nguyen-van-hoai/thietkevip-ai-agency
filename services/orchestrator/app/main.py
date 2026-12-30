"""FastAPI service for THIETKEVIP Orchestrator (A00) + Sales Engine (A02/A03/WF01-WF03)."""
from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from urllib.parse import quote, urlparse

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

APP_VERSION = "0.21.0"

from .adk_agents import DEFAULT_ADK_MODEL, is_adk_llm_enabled, run_adk_reasoning
from .auth import (
    ChangePasswordRequest,
    DEFAULT_TTL_SECONDS,
    FounderAuthManager,
    LoginRequest,
    REMEMBER_TTL_SECONDS,
    SESSION_COOKIE_NAME,
    SetupPasswordRequest,
    is_local_proxy_origin,
    is_same_origin_request,
)
from .audit_bridge import AuditExecutionError, AuditInputError, run_audit_auto, validate_public_url
from .crm_doc_viewer import render_crm_document_html
from .crm_models import (
    DiscoverWebsiteLeadRequest,
    LeadClass,
    LeadDismissRequest,
    LeadIngestRequest,
    LeadNiche,
    LeadStatus,
    LeadUpdateRequest,
    QualifyLeadRequest,
)
from .blueprint_service import (
    ApproveAndConfigureRequest,
    approve_demo_and_configure_project,
    build_implementation_form,
)
from .delivery_service import (
    AdminAccessUpdateRequest,
    ApproveGateRequest,
    ChangeRequestInput,
    DeliveryService,
    HandoverRequest,
    ImplementationType,
    OnboardRequest,
    PaymentAddRequest,
    PaymentUpdateRequest,
    QARunRequest,
    StagingBuildRequest,
    StagingContentUpdateRequest,
    StagingProbeRequest,
    UXUIProduceRequest,
)
from .handover_package_service import HandoverPackageService
from .ops_service import (
    ScheduledSweepRequest,
    run_expired_data_cleanup,
    run_purge_simulations,
    run_scheduled_maintenance_sweep,
)
from .wp_adapter import WpEnvironmentCheckRequest, WpSqlAttachRequest, validate_wp_environment, verify_wp_sql_dump
from .wp_vps_service import (
    VpsCommandRunner,
    VpsConfig,
    VpsConfigError,
    VpsConnectionError,
    VpsGuardError,
    HttpsAgentVpsClient,
    WordPressVpsService,
    WpVpsCleanupRequest,
    WpVpsProvisionRequest,
)
from .handover_secret_service import (
    HandoverSecretCreateRequest,
    HandoverSecretRevealRequest,
    HandoverSecretService,
)
from .handover_templates import (
    render_handover_markdown,
    render_project_brief_markdown,
    render_ux_ui_spec_markdown,
)
from .workspace_bridge import is_workspace_cli_available
from .change_request_service import (
    CRStatus,
    ChangeRequestService,
    Stage4CRCompleteRequest,
    Stage4CRCreateRequest,
    Stage4CRStartRequest,
)
from .demo_service import (
    BuildDemoFromLeadRequest,
    DemoApproveVersionRequest,
    DemoRedesignRequest,
    DemoService,
    inject_demo_header_guard,
    render_demo_html,
)
from .engine import NotFoundError, OrchestratorEngine, PermissionDeniedError, StateConflictError
from .lead_service import SalesEngineService
from .maintenance_service import (
    MaintenanceCheckRequest,
    MaintenanceService,
    normalize_maintenance_domain,
    normalize_maintenance_url,
)
from .proposal_service import AuditApproveRequest, ProposalGenerateRequest, ProposalService
from .models import (
    AgentId,
    ApprovalDecisionRequest,
    ApprovalStatus,
    AuditWorkflowRequest,
    Priority,
    TaskCreateRequest,
    TaskStatus,
    TaskTransitionRequest,
    utc_now_iso,
)
from .sheets_sync import (
    pull_edits_from_gsheets_cli,
    sync_all_4stage_tabs_to_gsheets_cli,
    sync_leads_to_gsheets_cli,
)
from .store import FirestoreStore, StateStore


class AdkReasonRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=4000)
    user_id: str = Field(default="founder", min_length=1, max_length=64)
    session_id: str | None = Field(default=None, max_length=64)
    model: str | None = Field(default=None, max_length=64)


def create_app(
    store: StateStore | None = None,
    audit_runner: Callable[..., dict[str, Any]] | None = None,
    workspace_publisher: Callable[..., dict[str, Any]] | None = None,
    maintenance_probe: Callable[..., dict[str, Any]] | None = None,
    qa_probe: Callable[..., dict[str, Any]] | None = None,
    adk_runner: Callable[..., Any] | None = None,
    auth_mode: str | None = None,
    signing_secret: str | None = None,
    founder_api_key: str | None = None,
    allowed_emails: str | None = None,
    oidc_verifier: Callable[..., dict[str, Any]] | None = None,
    vps_config: VpsConfig | None = None,
    vps_runner: VpsCommandRunner | None = None,
    vps_agent_client: HttpsAgentVpsClient | None = None,
) -> FastAPI:
    if store is None:
        backend = os.getenv("TKV_STORE_BACKEND", "").lower()
        if backend == "firestore":
            project = os.getenv("GOOGLE_CLOUD_PROJECT", "thietkevip")
            store = FirestoreStore(project=project)
        else:
            state_file = os.getenv("TKV_STATE_FILE")
            store = StateStore(Path(state_file) if state_file else None)
    auth = FounderAuthManager(
        store=store,
        auth_mode=auth_mode,
        allowed_emails=allowed_emails,
        signing_secret=signing_secret,
        founder_api_key=founder_api_key,
        oidc_verifier=oidc_verifier,
    )
    engine = OrchestratorEngine(store)
    runner = audit_runner or run_audit_auto
    sales = SalesEngineService(store=store, audit_runner=runner)
    proposals = ProposalService(store=store, orchestrator=engine, workspace_publisher=workspace_publisher)
    delivery = DeliveryService(store=store, orchestrator=engine, qa_probe=qa_probe)
    maintenance = MaintenanceService(store=store, probe_fn=maintenance_probe)
    demos = DemoService(store=store, orchestrator=engine)
    change_requests = ChangeRequestService(store=store, orchestrator=engine, qa_probe=qa_probe)
    handover_secrets = HandoverSecretService(store=store, server_pepper=auth._signing_secret)
    handover_packages = HandoverPackageService(store=store, delivery=delivery)
    wp_vps = WordPressVpsService(
        store=store,
        delivery=delivery,
        secrets_svc=handover_secrets,
        config=vps_config,
        runner=vps_runner,
        agent_client=vps_agent_client,
    )

    app_kwargs: dict[str, Any] = {"title": "THIETKEVIP Orchestrator", "version": APP_VERSION}
    if auth.enabled:
        app_kwargs.update({"docs_url": None, "redoc_url": None, "openapi_url": None})
    app = FastAPI(**app_kwargs)
    app.add_middleware(GZipMiddleware, minimum_size=1000)
    app.state.auth = auth
    app.state.engine = engine
    app.state.sales = sales
    app.state.proposals = proposals
    app.state.delivery = delivery
    app.state.maintenance = maintenance
    app.state.demos = demos
    app.state.change_requests = change_requests
    app.state.handover_secrets = handover_secrets
    app.state.handover_packages = handover_packages
    app.state.wp_vps = wp_vps
    adk_exec = adk_runner or run_adk_reasoning

    static_dir = Path(__file__).resolve().parent / "static"
    static_index = static_dir / "index.html"
    static_login = static_dir / "login.html"
    static_secret_view = static_dir / "secret_view.html"
    if static_dir.exists():
        app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

    def _client_ip(request: Request) -> str:
        xff = request.headers.get("x-forwarded-for", "").strip()
        if xff:
            return xff.split(",")[0].strip()
        return request.client.host if request.client else "unknown"

    public_origin_host = (urlparse(os.getenv("TKV_PUBLIC_API_ORIGIN", "")).netloc or "").strip().lower()
    extra_csrf_hosts = (public_origin_host,) if public_origin_host else ()

    def _is_https(request: Request) -> bool:
        # Local `gcloud run services proxy` speaks HTTP to browser and HTTPS to Cloud Run
        if is_local_proxy_origin(request.headers.get("origin"), request.headers.get("referer")):
            return False
        proto = request.headers.get("x-forwarded-proto", "").split(",")[0].strip().lower()
        return proto == "https" or request.url.scheme == "https"

    def _request_host(request: Request) -> str:
        return (
            request.headers.get("x-forwarded-host", "").split(",")[0].strip()
            or request.headers.get("host", "").strip()
        )

    def _set_session_cookie(response: Any, request: Request, token: str, max_age: int) -> None:
        response.set_cookie(
            key=SESSION_COOKIE_NAME,
            value=token,
            max_age=max_age,
            httponly=True,
            secure=_is_https(request),
            samesite="lax",
            path="/",
        )

    @app.middleware("http")
    async def founder_security_middleware(request: Request, call_next: Any) -> Any:
        path = request.url.path
        method = request.method.upper()

        if auth.enabled:
            is_public_get = method == "GET" and (
                path in ("/health", "/", "/login", "/auth/status")
                or path.startswith("/handover-secret/")
            )
            is_public_post = method == "POST" and (
                path in ("/auth/login", "/auth/logout", "/auth/setup-password")
                or (path.startswith("/handover-secret/") and path.endswith("/reveal"))
            )

            if is_public_post:
                if not is_same_origin_request(
                    request.headers.get("origin"),
                    request.headers.get("referer"),
                    _request_host(request),
                    extra_allowed_hosts=extra_csrf_hosts,
                ):
                    return JSONResponse(
                        {"detail": "Yêu cầu bị chặn vì sai nguồn gốc trình duyệt (CSRF)."},
                        status_code=403,
                        headers={"Cache-Control": "no-store"},
                    )
            elif not is_public_get:
                session = auth.verify_session(request.cookies.get(SESSION_COOKIE_NAME))
                api_key_ok = auth.verify_api_key(request.headers.get("x-founder-key"))
                scheduler_sa: str | None = None
                if (
                    not session
                    and not api_key_ok
                    and method == "POST"
                    and path in ("/workflows/wf10/scheduled-sweep", "/ops/cleanup-expired")
                ):
                    scheduler_sa = auth.verify_scheduler_oidc(request.headers.get("authorization"))
                if not session and not api_key_ok and not scheduler_sa:
                    if method == "GET" and (path.endswith("/preview") or path.endswith("/staging-preview") or path.endswith("/export-html") or path.endswith("/download") or "/docs/" in path) and "text/html" in request.headers.get("accept", ""):
                        return RedirectResponse(url=f"/login?next={quote(path, safe='/')}", status_code=302)
                    return JSONResponse(
                        {"detail": "Vui lòng đăng nhập tài khoản Giám đốc THIETKEVIP để tiếp tục."},
                        status_code=401,
                        headers={"Cache-Control": "no-store"},
                    )
                if session and not api_key_ok and not scheduler_sa and method in ("POST", "PUT", "PATCH", "DELETE"):
                    if not is_same_origin_request(
                        request.headers.get("origin"),
                        request.headers.get("referer"),
                        _request_host(request),
                        extra_allowed_hosts=extra_csrf_hosts,
                    ):
                        return JSONResponse(
                            {"detail": "Yêu cầu bị chặn vì sai nguồn gốc trình duyệt (CSRF)."},
                            status_code=403,
                            headers={"Cache-Control": "no-store"},
                        )
                request.state.founder_email = (
                    session["sub"]
                    if session
                    else (scheduler_sa or sorted(auth.allowed_emails)[0])
                )

        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN" if path.endswith("/preview") else "DENY")
        if path.startswith(("/auth/", "/dashboard/", "/handover-secret/")) or path in ("/", "/login"):
            response.headers.setdefault("Cache-Control", "no-store")
        if path.startswith("/handover-secret/"):
            response.headers.setdefault("X-Robots-Tag", "noindex, nofollow, noarchive")
        return response

    @app.get("/", response_class=HTMLResponse)
    def founder_control_center(request: Request) -> HTMLResponse:
        if auth.enabled:
            session = auth.verify_session(request.cookies.get(SESSION_COOKIE_NAME))
            if not session:
                if not static_login.exists():
                    raise HTTPException(status_code=500, detail="Login UI bundle missing")
                return HTMLResponse(content=static_login.read_text(encoding="utf-8"), headers={"Cache-Control": "no-store"})
        if not static_index.exists():
            raise HTTPException(status_code=500, detail="Control Center UI bundle missing")
        return HTMLResponse(content=static_index.read_text(encoding="utf-8"), headers={"Cache-Control": "no-store"})

    @app.get("/login", response_class=HTMLResponse)
    def login_page(request: Request) -> Any:
        if not auth.enabled:
            return RedirectResponse(url="/", status_code=302)
        if auth.verify_session(request.cookies.get(SESSION_COOKIE_NAME)):
            return RedirectResponse(url="/", status_code=302)
        if not static_login.exists():
            raise HTTPException(status_code=500, detail="Login UI bundle missing")
        return HTMLResponse(content=static_login.read_text(encoding="utf-8"), headers={"Cache-Control": "no-store"})

    @app.get("/auth/status")
    def auth_status(request: Request) -> dict[str, Any]:
        if not auth.enabled:
            return {
                "auth_enabled": False,
                "authenticated": True,
                "setup_required": False,
                "email": sorted(auth.allowed_emails)[0],
            }
        session = auth.verify_session(request.cookies.get(SESSION_COOKIE_NAME))
        setup_required = not auth.is_password_configured()
        return {
            "auth_enabled": True,
            "authenticated": bool(session),
            "setup_required": setup_required,
            "email": session["sub"] if session else None,
            "setup_email_hint": sorted(auth.allowed_emails)[0] if setup_required else None,
        }

    @app.get("/auth/me")
    def auth_me(request: Request) -> dict[str, Any]:
        if not auth.enabled:
            return {"authenticated": True, "auth_enabled": False, "email": sorted(auth.allowed_emails)[0]}
        email = getattr(request.state, "founder_email", None)
        if not email:
            raise HTTPException(status_code=401, detail="Chưa đăng nhập")
        return {"authenticated": True, "auth_enabled": True, "email": email}

    @app.post("/auth/setup-password")
    def auth_setup_password(req: SetupPasswordRequest, request: Request) -> JSONResponse:
        if not auth.enabled:
            raise HTTPException(status_code=400, detail="Chế độ xác thực ứng dụng chưa được bật")
        try:
            res = auth.setup_initial_password(req.email, req.password, req.confirm_password)
        except PermissionError as e:
            raise HTTPException(status_code=403, detail=str(e)) from e
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e)) from e
        token = auth.sign_session(res["email"], ttl_seconds=REMEMBER_TTL_SECONDS, epoch=res["session_epoch"])
        resp = JSONResponse({"ok": True, "email": res["email"]})
        _set_session_cookie(resp, request, token, REMEMBER_TTL_SECONDS)
        return resp

    @app.post("/auth/login")
    def auth_login(req: LoginRequest, request: Request) -> JSONResponse:
        if not auth.enabled:
            return JSONResponse({"ok": True, "email": sorted(auth.allowed_emails)[0]})
        ok, msg_or_email, status_code = auth.authenticate_credentials(req.email, req.password, _client_ip(request))
        if not ok:
            raise HTTPException(status_code=status_code, detail=msg_or_email)
        ttl = REMEMBER_TTL_SECONDS if req.remember_me else DEFAULT_TTL_SECONDS
        token = auth.sign_session(msg_or_email, ttl_seconds=ttl)
        resp = JSONResponse({"ok": True, "email": msg_or_email})
        _set_session_cookie(resp, request, token, ttl)
        return resp

    @app.post("/auth/logout")
    def auth_logout(request: Request) -> JSONResponse:
        session = auth.verify_session(request.cookies.get(SESSION_COOKIE_NAME)) if auth.enabled else None
        if session:
            store.append_event({
                "timestamp": utc_now_iso(),
                "type": "auth.logout",
                "severity": "info",
                "actor": "founder",
                "target_ref": session["sub"],
                "details": "Founder signed out",
            })
        resp = JSONResponse({"ok": True})
        resp.delete_cookie(key=SESSION_COOKIE_NAME, path="/")
        return resp

    @app.post("/auth/change-password")
    def auth_change_password(req: ChangePasswordRequest, request: Request) -> JSONResponse:
        if not auth.enabled:
            raise HTTPException(status_code=400, detail="Chế độ xác thực ứng dụng chưa được bật")
        email = getattr(request.state, "founder_email", sorted(auth.allowed_emails)[0])
        try:
            new_epoch = auth.change_password(email, req.current_password, req.new_password, req.confirm_password)
        except PermissionError as e:
            raise HTTPException(status_code=403, detail=str(e)) from e
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e)) from e
        token = auth.sign_session(email, ttl_seconds=REMEMBER_TTL_SECONDS, epoch=new_epoch)
        resp = JSONResponse({
            "ok": True,
            "email": email,
            "message": "Đã cập nhật mật khẩu quản trị mới và đăng xuất tất cả thiết bị khác.",
        })
        _set_session_cookie(resp, request, token, REMEMBER_TTL_SECONDS)
        return resp

    @app.get("/health")
    def health() -> dict[str, Any]:
        if auth.enabled:
            return {
                "status": "ok",
                "service": "tkv-orchestrator",
                "version": APP_VERSION,
                "auth_mode": auth.mode,
                "timestamp": utc_now_iso(),
            }
        return {
            "status": "ok",
            "service": "tkv-orchestrator",
            "version": APP_VERSION,
            "auth_mode": auth.mode,
            "storage_backend": store.backend_name,
            "adk_llm_enabled": is_adk_llm_enabled(),
            "adk_model": os.getenv("ADK_MODEL", DEFAULT_ADK_MODEL),
            "timestamp": utc_now_iso(),
        }

    # --- Google ADK Free-Form LLM Reasoning (a00_orchestrator -> a03_website_audit) ---
    @app.post("/adk/reason")
    async def adk_reason(req: AdkReasonRequest) -> dict[str, Any]:
        if adk_runner is None and not is_adk_llm_enabled():
            raise HTTPException(status_code=503, detail="GEMINI_API_KEY is not configured for ADK reasoning")
        try:
            result = await adk_exec(
                prompt=req.prompt,
                user_id=req.user_id,
                session_id=req.session_id,
                model=req.model,
            )
        except AuditInputError as e:
            raise HTTPException(status_code=400, detail=str(e)) from e
        except RuntimeError as e:
            raise HTTPException(status_code=503, detail=str(e)) from e
        except Exception as e:
            code = getattr(e, "code", None)
            if code in (400, 401, 402, 403, 429):
                raise HTTPException(status_code=int(code), detail=f"Gemini API error ({code}): {e}") from e
            raise HTTPException(status_code=502, detail=f"ADK reasoning failed: {e}") from e

        engine._emit_event(
            "adk.reasoning.completed",
            "info",
            "A00",
            result.get("session_id", "adk"),
            f"agents={result.get('agents_invoked', [])} tools={len(result.get('tool_calls', []))}",
        )
        return result

    # --- A00 Task & Approval Endpoints ---
    @app.post("/tasks")
    def create_task(req: TaskCreateRequest) -> dict[str, Any]:
        task, deduplicated = engine.create_task(req)
        return {"task": task.model_dump(), "deduplicated": deduplicated}

    @app.get("/tasks")
    def list_tasks(
        status: TaskStatus | None = Query(default=None),
        to_agent: AgentId | None = Query(default=None),
        project_id: str | None = Query(default=None),
    ) -> dict[str, Any]:
        tasks = engine.list_tasks(status=status, to_agent=to_agent, project_id=project_id)
        return {"count": len(tasks), "tasks": [t.model_dump() for t in tasks]}

    @app.get("/tasks/{task_id}")
    def get_task(task_id: str) -> dict[str, Any]:
        try:
            return engine.get_task(task_id).model_dump()
        except NotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e

    @app.post("/tasks/{task_id}/transition")
    def transition_task(task_id: str, req: TaskTransitionRequest) -> dict[str, Any]:
        try:
            return engine.transition_task(task_id, req).model_dump()
        except NotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e
        except PermissionDeniedError as e:
            raise HTTPException(status_code=403, detail=str(e)) from e
        except StateConflictError as e:
            raise HTTPException(status_code=409, detail=str(e)) from e

    @app.get("/approvals")
    def list_approvals(status: ApprovalStatus | None = Query(default=None)) -> dict[str, Any]:
        items = engine.list_approvals(status=status)
        return {"count": len(items), "approvals": [a.model_dump() for a in items]}

    @app.post("/approvals/{approval_id}/decide")
    def decide_approval(approval_id: str, req: ApprovalDecisionRequest) -> dict[str, Any]:
        try:
            return engine.decide_approval(approval_id, req).model_dump()
        except NotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e
        except PermissionDeniedError as e:
            raise HTTPException(status_code=403, detail=str(e)) from e
        except StateConflictError as e:
            raise HTTPException(status_code=409, detail=str(e)) from e

    # --- WF03 Website Audit ---
    @app.post("/workflows/wf03/audit")
    def run_wf03_audit(req: AuditWorkflowRequest) -> dict[str, Any]:
        try:
            clean_url = validate_public_url(req.url)
        except AuditInputError as e:
            raise HTTPException(status_code=400, detail=str(e)) from e

        date_tag = req.date_tag or datetime.now(timezone.utc).strftime("%Y-%m-%d")
        idem = f"wf03:{clean_url}:{req.strategy}:{date_tag}"
        task, dedup = engine.create_task(
            TaskCreateRequest(
                project_id=req.project_id,
                from_agent=AgentId.A00,
                to_agent=AgentId.A03,
                task_type="website_audit",
                priority=Priority.HIGH,
                input_reference=clean_url,
                expected_output="audit_report/v1",
                acceptance_criteria=["has_evidence", "no_fabricated_psi", "robots_respected"],
                idempotency_key=idem,
            )
        )
        if dedup and task.output_reference:
            existing = store.get_audit(task.output_reference)
            if existing is not None:
                return {"deduplicated": True, "task": task.model_dump(), "audit": existing}

        if task.status == TaskStatus.ASSIGNED:
            engine.transition_task(task.task_id, TaskTransitionRequest(actor=AgentId.A03, to_status=TaskStatus.RUNNING))

        try:
            report = runner(url=clean_url, strategy=req.strategy)
        except AuditInputError as e:
            engine.transition_task(task.task_id, TaskTransitionRequest(actor=AgentId.A03, to_status=TaskStatus.FAILED, note=str(e)))
            raise HTTPException(status_code=400, detail=str(e)) from e
        except (AuditExecutionError, TimeoutError, Exception) as e:
            engine.transition_task(task.task_id, TaskTransitionRequest(actor=AgentId.A03, to_status=TaskStatus.FAILED, note=str(e)))
            raise HTTPException(status_code=502, detail=str(e)) from e

        audit_id = report["audit_id"]
        store.put_audit(audit_id, report)
        updated = engine.transition_task(
            task.task_id,
            TaskTransitionRequest(
                actor=AgentId.A03,
                to_status=TaskStatus.NEEDS_REVIEW,
                output_reference=audit_id,
                evidence=report.get("findings", []),
                note="Audit completed; pending A09 QA / Founder review",
            ),
        )
        return {"deduplicated": False, "task": updated.model_dump(), "audit": report}

    # --- Phase 3: A02 Lead Generation & WF02 Qualification ---
    @app.post("/leads")
    def ingest_lead(req: LeadIngestRequest) -> dict[str, Any]:
        try:
            return sales.ingest_lead(req)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e)) from e

    @app.get("/leads")
    def list_leads(
        niche: LeadNiche | None = Query(default=None),
        lead_class: LeadClass | None = Query(default=None),
        status: LeadStatus | None = Query(default=None),
    ) -> dict[str, Any]:
        items = sales.list_leads(niche=niche, lead_class=lead_class, status=status)
        return {"count": len(items), "leads": [x.model_dump() for x in items]}

    @app.patch("/leads/{lead_id}")
    def update_lead(lead_id: str, req: LeadUpdateRequest) -> dict[str, Any]:
        try:
            return sales.update_lead(lead_id, req).model_dump()
        except NotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e)) from e

    @app.post("/leads/{lead_id}/qualify")
    def qualify_lead(lead_id: str, req: QualifyLeadRequest) -> dict[str, Any]:
        try:
            return sales.qualify_lead(lead_id, req)
        except NotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e
        except AuditInputError as e:
            raise HTTPException(status_code=400, detail=str(e)) from e
        except (AuditExecutionError, TimeoutError) as e:
            raise HTTPException(status_code=502, detail=str(e)) from e

    @app.post("/leads/{lead_id}/dismiss")
    def dismiss_lead(lead_id: str, req: LeadDismissRequest) -> dict[str, Any]:
        try:
            return sales.dismiss_lead(lead_id, req).model_dump()
        except NotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e

    @app.post("/workflows/wf01/discover")
    def wf01_discover(req: DiscoverWebsiteLeadRequest) -> dict[str, Any]:
        try:
            return sales.discover_and_qualify(req)
        except (ValueError, AuditInputError) as e:
            raise HTTPException(status_code=400, detail=str(e)) from e
        except (AuditExecutionError, TimeoutError) as e:
            raise HTTPException(status_code=502, detail=str(e)) from e

    @app.post("/crm/sync-sheets")
    def sync_sheets(spreadsheet_id: str = Query(min_length=10)) -> dict[str, Any]:
        try:
            return sync_leads_to_gsheets_cli(store=store, spreadsheet_id=spreadsheet_id)
        except Exception as e:
            raise HTTPException(status_code=502, detail=str(e)) from e

    @app.post("/crm/sync-all")
    def sync_all_sheets(spreadsheet_id: str = Query(default="1je6IHnzXD0Yuqs1_zW2H99x1DgDgq4LTUOAirRkPsDw", min_length=10)) -> dict[str, Any]:
        try:
            return sync_all_4stage_tabs_to_gsheets_cli(store=store, spreadsheet_id=spreadsheet_id)
        except Exception as e:
            raise HTTPException(status_code=502, detail=str(e)) from e

    @app.post("/crm/pull-sheets")
    def pull_sheets(spreadsheet_id: str = Query(min_length=10)) -> dict[str, Any]:
        try:
            return pull_edits_from_gsheets_cli(store=store, spreadsheet_id=spreadsheet_id)
        except Exception as e:
            raise HTTPException(status_code=502, detail=str(e)) from e

    # --- Phase 3: WF04 Sales Proposal Generator & Audit QA Approval ---
    @app.post("/audits/{audit_id}/approve")
    def approve_audit(audit_id: str, req: AuditApproveRequest) -> dict[str, Any]:
        try:
            return proposals.approve_audit(audit_id, req)
        except NotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e
        except PermissionDeniedError as e:
            raise HTTPException(status_code=403, detail=str(e)) from e

    @app.post("/workflows/wf04/proposal")
    def wf04_generate_proposal(req: ProposalGenerateRequest) -> dict[str, Any]:
        try:
            return proposals.generate_proposal(req)
        except NotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e
        except StateConflictError as e:
            raise HTTPException(status_code=409, detail=str(e)) from e
        except Exception as e:
            raise HTTPException(status_code=502, detail=str(e)) from e

    @app.get("/proposals")
    def list_proposals() -> dict[str, Any]:
        items = sorted(store.all_proposals(), key=lambda p: p.created_at, reverse=True)
        return {"count": len(items), "proposals": [p.model_dump() for p in items]}

    @app.get("/proposals/{proposal_id}")
    def get_proposal(proposal_id: str) -> dict[str, Any]:
        prop = store.get_proposal(proposal_id)
        if prop is None:
            raise HTTPException(status_code=404, detail=f"Proposal {proposal_id} not found")
        return prop.model_dump()

    # --- Stage 1 (4-stage model): Redesign Demo Packs, Live Preview & Revision ---
    @app.get("/stage1/demo-packs")
    def list_demo_packs() -> dict[str, Any]:
        items = sorted(
            store.all_demo_packs(),
            key=lambda x: (int(x.get("version") or 1), str(x.get("created_at", ""))),
            reverse=True,
        )
        return {"count": len(items), "demo_packs": [{k: v for k, v in it.items() if k != "html_content"} for it in items]}

    @app.get("/stage1/demo-packs/{pack_id}")
    def get_demo_pack(pack_id: str) -> dict[str, Any]:
        pack = store.get_demo_pack(pack_id)
        if pack is None:
            raise HTTPException(status_code=404, detail=f"Demo pack {pack_id} not found")
        return {k: v for k, v in pack.items() if k != "html_content"}

    @app.get("/stage1/demo-packs/{pack_id}/preview", response_class=HTMLResponse)
    def preview_demo_pack(pack_id: str) -> HTMLResponse:
        pack = store.get_demo_pack(pack_id)
        if pack is None:
            raise HTTPException(status_code=404, detail=f"Demo pack {pack_id} not found")
        html_doc = pack.get("html_content")
        if not html_doc:
            lp = pack.get("local_path")
            if lp and Path(lp).exists():
                html_doc = Path(lp).read_text(encoding="utf-8")
            elif pack.get("content") and pack.get("profile"):
                prof = {**pack["profile"], "domain": pack["domain"], "final_url": pack.get("source_url") or f"https://{pack['domain']}"}
                html_doc = render_demo_html(
                    pack["content"],
                    prof,
                    str(pack.get("expires_at") or utc_now_iso()),
                    color_override=str(pack.get("color_override") or ""),
                    layout_style=str(pack.get("layout_style") or "b2b_classic"),
                )
        if not html_doc:
            raise HTTPException(status_code=404, detail=f"No preview HTML available for {pack_id}")
        html_doc = inject_demo_header_guard(html_doc)
        return HTMLResponse(
            content=html_doc,
            headers={
                "X-Robots-Tag": "noindex, nofollow, noarchive",
                "Referrer-Policy": "no-referrer",
            },
        )

    @app.post("/stage1/demo-packs/build-from-lead")
    def build_demo_from_lead(req: BuildDemoFromLeadRequest) -> dict[str, Any]:
        try:
            return demos.build_from_lead(req)
        except KeyError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e)) from e
        except Exception as e:
            raise HTTPException(status_code=502, detail=str(e)) from e

    @app.post("/stage1/demo-packs/{pack_id}/redesign")
    def redesign_demo_pack(pack_id: str, req: DemoRedesignRequest) -> dict[str, Any]:
        try:
            return demos.request_redesign(pack_id, req)
        except KeyError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e)) from e
        except Exception as e:
            raise HTTPException(status_code=502, detail=str(e)) from e

    @app.post("/stage1/demo-packs/{pack_id}/approve")
    def approve_demo_pack_version(pack_id: str, req: DemoApproveVersionRequest) -> dict[str, Any]:
        try:
            return demos.approve_version(pack_id, req)
        except KeyError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e
        except PermissionDeniedError as e:
            raise HTTPException(status_code=403, detail=str(e)) from e
        except StateConflictError as e:
            raise HTTPException(status_code=409, detail=str(e)) from e

    @app.get("/stage1/demo-packs/{pack_id}/implementation-form")
    def stage1_get_implementation_form(
        pack_id: str,
        implementation_type: ImplementationType = Query(default=ImplementationType.CUSTOM_WEB),
    ) -> dict[str, Any]:
        try:
            return build_implementation_form(store, pack_id=pack_id, implementation_type=implementation_type)
        except NotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e

    @app.post("/stage1/demo-packs/{pack_id}/approve-and-configure")
    def stage1_approve_and_configure(pack_id: str, req: ApproveAndConfigureRequest) -> dict[str, Any]:
        try:
            return approve_demo_and_configure_project(
                pack_id,
                req,
                store=store,
                demos=demos,
                delivery=delivery,
            )
        except NotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e
        except PermissionDeniedError as e:
            raise HTTPException(status_code=403, detail=str(e)) from e
        except StateConflictError as e:
            raise HTTPException(status_code=409, detail=str(e)) from e
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e)) from e

    # --- Phase 4–5: WF05 Onboarding, WF06 PM, WF07 UX/UI, WF08 WP Staging, WF09 QA, WF10 Maintenance ---
    @app.post("/workflows/wf05/onboard")
    def wf05_onboard(req: OnboardRequest) -> dict[str, Any]:
        try:
            return delivery.onboard_customer(req)
        except NotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e
        except StateConflictError as e:
            raise HTTPException(status_code=409, detail=str(e)) from e
        except Exception as e:
            raise HTTPException(status_code=502, detail=str(e)) from e

    @app.get("/projects")
    def list_projects() -> dict[str, Any]:
        items = sorted(store.all_projects(), key=lambda p: p.created_at, reverse=True)
        return {"count": len(items), "projects": [p.model_dump() for p in items]}

    @app.get("/projects/{project_id}")
    def get_project(project_id: str) -> dict[str, Any]:
        try:
            return delivery.get_project(project_id).model_dump()
        except NotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e

    @app.get("/projects/{project_id}/docs/{doc_kind}", response_class=HTMLResponse)
    def view_project_doc(project_id: str, doc_kind: str) -> HTMLResponse:
        try:
            proj = delivery.get_project(project_id)
        except NotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e

        clean_name = proj.customer_name.replace("[SIMULATION] ", "").strip()
        kind = doc_kind.strip().lower()
        if kind == "brief":
            md = render_project_brief_markdown(proj)
            html_out = render_crm_document_html(
                title=f"Kế hoạch Khởi động Dự án Website — {clean_name}",
                subtitle=f"Website: {proj.domain} · Gói {proj.package_code}",
                markdown_body=md,
                meta_badges=[f"Mã dự án: {proj.id}", f"Hợp đồng: {proj.contract_id}", "MÔ PHỎNG" if proj.is_simulation else "THỰC TẾ"],
            )
        elif kind in ("ux-ui", "uxui", "design"):
            md = render_ux_ui_spec_markdown(proj)
            html_out = render_crm_document_html(
                title=f"Bản chốt Giao diện & Bố cục Website — {clean_name}",
                subtitle=f"Website: {proj.domain} · Gói {proj.package_code}",
                markdown_body=md,
                meta_badges=[f"Mã dự án: {proj.id}", "Đã chốt thiết kế" if proj.design_frozen else "Đang rà soát"],
            )
        elif kind == "handover":
            apr = store.get_approval(proj.prod_deploy_approval_id) if proj.prod_deploy_approval_id else None
            prod_url = str((proj.wp_build_manifest or {}).get("production_url") or f"https://{proj.domain}")
            md = render_handover_markdown(proj, prod_url, approval=apr)
            html_out = render_crm_document_html(
                title=f"Hồ sơ Bàn giao Website & Hướng dẫn Sử dụng — {clean_name}",
                subtitle=f"Website chính thức: {prod_url}",
                markdown_body=md,
                meta_badges=[f"Mã dự án: {proj.id}", "Bảo hành 90 ngày", "MÔ PHỎNG" if proj.is_simulation else "THỰC TẾ"],
            )
        else:
            raise HTTPException(status_code=404, detail=f"Unsupported document kind: {doc_kind}")
        return HTMLResponse(
            content=html_out,
            headers={"X-Robots-Tag": "noindex, nofollow, noarchive", "Cache-Control": "no-store"},
        )

    @app.post("/projects/{project_id}/brief-approve")
    def approve_project_brief(project_id: str, req: ApproveGateRequest) -> dict[str, Any]:
        try:
            return delivery.approve_brief(project_id, req).model_dump()
        except NotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e

    @app.post("/projects/{project_id}/change-request")
    def project_change_request(project_id: str, req: ChangeRequestInput) -> dict[str, Any]:
        try:
            return delivery.create_change_request(project_id, req)
        except NotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e

    @app.post("/workflows/wf07/ux-ui/{project_id}")
    def wf07_produce_ux_ui(project_id: str, req: UXUIProduceRequest) -> dict[str, Any]:
        try:
            return delivery.produce_ux_ui(project_id, req).model_dump()
        except NotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e
        except StateConflictError as e:
            raise HTTPException(status_code=409, detail=str(e)) from e

    @app.post("/projects/{project_id}/design-freeze")
    def freeze_project_design(project_id: str, req: ApproveGateRequest) -> dict[str, Any]:
        try:
            return delivery.freeze_design(project_id, req).model_dump()
        except NotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e
        except StateConflictError as e:
            raise HTTPException(status_code=409, detail=str(e)) from e

    @app.get("/projects/{project_id}/staging-preview", response_class=HTMLResponse)
    def view_project_staging_preview(project_id: str) -> HTMLResponse:
        try:
            html_doc = delivery.render_staging_preview_html(project_id)
        except NotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e
        return HTMLResponse(
            content=html_doc,
            headers={
                "X-Robots-Tag": "noindex, nofollow, noarchive",
                "Referrer-Policy": "no-referrer",
                "Cache-Control": "no-store",
            },
        )

    @app.get("/projects/{project_id}/staging-placeholders")
    def get_project_staging_placeholders(project_id: str) -> dict[str, Any]:
        try:
            return delivery.get_staging_placeholders(project_id)
        except NotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e

    @app.post("/projects/{project_id}/staging-content")
    def update_project_staging_content(project_id: str, req: StagingContentUpdateRequest) -> dict[str, Any]:
        try:
            return delivery.update_staging_content(project_id, req)
        except NotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e

    @app.get("/projects/{project_id}/export-html")
    def export_project_clean_html(project_id: str) -> Response:
        try:
            filename, clean_html = delivery.export_clean_production_html(project_id)
        except NotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e
        return Response(
            content=clean_html.encode("utf-8"),
            media_type="text/html; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"',
                "Cache-Control": "no-store",
            },
        )

    @app.post("/projects/{project_id}/payments")
    def add_project_payment(project_id: str, req: PaymentAddRequest) -> dict[str, Any]:
        try:
            return delivery.add_payment(project_id, req).model_dump()
        except NotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e

    @app.patch("/projects/{project_id}/payments/{payment_id}")
    def update_project_payment(project_id: str, payment_id: str, req: PaymentUpdateRequest) -> dict[str, Any]:
        try:
            return delivery.update_payment(project_id, payment_id, req).model_dump()
        except NotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e

    @app.post("/workflows/wf08/probe-staging")
    def wf08_probe_staging(req: StagingProbeRequest) -> dict[str, Any]:
        return delivery.probe_staging(req)

    @app.post("/workflows/wf08/wp-env-check")
    def wf08_wp_env_check(req: WpEnvironmentCheckRequest) -> dict[str, Any]:
        return validate_wp_environment(req)

    @app.get("/vps/status")
    def get_vps_status() -> dict[str, Any]:
        try:
            return wp_vps.check_health()
        except VpsConfigError as e:
            return {
                "configured": False,
                "reachable": False,
                "safe_to_provision": False,
                "blockers": [str(e)],
                "warnings": [],
                "checked_at": utc_now_iso(),
            }
        except VpsConnectionError as e:
            raise HTTPException(status_code=502, detail=str(e)) from e

    @app.post("/workflows/wf08/wp-provision/{project_id}")
    def wf08_wp_provision_vps(project_id: str, req: WpVpsProvisionRequest, request: Request) -> dict[str, Any]:
        try:
            proto = request.headers.get("x-forwarded-proto", "").split(",")[0].strip().lower() or request.url.scheme
            host = request.headers.get("host", "").strip()
            origin = f"{proto}://{host}" if host else ""
            return wp_vps.provision_staging(project_id, req, public_origin=origin, actor="founder")
        except NotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e
        except VpsGuardError as e:
            raise HTTPException(status_code=403, detail=str(e)) from e
        except (ValueError, VpsConfigError) as e:
            raise HTTPException(status_code=400, detail=str(e)) from e
        except StateConflictError as e:
            raise HTTPException(status_code=409, detail=str(e)) from e
        except VpsConnectionError as e:
            raise HTTPException(status_code=502, detail=str(e)) from e

    @app.post("/projects/{project_id}/wp-export-db")
    def export_project_wp_db_vps(project_id: str) -> dict[str, Any]:
        try:
            return wp_vps.export_database(project_id, actor="founder")
        except NotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e
        except VpsGuardError as e:
            raise HTTPException(status_code=403, detail=str(e)) from e
        except VpsConfigError as e:
            raise HTTPException(status_code=400, detail=str(e)) from e
        except StateConflictError as e:
            raise HTTPException(status_code=409, detail=str(e)) from e
        except VpsConnectionError as e:
            raise HTTPException(status_code=502, detail=str(e)) from e

    @app.post("/projects/{project_id}/wp-cleanup-staging")
    def cleanup_project_wp_staging_vps(project_id: str, req: WpVpsCleanupRequest) -> dict[str, Any]:
        try:
            return wp_vps.cleanup_staging(project_id, req, actor="founder")
        except NotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e
        except VpsGuardError as e:
            raise HTTPException(status_code=403, detail=str(e)) from e
        except VpsConfigError as e:
            raise HTTPException(status_code=400, detail=str(e)) from e
        except StateConflictError as e:
            raise HTTPException(status_code=409, detail=str(e)) from e
        except VpsConnectionError as e:
            raise HTTPException(status_code=502, detail=str(e)) from e

    @app.post("/projects/{project_id}/wp-sql-attach")
    def attach_project_wp_sql(project_id: str, req: WpSqlAttachRequest) -> dict[str, Any]:
        try:
            proj = delivery.get_project(project_id)
        except NotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e
        check = verify_wp_sql_dump(req.sql_content)
        if not check["valid"]:
            raise HTTPException(status_code=400, detail=" | ".join(check["errors"]))
        proj.wp_sql_dump = req.sql_content.strip()
        proj.wp_sql_source_note = req.source_note.strip()
        proj.updated_at = utc_now_iso()
        proj.version += 1
        store.put_project(proj)
        store.append_event({
            "timestamp": proj.updated_at,
            "type": "project.wp_sql_attached",
            "severity": "info",
            "actor": "founder",
            "target_ref": project_id,
            "details": f"tables={check['tables_detected']}, bytes={check['size_bytes']}",
        })
        return {"project_id": project_id, "sql_verification": check}

    @app.post("/workflows/wf08/staging-build/{project_id}")
    def wf08_staging_build(project_id: str, req: StagingBuildRequest) -> dict[str, Any]:
        try:
            return delivery.record_staging_build(project_id, req).model_dump()
        except NotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e)) from e
        except PermissionDeniedError as e:
            raise HTTPException(status_code=403, detail=str(e)) from e
        except StateConflictError as e:
            raise HTTPException(status_code=409, detail=str(e)) from e

    @app.post("/workflows/wf09/qa/{project_id}")
    def wf09_run_qa(project_id: str, req: QARunRequest) -> dict[str, Any]:
        try:
            return delivery.run_qa(project_id, req)
        except NotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e
        except PermissionDeniedError as e:
            raise HTTPException(status_code=403, detail=str(e)) from e
        except StateConflictError as e:
            raise HTTPException(status_code=409, detail=str(e)) from e

    @app.post("/projects/{project_id}/handover")
    def complete_project_handover(project_id: str, req: HandoverRequest) -> dict[str, Any]:
        try:
            return delivery.complete_handover(project_id, req).model_dump()
        except NotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e
        except PermissionDeniedError as e:
            raise HTTPException(status_code=403, detail=str(e)) from e
        except StateConflictError as e:
            raise HTTPException(status_code=409, detail=str(e)) from e

    @app.patch("/projects/{project_id}/admin-access")
    def update_project_admin_access(project_id: str, req: AdminAccessUpdateRequest) -> dict[str, Any]:
        try:
            return delivery.update_admin_access(project_id, req).model_dump()
        except NotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e

    @app.post("/projects/{project_id}/handover-package")
    def create_project_handover_package(project_id: str) -> dict[str, Any]:
        try:
            return handover_packages.create_package(project_id, actor="founder")
        except NotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e
        except PermissionDeniedError as e:
            raise HTTPException(status_code=403, detail=str(e)) from e
        except StateConflictError as e:
            raise HTTPException(status_code=409, detail=str(e)) from e

    @app.get("/projects/{project_id}/handover-package/{package_id}/download")
    def download_project_handover_package(project_id: str, package_id: str) -> Response:
        try:
            filename, zip_bytes, pkg_meta = handover_packages.build_download_bytes(
                project_id,
                package_id,
                actor="founder",
            )
        except NotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e
        except StateConflictError as e:
            raise HTTPException(status_code=409, detail=str(e)) from e
        return Response(
            content=zip_bytes,
            media_type="application/zip",
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"',
                "X-Package-SHA256": str(pkg_meta.get("sha256") or ""),
                "Cache-Control": "no-store",
            },
        )

    @app.post("/projects/{project_id}/handover-secret")
    def create_project_handover_secret(project_id: str, req: HandoverSecretCreateRequest) -> dict[str, Any]:
        try:
            proj = delivery.get_project(project_id)
            return handover_secrets.create_secret(
                project_id=proj.id,
                domain=proj.domain,
                customer_name=proj.customer_name,
                implementation_type=proj.implementation_type.value,
                is_simulation=bool(proj.is_simulation),
                req=req,
                actor="founder",
            )
        except NotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e)) from e

    @app.get("/projects/{project_id}/handover-secrets")
    def list_project_handover_secrets(project_id: str) -> dict[str, Any]:
        try:
            delivery.get_project(project_id)
        except NotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e
        items = handover_secrets.list_for_project(project_id)
        return {"count": len(items), "secrets": items}

    @app.delete("/projects/{project_id}/handover-secret/{secret_id}")
    def revoke_project_handover_secret(project_id: str, secret_id: str) -> dict[str, Any]:
        try:
            return handover_secrets.revoke_secret(project_id, secret_id, actor="founder")
        except NotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e
        except StateConflictError as e:
            raise HTTPException(status_code=409, detail=str(e)) from e

    # --- Public One-Time Self-Destructing Secret Viewer (crawler-safe; burns ONLY on POST /reveal) ---
    @app.get("/handover-secret/{secret_id}", response_class=HTMLResponse)
    def handover_secret_page(secret_id: str) -> HTMLResponse:
        if not static_secret_view.exists():
            raise HTTPException(status_code=500, detail="Thiếu giao diện mở thông tin bảo mật.")
        return HTMLResponse(
            content=static_secret_view.read_text(encoding="utf-8"),
            headers={
                "X-Robots-Tag": "noindex, nofollow, noarchive",
                "Cache-Control": "no-store",
                "Referrer-Policy": "no-referrer",
            },
        )

    @app.get("/handover-secret/{secret_id}/status")
    def handover_secret_status(secret_id: str) -> dict[str, Any]:
        try:
            return handover_secrets.get_public_status(secret_id)
        except NotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e

    @app.post("/handover-secret/{secret_id}/reveal")
    def handover_secret_reveal(
        secret_id: str,
        req: HandoverSecretRevealRequest,
        request: Request,
    ) -> dict[str, Any]:
        try:
            return handover_secrets.reveal_once(
                secret_id,
                req.unlock_key,
                client_ip=_client_ip(request),
            )
        except NotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e
        except PermissionDeniedError as e:
            raise HTTPException(status_code=403, detail=str(e)) from e
        except StateConflictError as e:
            raise HTTPException(status_code=410, detail=str(e)) from e

    @app.post("/workflows/wf10/maintenance-check")
    def wf10_maintenance_check(req: MaintenanceCheckRequest) -> dict[str, Any]:
        try:
            return maintenance.run_check(req).model_dump()
        except AuditInputError as e:
            raise HTTPException(status_code=400, detail=str(e)) from e

    @app.post("/workflows/wf10/scheduled-sweep")
    def wf10_scheduled_sweep(req: ScheduledSweepRequest | None = None) -> dict[str, Any]:
        return run_scheduled_maintenance_sweep(
            store=store,
            maintenance=maintenance,
            req=req or ScheduledSweepRequest(),
        )

    @app.post("/ops/cleanup-expired")
    def ops_cleanup_expired() -> dict[str, Any]:
        return run_expired_data_cleanup(store=store, actor="founder")

    @app.post("/ops/purge-simulations")
    def ops_purge_simulations() -> dict[str, Any]:
        return run_purge_simulations(store=store, actor="founder")

    @app.get("/maintenance")
    def list_maintenance() -> dict[str, Any]:
        items = sorted(store.all_maintenance_checks(), key=lambda m: m.checked_at, reverse=True)
        return {"count": len(items), "checks": [m.model_dump() for m in items]}

    # --- Stage 4 (4-stage model, WF12): Change Request Loop -> Gate 4 -> Return to Stage 3 ---
    @app.post("/stage4/change-requests")
    def stage4_create_cr(req: Stage4CRCreateRequest) -> dict[str, Any]:
        try:
            return change_requests.create_request(req)
        except NotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e

    @app.get("/stage4/change-requests")
    def stage4_list_crs(
        project_id: str | None = Query(default=None),
        status: CRStatus | None = Query(default=None),
    ) -> dict[str, Any]:
        items = change_requests.list_requests(project_id=project_id, status=status)
        return {"count": len(items), "change_requests": [c.model_dump() for c in items]}

    @app.post("/stage4/change-requests/{cr_id}/start")
    def stage4_start_cr(cr_id: str, req: Stage4CRStartRequest) -> dict[str, Any]:
        try:
            return change_requests.start_work(cr_id, req).model_dump()
        except NotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e
        except PermissionDeniedError as e:
            raise HTTPException(status_code=403, detail=str(e)) from e

    @app.post("/stage4/change-requests/{cr_id}/complete")
    def stage4_complete_cr(cr_id: str, req: Stage4CRCompleteRequest) -> dict[str, Any]:
        try:
            return change_requests.complete_request(cr_id, req)
        except NotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e
        except PermissionDeniedError as e:
            raise HTTPException(status_code=403, detail=str(e)) from e
        except StateConflictError as e:
            raise HTTPException(status_code=409, detail=str(e)) from e

    @app.get("/dashboard/summary")
    def dashboard_summary() -> dict[str, Any]:
        base = engine.dashboard_summary()
        leads = store.all_leads()
        projs = store.all_projects()
        base["leads_total"] = len(leads)
        base["leads_qualified"] = sum(1 for x in leads if x.lead_class in (LeadClass.A, LeadClass.B))
        base["proposals_total"] = len(store.all_proposals())
        base["demo_packs_total"] = len(store.all_demo_packs())
        base["projects_live_total"] = sum(1 for p in projs if not p.is_simulation)
        base["projects_simulation_total"] = sum(1 for p in projs if p.is_simulation)
        base["maintenance_checks_total"] = len(store.all_maintenance_checks())
        crs = store.all_change_requests()
        base["change_requests_total"] = len(crs)
        base["change_requests_open"] = sum(1 for c in crs if c.status not in (CRStatus.DONE, CRStatus.CANCELLED, CRStatus.REJECTED))
        return base

    @app.get("/dashboard/full")
    def dashboard_full() -> dict[str, Any]:
        summary = engine.dashboard_summary()
        leads = sorted(
            store.all_leads(),
            key=lambda x: (x.score if x.score is not None else -1, x.updated_at),
            reverse=True,
        )
        proposals_list = sorted(store.all_proposals(), key=lambda p: p.created_at, reverse=True)
        approvals_list = engine.list_approvals()
        pending_approvals = [a.model_dump() for a in approvals_list if a.status == ApprovalStatus.PENDING]
        decided_approvals = [a.model_dump() for a in approvals_list if a.status != ApprovalStatus.PENDING][:20]
        tasks_list = engine.list_tasks()[:30]
        audits_raw = store.all_audits()
        audits_compact = []
        for a in sorted(audits_raw, key=lambda x: str(x.get("audited_at", "")), reverse=True):
            psi = a.get("psi") or {}
            audits_compact.append({
                "audit_id": a.get("audit_id") or a.get("id"),
                "url": a.get("final_url") or a.get("url") or "",
                "scope": a.get("scope", "single_page"),
                "status": a.get("status", "needs_review"),
                "reviewed_by": a.get("reviewed_by"),
                "opportunity_score": a.get("opportunity_score", 0),
                "findings_count": len(a.get("findings", [])) if isinstance(a.get("findings"), list) else a.get("pages_audited", 0),
                "psi_scores": psi.get("scores") if not psi.get("skipped") else None,
                "psi_metrics": psi.get("metricsText") if not psi.get("skipped") else psi.get("reason"),
                "report_doc_url": a.get("report_doc_url", ""),
                "audited_at": a.get("audited_at", ""),
            })

        leads_by_class = {"A": 0, "B": 0, "C": 0, "D": 0, "unscored": 0}
        for l in leads:
            key = l.lead_class.value if l.lead_class else "unscored"
            leads_by_class[key] = leads_by_class.get(key, 0) + 1

        pipeline_vnd = sum(p.total_vnd for p in proposals_list)
        all_projs = sorted(store.all_projects(), key=lambda p: p.created_at, reverse=True)
        live_projs = [p for p in all_projs if not p.is_simulation]
        sim_projs = [p for p in all_projs if p.is_simulation]
        live_customers = [c for c in store.all_customers() if not c.is_simulation]
        apr_status_by_id = {a.approval_id: a.status for a in approvals_list}

        # Deduplicate maintenance checks by canonical domain (latest check wins) & link matching project
        proj_by_id = {p.id: p for p in all_projs}
        proj_by_domain: dict[str, Any] = {}
        # Prefer live project over simulation when matching by domain, then most recent
        for p in sorted(all_projs, key=lambda x: (not x.is_simulation, x.created_at), reverse=True):
            dom_k = normalize_maintenance_domain(p.domain)
            if dom_k and dom_k not in proj_by_domain:
                proj_by_domain[dom_k] = p

        maint_sorted = sorted(store.all_maintenance_checks(), key=lambda m: m.checked_at, reverse=True)
        maint_dedup: list[dict[str, Any]] = []
        seen_maint_domains: set[str] = set()
        for m in maint_sorted:
            dom_k = normalize_maintenance_domain(m.url)
            if not dom_k or dom_k in seen_maint_domains:
                continue
            seen_maint_domains.add(dom_k)
            linked = proj_by_id.get(m.project_id) or proj_by_domain.get(dom_k)
            item = m.model_dump()
            try:
                item["url"] = normalize_maintenance_url(m.url)
            except Exception:
                item["url"] = m.url.rstrip("/")
            item["domain"] = dom_k
            item["linked_project_id"] = linked.id if linked else None
            item["is_simulation"] = bool(linked.is_simulation) if linked else False
            if linked:
                item["project_id"] = linked.id
            maint_dedup.append(item)

        # Ensure every handed-over (maintenance/live) project appears in Stage 3 even before first probe
        for p in all_projs:
            if p.stage.value in ("maintenance", "live"):
                dom_k = normalize_maintenance_domain(p.domain)
                if dom_k and dom_k not in seen_maint_domains:
                    seen_maint_domains.add(dom_k)
                    maint_dedup.append({
                        "id": f"MNT-PENDING-{p.id}",
                        "project_id": p.id,
                        "linked_project_id": p.id,
                        "domain": dom_k,
                        "url": f"https://{dom_k}",
                        "period": "",
                        "http_status": None,
                        "latency_ms": None,
                        "ssl_valid": None,
                        "ssl_expires_at": None,
                        "ssl_days_remaining": None,
                        "form_ok": None,
                        "backup_ok": True,
                        "backup_note": "",
                        "findings": [],
                        "status": "pending",
                        "checked_at": "",
                        "is_simulation": bool(p.is_simulation),
                    })
        maint_checks_payload = maint_dedup[:20]

        stages_count: dict[str, int] = {}
        for p in all_projs:
            key = f"{p.stage.value}{'_sim' if p.is_simulation else ''}"
            stages_count[key] = stages_count.get(key, 0) + 1

        # Batch-load handover secrets ONCE for all projects (eliminates N+1 Firestore queries)
        secrets_by_project = handover_secrets.group_all_by_project()
        demo_packs_summary = store.all_demo_packs_summary()

        projects_payload: list[dict[str, Any]] = []
        for p in all_projs:
            eff_prod_approved = bool(
                p.production_approved
                or (p.prod_deploy_approval_id and apr_status_by_id.get(p.prod_deploy_approval_id) == ApprovalStatus.APPROVED)
            )
            done_cnt = sum(
                1
                for m in p.milestones
                if m.status.value == "done" or (m.code == "M6" and eff_prod_approved)
            )
            latest_qa_rec = p.qa_reports[-1] if p.qa_reports else None
            paid_vnd = sum(pay.amount_vnd for pay in p.payments if pay.status == "paid")
            outstanding_vnd = sum(pay.amount_vnd for pay in p.payments if pay.status != "paid")
            has_internal_html = bool(p.custom_staging_html or (p.implementation_type.value == "custom_web" and p.source_demo_pack_id))
            projects_payload.append({
                "id": p.id,
                "contract_id": p.contract_id,
                "customer_name": p.customer_name,
                "domain": p.domain,
                "package_code": p.package_code,
                "implementation_type": p.implementation_type.value,
                "source_demo_pack_id": p.source_demo_pack_id,
                "blueprint_id": p.blueprint_id,
                "blueprint_version": p.blueprint_version,
                "has_internal_html": has_internal_html,
                "tech_stack": p.tech_stack,
                "repo_url": p.repo_url,
                "price_vnd": p.price_vnd,
                "paid_vnd": paid_vnd,
                "outstanding_vnd": outstanding_vnd,
                "payments": [pay.model_dump() for pay in p.payments],
                "admin_access": p.admin_access or {},
                "handover_secrets": secrets_by_project.get(p.id, []),
                "handover_packages": p.handover_packages or [],
                "wp_sql_attached": bool((p.wp_sql_dump or "").strip()),
                "wp_sql_source_note": p.wp_sql_source_note or "",
                "is_simulation": p.is_simulation,
                "stage": p.stage.value,
                "brief_approved": p.brief_approved,
                "design_frozen": p.design_frozen,
                "staging_ready": p.staging_ready,
                "qa_passed": p.qa_passed,
                "production_approved": eff_prod_approved,
                "milestones_done": done_cnt,
                "milestones_total": len(p.milestones),
                "milestones": [m.model_dump() for m in p.milestones],
                "drive_folder_url": p.drive_folder_url,
                "brief_doc_url": p.brief_doc_url,
                "ux_ui_doc_url": p.ux_ui_doc_url,
                "staging_url": p.staging_url,
                "handover_doc_url": p.handover_doc_url,
                "prod_deploy_approval_id": p.prod_deploy_approval_id,
                "wp_build_manifest": p.wp_build_manifest,
                "qa_rounds": len(p.qa_reports),
                "latest_qa": {
                    "id": latest_qa_rec.id,
                    "build_version": latest_qa_rec.build_version,
                    "staging_url": latest_qa_rec.staging_url,
                    "release_recommendation": latest_qa_rec.release_recommendation,
                    "probe_mode": latest_qa_rec.probe_mode,
                    "probe_summary": latest_qa_rec.probe_summary,
                    "checks_passed": latest_qa_rec.checks_passed,
                    "defects": [d.model_dump() for d in latest_qa_rec.defects],
                    "created_at": latest_qa_rec.created_at,
                } if latest_qa_rec else None,
            })

        real_revenue_vnd = sum(pay.amount_vnd for p in live_projs for pay in p.payments if pay.status == "paid")
        real_outstanding_vnd = sum(pay.amount_vnd for p in live_projs for pay in p.payments if pay.status != "paid")
        real_contracted_vnd = sum(p.price_vnd for p in live_projs)

        return {
            "data_type": "live_operational",
            "version": APP_VERSION,
            "storage_backend": store.backend_name,
            "auth_enabled": auth.enabled,
            "workspace_cli_available": is_workspace_cli_available(),
            "vps_configured": wp_vps.config.is_configured,
            "vps_staging_pattern": f"{wp_vps.config.staging_prefix}<du-an>.{wp_vps.config.staging_domain_suffix}",
            "founder_email": sorted(auth.allowed_emails)[0],
            "generated_at": utc_now_iso(),
            "workspace_links": {
                "drive_root": "https://drive.google.com/drive/folders/1wCAhQxs6Wf5NvRrsmcap6roTyquj43Ln",
                "crm_sheets": "https://docs.google.com/spreadsheets/d/1je6IHnzXD0Yuqs1_zW2H99x1DgDgq4LTUOAirRkPsDw/edit",
                "self_audit_doc": "https://docs.google.com/document/d/1uUgx6gGxmmydMG7upMr-zm1-PGHLFeeyO5jVnUL_DLA/edit",
                "gcp_budgets": "https://console.cloud.google.com/billing/01F438-E50047-83179D/budgets",
            },
            "business": {
                "leads_total": len(leads),
                "leads_by_class": leads_by_class,
                "leads_qualified_ab": leads_by_class["A"] + leads_by_class["B"],
                "demo_packs_total": len(demo_packs_summary),
                "proposals_total": len(proposals_list),
                "customers_total": len(live_customers),
                "active_projects": len(live_projs),
                "simulation_projects": len(sim_projs),
                "pipeline_value_vnd": pipeline_vnd,
                "contracted_value_vnd": real_contracted_vnd,
                "revenue_vnd": real_revenue_vnd,
                "outstanding_payments_vnd": real_outstanding_vnd,
                "leads": [l.model_dump() for l in leads],
                "demo_packs": [
                    {
                        "id": d.get("id"),
                        "version": d.get("version", 1),
                        "parent_pack_id": d.get("parent_pack_id"),
                        "blueprint_id": d.get("blueprint_id"),
                        "design_mode": d.get("design_mode", "template"),
                        "model_used": d.get("model_used") or d.get("content_source") or "",
                        "has_reference_image": bool(d.get("has_reference_image")),
                        "is_google_sites_template": bool(d.get("is_google_sites_template")),
                        "reference_url": d.get("reference_url", ""),
                        "source_images_count": d.get("source_images_count", 0),
                        "layout_style": d.get("layout_style", "b2b_classic"),
                        "color_override": d.get("color_override", ""),
                        "revision_feedback": d.get("revision_feedback", ""),
                        "revision_note": d.get("revision_note", ""),
                        "company_name": (d.get("content") or {}).get("brand_name") or (d.get("profile") or {}).get("site_name") or d.get("domain"),
                        "domain": d.get("domain"),
                        "niche": d.get("niche"),
                        "demo_url": d.get("demo_url", ""),
                        "preview_path": d.get("preview_path") or f"/stage1/demo-packs/{d.get('id')}/preview",
                        "report_doc_url": d.get("report_doc_url", ""),
                        "email_draft_id": d.get("email_draft_id", ""),
                        "email_markdown": d.get("email_markdown", ""),
                        "approval_id": d.get("approval_id"),
                        "status": d.get("status"),
                        "expires_at": d.get("expires_at"),
                        "psi_old": (((d.get("comparison") or {}).get("old") or {}).get("scores") or {}).get("performance"),
                        "psi_new": (((d.get("comparison") or {}).get("new") or {}).get("scores") or {}).get("performance"),
                        "lcp_old": ((d.get("comparison") or {}).get("old") or {}).get("lcp_s"),
                        "lcp_new": ((d.get("comparison") or {}).get("new") or {}).get("lcp_s"),
                        "cls_old": ((d.get("comparison") or {}).get("old") or {}).get("cls"),
                        "cls_new": ((d.get("comparison") or {}).get("new") or {}).get("cls"),
                        "resolved_count": len((d.get("comparison") or {}).get("resolved_finding_ids") or []),
                        "created_at": d.get("created_at"),
                    }
                    for d in sorted(
                        demo_packs_summary,
                        key=lambda x: (x.get("status") == "approved_to_send", int(x.get("version") or 1), str(x.get("created_at", ""))),
                        reverse=True,
                    )
                ],
                "proposals": [
                    {
                        "id": p.id,
                        "company_name": p.company_name,
                        "domain": p.domain,
                        "audit_id": p.audit_id,
                        "package_code": p.package_code.value,
                        "package_name": p.package_name,
                        "total_vnd": p.total_vnd,
                        "doc_url": p.doc_url,
                        "email_draft_id": p.email_draft_id,
                        "approval_id": p.approval_id,
                        "status": p.status,
                        "created_at": p.created_at,
                    }
                    for p in proposals_list
                ],
            },
            "ai_operations": {
                "adk_llm_enabled": is_adk_llm_enabled(),
                "adk_model": os.getenv("ADK_MODEL", DEFAULT_ADK_MODEL),
                "agents_registered": store.all_agents(),
                "tasks_total": summary["tasks_total"],
                "tasks_by_status": summary["tasks_by_status"],
                "workflow_success_rate_pct": summary["workflow_success_rate_pct"],
                "pending_approvals_count": len(pending_approvals),
                "pending_approvals": pending_approvals,
                "decided_approvals": decided_approvals,
                "tasks": [t.model_dump() for t in tasks_list],
                "recent_events": store.recent_events(25),
            },
            "production": {
                "audits_recorded": len(audits_compact),
                "audits": audits_compact,
                "projects_by_stage": stages_count,
                "projects": projects_payload,
                "maintenance_checks": maint_checks_payload,
                "change_requests": [c.model_dump() for c in change_requests.list_requests()],
            },
            "financial": {
                "gcp_tier": "Always Free (Firestore freeTier=true, Cloud Run min=0 max=3)",
                "gcp_spend_recorded_vnd": 0,
                "gemini_spend_recorded_vnd": 0,
                "proposal_pipeline_vnd": pipeline_vnd,
                "pipeline_note": "Tổng giá trị báo giá nháp đang chờ duyệt — không phải doanh thu đã chốt.",
            },
        }

    return app


app = create_app()
