const $ = (id) => document.getElementById(id);
    const fmtVnd = (n) => (Number(n || 0)).toLocaleString('vi-VN') + ' ₫';
    const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
    const shortTime = (iso) => iso ? iso.replace('T', ' ').slice(0, 16) : '—';
    const todayIso = () => new Date().toISOString().slice(0, 10);
    const normDomain = (u) => String(u || '').trim().toLowerCase().replace(/^https?:\/\//, '').replace(/^www\./, '').replace(/[/?#].*$/, '');
    const looksLikeSimulation = (s) => /\[(?:mô\s*phỏng|mo\s*phong|simulation|sim|test)\]/i.test(String(s || ''));

    // --- Non-blocking Busy / Result Progress Banner ---
    let __busyTimer = null;
    function startBusy(msg) {
      const box = $('busy-banner');
      const t0 = Date.now();
      box.className = 'open';
      $('busy-bar').style.display = 'block';
      $('busy-actions').innerHTML = '<span class="mono" id="busy-elapsed">0s</span>';
      $('busy-msg').textContent = `⏳ ${msg}`;
      clearInterval(__busyTimer);
      __busyTimer = setInterval(() => {
        const el = $('busy-elapsed');
        if (el) el.textContent = `${Math.floor((Date.now() - t0) / 1000)}s`;
      }, 1000);
      box.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }
    function finishBusy(msg, linkUrl = '', linkLabel = '') {
      clearInterval(__busyTimer);
      const box = $('busy-banner');
      if (!msg) { box.className = ''; return; }
      box.className = 'open done';
      $('busy-bar').style.display = 'none';
      $('busy-msg').textContent = `✓ ${msg}`;
      const linkHtml = linkUrl ? `<a class="btn-primary btn-sm" style="text-decoration:none;color:#fff;padding:5px 10px;border-radius:7px;font-weight:700" href="${esc(linkUrl)}" target="_blank" rel="noopener">${esc(linkLabel || '👁 Xem trước ↗')}</a>` : '';
      $('busy-actions').innerHTML = `${linkHtml}<button type="button" class="btn-subtle btn-sm" onclick="closeBusy()">Đóng</button>`;
    }
    function closeBusy() {
      clearInterval(__busyTimer);
      $('busy-banner').className = '';
    }

    // --- Reusable Decision Modal (replaces raw window.prompt) ---
    let __decHandler = null;
    function openDecisionModal({ title, desc, confirmLabel = '✓ Xác nhận', confirmClass = 'btn-approve', showNote = true, defaultNote = '', onConfirm }) {
      $('dec-title').textContent = title;
      $('dec-desc').textContent = desc;
      $('dec-note-wrap').style.display = showNote ? 'block' : 'none';
      $('dec-note').value = defaultNote || '';
      const btn = $('btn-dec-confirm');
      btn.textContent = confirmLabel;
      btn.className = confirmClass;
      btn.disabled = false;
      __decHandler = onConfirm;
      $('decision-modal').classList.add('open');
      if (showNote) $('dec-note').focus();
    }
    async function executeDecisionModal() {
      if (!__decHandler) return;
      const btn = $('btn-dec-confirm');
      const note = $('dec-note').value.trim();
      btn.disabled = true;
      try {
        await __decHandler(note);
        closeModal('decision-modal');
      } finally {
        btn.disabled = false;
      }
    }

    function showToast(msg, kind = 'ok') {
      const el = $('toast');
      el.textContent = msg; el.className = kind; el.style.display = 'block';
      clearTimeout(window.__toastTimer);
      window.__toastTimer = setTimeout(() => { el.style.display = 'none'; }, 5200);
    }
    function closeModal(id) { $(id).classList.remove('open'); }

    const STATUS_VI = {
      pending: 'Chờ duyệt',
      approved: 'Đã duyệt',
      rejected: 'Từ chối',
      expired: 'Hết hạn',
      in_progress_console: 'Thao tác trên Console',
      approved_and_verified: 'Đã duyệt & xác minh',
      built: 'Đã dựng Demo',
      awaiting_founder_approval: 'Chờ Founder duyệt gửi',
      approved_to_send: 'Đã duyệt gửi khách',
      revision_requested: 'Cần thiết kế lại',
      superseded: 'Đã thay thế',
      new: 'Mới',
      qualified: 'Đạt chuẩn',
      contacted: 'Đã liên hệ',
      call_booked: 'Đã hẹn gọi',
      audit_sold: 'Đã bán Audit',
      proposal: 'Đang đề xuất',
      won: 'Đã chốt HĐ',
      lost: 'Thất bại',
      disqualified: 'Loại',
      needs_review: 'Chờ rà soát',
      draft: 'Bản nháp',
      sent: 'Đã gửi',
      onboarding: 'Tiếp nhận',
      ux: 'Nghiên cứu UX',
      ui: 'Thiết kế UI',
      dev: 'Phát triển',
      qa: 'Kiểm thử QA',
      review: 'Nghiệm thu',
      live: 'Đang chạy thật',
      maintenance: 'Đang bảo trì',
      closed: 'Đã đóng',
      ok: 'Ổn định',
      warning: 'Cảnh báo',
      incident: 'Sự cố',
      analyzing: 'Đang phân tích',
      awaiting_approval: 'Chờ duyệt báo giá',
      in_progress: 'Đang triển khai',
      done: 'Hoàn tất',
      cancelled: 'Đã hủy',
      assigned: 'Đã giao',
      running: 'Đang chạy',
      completed: 'Hoàn thành',
      blocked: 'Đang khóa (chờ duyệt)',
      failed: 'Lỗi',
      enabled: 'Đang bật',
      disabled: 'Đang tắt',
      a: 'Hạng A', b: 'Hạng B', c: 'Hạng C', d: 'Hạng D',
    };
    const ACTION_VI = {
      send_redesign_demo: 'Gửi Bản xem thử & Báo cáo (G1)',
      final_quote: 'Báo giá chính thức (G2)',
      send_sales_proposal: 'Gửi Báo giá đề xuất (G2)',
      contract_sign: 'Ký hợp đồng (G2)',
      prod_deploy: 'Phát hành website chính thức (G3)',
      wordpress_production_deploy: 'Đưa website WordPress lên chạy chính thức (G3)',
      custom_web_production_deploy: 'Đưa website tự phát triển lên chạy chính thức (G3)',
      change_request_quote: 'Báo giá yêu cầu nâng cấp (G4)',
      stage4_change_request: 'Triển khai yêu cầu nâng cấp (G4)',
      scope_change: 'Thay đổi phạm vi dự án',
      scope_change_request: 'Yêu cầu bổ sung phạm vi dự án',
      bulk_outreach: 'Gửi tiếp cận hàng loạt',
      customer_data_delete: 'Xóa dữ liệu khách',
      customer_data_export: 'Xuất dữ liệu khách',
      payment: 'Thanh toán',
      iam_change: 'Thay đổi phân quyền hệ thống',
      legal_privacy: 'Pháp lý & quyền riêng tư',
      website_audit: 'Phân tích website',
    };
    const ACTOR_VI = {
      A00: 'Điều phối hệ thống',
      A01: 'Ban điều hành',
      A02: 'Tìm kiếm khách hàng',
      A03: 'Phân tích website',
      A04: 'Tư vấn báo giá',
      A05: 'Nghiên cứu trải nghiệm',
      A06: 'Thiết kế giao diện',
      A07: 'Lập trình website',
      A08: 'Hạ tầng & bảo mật',
      A09: 'Kiểm duyệt chất lượng',
      A10: 'Quản lý dự án',
      founder: 'Giám đốc',
      client: 'Khách hàng',
    };
    const actorLabel = (code) => {
      const k = String(code || '').trim();
      return ACTOR_VI[k] || ACTOR_VI[k.toLowerCase()] || (k || '—');
    };
    function humanizeImpact(text) {
      let s = String(text || '');
      s = s.replace(/^Authorize production deployment of\s+(\S+)\s+for\s+/i, 'Phê duyệt đưa website chính thức lên hoạt động (bản $1) cho ');
      s = s.replace(/\[GĐ4\s+feature_upgrade\]/gi, '[GĐ4 · Nâng cấp tính năng]');
      s = s.replace(/\[GĐ4\s+seo_perf\]/gi, '[GĐ4 · Tối ưu tốc độ & Google]');
      s = s.replace(/\[GĐ4\s+content_edit\]/gi, '[GĐ4 · Chỉnh sửa nội dung]');
      s = s.replace(/\[GĐ4\s+bug_fix\]/gi, '[GĐ4 · Sửa lỗi vận hành]');
      s = s.replace(/\bai_custom\b/gi, 'Thiết kế AI');
      s = s.replace(/\btemplate\b/gi, 'Mẫu chuẩn B2B');
      s = s.replace(/^Change request\s+/i, 'Yêu cầu bổ sung phạm vi ');
      return s;
    }
    function humanizeTargetRef(refVal) {
      const r = String(refVal || '').trim();
      if (!r) return '—';
      if (/^https?:\/\//.test(r) || r.startsWith('/stage1/') || (r.startsWith('/projects/') && r.endsWith('/staging-preview'))) {
        const label = r.startsWith('/stage1/')
          ? '👁 Xem trang mẫu'
          : (r.endsWith('/staging-preview') ? '🌐 Mở bản chạy thử trên CRM' : r.replace(/^https?:\/\//, ''));
        return `<a href="${esc(r)}" target="_blank" rel="noopener">${esc(label)} ↗</a>`;
      }
      const crMatch = r.match(/^firestore:\/\/change_requests\/(CR-[\w-]+)/i);
      if (crMatch) return `<span>Yêu cầu nâng cấp <strong>${esc(crMatch[1])}</strong></span>`;
      const prjMatch = r.match(/^project:\/\/([^/]+)\/(.+)$/i);
      if (prjMatch) return `<span>Dự án <strong>${esc(prjMatch[1])}</strong> · ${esc(prjMatch[2])}</span>`;
      return `<span class="mono">${esc(r)}</span>`;
    }
    const NICHE_VI = {
      san_xuat_b2b: 'Sản xuất B2B', manufacturing: 'Sản xuất B2B',
      xay_dung: 'Xây dựng & VL', construction: 'Xây dựng & VL',
      dien_mat_troi: 'Điện mặt trời', dich_vu_b2b: 'Dịch vụ B2B',
      services: 'Dịch vụ B2B', noi_that_kien_truc: 'Nội thất & KT',
      co_khi: 'Cơ khí', khac: 'Khác',
    };
    const CATEGORY_VI = {
      feature_upgrade: 'Nâng cấp tính năng', seo_perf: 'Tối ưu tốc độ / SEO',
      content_edit: 'Chỉnh sửa nội dung', bug_fix: 'Sửa lỗi vận hành',
    };
    const LAYOUT_VI = {
      b2b_classic: 'B2B chuẩn', modern_minimal: 'Tối giản sáng', industrial_bold: 'Công nghiệp đậm',
    };
    const EVENT_VI = {
      'demo.built': 'Tạo bản Demo mới',
      'demo.redesign_created': 'Thiết kế lại Demo',
      'demo.version_approved': 'Phê duyệt phiên bản Demo',
      'approval.requested': 'Mở cổng phê duyệt',
      'approval.decided': 'Quyết định phê duyệt',
      'task.created': 'Tạo tác vụ AI',
      'task.transitioned': 'Chuyển trạng thái tác vụ',
      'lead.created': 'Tiếp nhận Lead mới',
      'lead.qualified': 'Chấm điểm Lead',
      'lead.updated': 'Cập nhật chăm sóc Lead',
      'project.onboarded': 'Khởi tạo dự án GĐ2',
      'project.brief_approved': 'Duyệt Hồ sơ yêu cầu (Bước 1)',
      'project.ux_ui_produced': 'Hoàn tất phương án giao diện',
      'project.design_frozen': 'Chốt giao diện thiết kế',
      'project.staging_ready': 'Hoàn tất bản chạy thử',
      'project.qa_pass': 'Kiểm duyệt chất lượng ĐẠT',
      'project.qa_fail': 'Kiểm duyệt cần sửa lỗi',
      'project.handed_over': 'Bàn giao website → Bảo trì',
      'project.admin_access_updated': 'Cập nhật thông tin quản trị web',
      'project.payment_recorded': 'Ghi nhận thanh toán dự án',
      'project.staging_content_updated': 'Cập nhật nội dung bản chạy thử',
      'handover_secret.created': 'Tạo link mật khẩu tự hủy 1 lần',
      'handover_secret.revealed': 'Khách đã mở & tự hủy link mật khẩu',
      'handover_secret.revoked': 'Thu hồi link mật khẩu bàn giao',
      'blueprint.locked_and_configured': 'Khóa Blueprint & khởi tạo triển khai',
      'handover_package.created': 'Đóng gói Bộ bàn giao (.zip)',
      'handover_package.downloaded': 'Tải xuống Bộ bàn giao (.zip)',
      'lead.dismissed': 'Bỏ qua cơ hội Lead',
      'maintenance.checked': 'Quét giám sát bảo trì',
      'maintenance.scheduled_sweep': 'Quét bảo trì hàng loạt GĐ3',
      'ops.cleanup_expired': 'Dọn dữ liệu hết hạn định kỳ',
      'project.wp_sql_attached': 'Đính kèm SQL dump WordPress',
      'stage4.cr_created': 'Tạo yêu cầu nâng cấp GĐ4',
      'stage4.cr_started': 'Bắt đầu triển khai nâng cấp',
      'stage4.cr_completed_returned_to_stage3': 'Hoàn tất nâng cấp → về Bảo trì',
      'cr.created': 'Tạo yêu cầu nâng cấp GĐ4',
      'cr.completed': 'Hoàn tất nâng cấp → về Bảo trì',
      'auth.login_success': 'Đăng nhập Giám đốc',
      'auth.login_failed': 'Đăng nhập thất bại',
      'auth.password_initialized': 'Thiết lập mật khẩu lần đầu',
      'auth.password_changed': 'Đổi mật khẩu quản trị',
      'auth.logout': 'Đăng xuất phiên làm việc',
    };
    const CHANNEL_VI = {
      call: '📞 Cuộc gọi', zalo: '💬 Zalo', email: '✉️ Email',
      meeting: '🤝 Gặp mặt', demo: '🎨 Demo', note: '📝 Ghi chú',
    };

    const statusLabel = (st) => STATUS_VI[String(st || '').toLowerCase()] || String(st || '—');
    const actionLabel = (a) => ACTION_VI[String(a || '').toLowerCase()] || String(a || '—');
    const nicheLabel = (n) => NICHE_VI[String(n || '').toLowerCase()] || String(n || '—');
    const categoryLabel = (c) => CATEGORY_VI[String(c || '').toLowerCase()] || String(c || '—');
    const layoutLabel = (l) => LAYOUT_VI[String(l || '').toLowerCase()] || String(l || 'B2B chuẩn');
    const eventLabel = (t) => EVENT_VI[String(t || '')] || String(t || 'Sự kiện');

    function statusPill(st) {
      const s = String(st || '').toLowerCase();
      const label = esc(statusLabel(st));
      if (['approved', 'approved_to_send', 'approved_and_verified', 'completed', 'done', 'qualified', 'ok', 'enabled', 'maintenance', 'won', 'a'].includes(s)) return `<span class="pill pill-ok">${label}</span>`;
      if (['pending', 'needs_review', 'blocked', 'awaiting_founder_approval', 'awaiting_approval', 'revision_requested', 'warning', 'c'].includes(s)) return `<span class="pill pill-warn">${label}</span>`;
      if (['in_progress', 'in_progress_console', 'proposal', 'running', 'assigned', 'built', 'contacted', 'call_booked', 'b'].includes(s)) return `<span class="pill pill-info">${label}</span>`;
      if (['rejected', 'failed', 'cancelled', 'disqualified', 'incident', 'lost', 'expired', 'd'].includes(s)) return `<span class="pill pill-danger">${label}</span>`;
      return `<span class="pill pill-muted">${label}</span>`;
    }

    async function apiRequest(method, url, body) {
      const opts = { method, headers: { 'Content-Type': 'application/json' } };
      if (body !== undefined) opts.body = JSON.stringify(body);
      const res = await fetch(url, opts);
      if (res.status === 401) {
        window.location.replace('/login?expired=1');
        throw new Error('Phiên đăng nhập đã hết hạn');
      }
      const text = await res.text();
      let data = {};
      try { data = text ? JSON.parse(text) : {}; } catch { data = { detail: text }; }
      if (!res.ok) {
        let msg = `HTTP ${res.status}`;
        if (typeof data.detail === 'string') msg = data.detail;
        else if (Array.isArray(data.detail)) {
          msg = data.detail.map((d) => {
            const loc = Array.isArray(d.loc) ? d.loc.slice(1).join('.') : '';
            return loc ? `${loc}: ${d.msg}` : (d.msg || JSON.stringify(d));
          }).join(' | ');
        } else if (data.detail) msg = JSON.stringify(data.detail);
        throw new Error(msg);
      }
      return data;
    }
    const apiPost = (url, body) => apiRequest('POST', url, body);
    const apiPatch = (url, body) => apiRequest('PATCH', url, body);

    // State
    let __lastData = null;
    let __scopeFilter = 'all'; // all | real | sim
    let __mobileStage = 's1';
    let __approvalPanelForcedOpen = false;
    let __openDrawerProjectId = null;
    let __demosById = new Map();
    let __demosByDomain = new Map();
    let __leadsById = new Map();
    let __projectsById = new Map();
    let __projectsByDomain = new Map();
    let __crsById = new Map();
    let __selectedCardVer = {}; // domain -> pack_id
    let __refImageDataUrl = '';
    let __onboardSimTouched = false;

    function toggleHeaderMenu(menuId, ev) {
      if (ev) ev.stopPropagation();
      const target = $(menuId);
      const willOpen = !target.classList.contains('open');
      closeHeaderMenus();
      if (willOpen) target.classList.add('open');
    }
    function closeHeaderMenus() {
      document.querySelectorAll('.hdr-menu.open').forEach((m) => m.classList.remove('open'));
    }
    document.addEventListener('click', (ev) => {
      if (!ev.target.closest('.hdr-menu-wrap')) closeHeaderMenus();
    });
    document.addEventListener('keydown', (ev) => {
      if (ev.key === 'Escape') {
        closeHeaderMenus();
        closeProjectDrawer();
        document.querySelectorAll('.modal-backdrop.open').forEach((m) => m.classList.remove('open'));
      }
    });
    function setMobileStage(stageKey) {
      __mobileStage = stageKey;
      ['s1', 's2', 's3', 's4'].forEach((k) => {
        const col = $('kcol-' + k);
        const tab = $('mtab-' + k);
        if (col) col.classList.toggle('m-active', k === stageKey);
        if (tab) tab.classList.toggle('active', k === stageKey);
      });
    }
    function toggleApprovalPanel(open) {
      __approvalPanelForcedOpen = Boolean(open);
      const pendingCnt = (__lastData && __lastData.ai_operations && __lastData.ai_operations.pending_approvals || []).length;
      const showFull = pendingCnt > 0 || __approvalPanelForcedOpen;
      $('sec-approvals').style.display = showFull ? 'block' : 'none';
      $('approval-compact-bar').classList.toggle('show', !showFull);
      $('btn-collapse-approvals').style.display = (pendingCnt === 0 && __approvalPanelForcedOpen) ? 'inline-block' : 'none';
      if (open && pendingCnt === 0) $('decided-details').open = true;
    }
    function kpiJump(target) {
      if (target === 'approvals') {
        toggleApprovalPanel(true);
        $('sec-approvals').scrollIntoView({ behavior: 'smooth', block: 'start' });
        return;
      }
      setMobileStage(target);
      const col = $('kcol-' + target);
      if (col) {
        col.scrollIntoView({ behavior: 'smooth', block: 'start' });
        col.classList.remove('flash-highlight');
        void col.offsetWidth;
        col.classList.add('flash-highlight');
      }
    }

    function setScopeFilter(mode) {
      __scopeFilter = mode;
      ['all', 'real', 'sim'].forEach((m) => {
        const el = $('scope-' + m);
        const isOn = m === mode;
        el.classList.toggle('active', isOn);
        el.setAttribute('aria-pressed', isOn ? 'true' : 'false');
      });
      renderFiltered();
      if (__openDrawerProjectId) renderProjectDrawer(__openDrawerProjectId);
    }
    function onFilterChange() { renderFiltered(); }
    function clearFilters() {
      $('global-search').value = '';
      setScopeFilter('all');
    }

    function matchesSearch(...fields) {
      const q = ($('global-search').value || '').trim().toLowerCase();
      if (!q) return true;
      return fields.some((f) => String(f || '').toLowerCase().includes(q));
    }

    // --- Approvals & Demo Version Selection ---
    function onApprovalVersionChange(approvalId) {
      const sel = document.getElementById(`ver-sel-${approvalId}`);
      if (!sel) return;
      const d = __demosById.get(sel.value);
      if (!d) return;
      const prevEl = document.getElementById(`ver-prev-${approvalId}`);
      if (prevEl) {
        prevEl.href = d.preview_path || d.demo_url || '#';
        prevEl.textContent = `👁 Xem trước v${d.version || 1} ↗`;
      }
      const btnEl = document.getElementById(`ver-btn-${approvalId}`);
      if (btnEl) btnEl.textContent = `✓ Phê duyệt v${d.version || 1}`;
    }

    function approveSelectedDemoVersion(approvalId) {
      const sel = document.getElementById(`ver-sel-${approvalId}`);
      if (!sel) return decideApproval(approvalId, 'approved');
      const packId = sel.value;
      const d = __demosById.get(packId);
      const ver = d ? (d.version || 1) : '?';
      const dom = d ? (d.company_name || d.domain) : packId;
      const noteEl = document.getElementById(`note-${approvalId}`);
      const preNote = noteEl ? noteEl.value.trim() : '';
      openDecisionModal({
        title: `✓ Phê duyệt bản Demo v${ver}`,
        desc: `Xác nhận Giám đốc PHÊ DUYỆT bản xem thử v${ver} (${packId}) cho ${dom}? Các phiên bản khác cùng tên miền sẽ chuyển sang "Đã thay thế".`,
        confirmLabel: `✓ Phê duyệt v${ver}`,
        confirmClass: 'btn-approve',
        showNote: true,
        defaultNote: preNote,
        onConfirm: async (note) => {
          try {
            const res = await apiPost(`/stage1/demo-packs/${encodeURIComponent(packId)}/approve`, { actor: 'founder', note });
            showToast(`Đã PHÊ DUYỆT phiên bản v${res.version} (${res.approved_pack_id}) thành công!`, 'ok');
            await loadDashboard();
          } catch (err) { showToast(`Lỗi phê duyệt phiên bản: ${err.message}`, 'error'); }
        },
      });
    }

    function redesignSelectedDemoVersion(approvalId) {
      const sel = document.getElementById(`ver-sel-${approvalId}`);
      const d = sel ? __demosById.get(sel.value) : null;
      if (!d) return;
      openRedesignModal(d.id, `${d.company_name || d.domain} · v${d.version || 1}`, d.layout_style || 'b2b_classic', d.color_override || '');
    }

    function approveDemoVersionDirect(packId) {
      const d = __demosById.get(packId);
      const ver = d ? (d.version || 1) : '?';
      const dom = d ? (d.company_name || d.domain) : packId;
      openDecisionModal({
        title: `✓ Phê duyệt bản xem thử v${ver}`,
        desc: `Xác nhận Giám đốc chọn PHÊ DUYỆT bản xem thử v${ver} (${packId}) cho ${dom}? Các phiên bản khác cùng website sẽ chuyển sang "Đã thay thế".`,
        confirmLabel: `✓ Phê duyệt v${ver}`,
        showNote: true,
        onConfirm: async (note) => {
          try {
            const res = await apiPost(`/stage1/demo-packs/${encodeURIComponent(packId)}/approve`, { actor: 'founder', note });
            __selectedCardVer[res.domain] = res.approved_pack_id;
            showToast(`Đã chọn & PHÊ DUYỆT phiên bản v${res.version} (${res.approved_pack_id})!`, 'ok');
            await loadDashboard();
          } catch (err) { showToast(`Lỗi phê duyệt phiên bản: ${err.message}`, 'error'); }
        },
      });
    }

    function onCardVersionChange(domain, packId) {
      __selectedCardVer[domain] = packId;
      renderFiltered();
      if (__openDrawerProjectId) renderProjectDrawer(__openDrawerProjectId);
    }

    function decideApproval(approvalId, decision) {
      const noteEl = document.getElementById(`note-${approvalId}`);
      const preNote = noteEl ? noteEl.value.trim() : '';
      const isApprove = decision === 'approved';
      const label = isApprove ? 'PHÊ DUYỆT' : 'TỪ CHỐI';
      openDecisionModal({
        title: isApprove ? `✓ Xác nhận Phê duyệt (${approvalId})` : `✕ Xác nhận Từ chối (${approvalId})`,
        desc: `Xác nhận Giám đốc ${label} yêu cầu ${approvalId}? Quyết định sẽ được lưu bất biến và tự động cập nhật trạng thái liên kết.`,
        confirmLabel: isApprove ? '✓ Phê duyệt ngay' : '✕ Xác nhận từ chối',
        confirmClass: isApprove ? 'btn-approve' : 'btn-reject',
        showNote: true,
        defaultNote: preNote,
        onConfirm: async (note) => {
          try {
            await apiPost(`/approvals/${encodeURIComponent(approvalId)}/decide`, { actor: 'founder', decision, note });
            showToast(`Đã ${label} ${approvalId} thành công.`, 'ok');
            await loadDashboard();
          } catch (err) { showToast(`Lỗi phê duyệt: ${err.message}`, 'error'); }
        },
      });
    }

    // --- Stage 1 Actions: Discover, Build Demo from Lead, Redesign, Outreach ---
    async function discoverLead() {
      const name = $('f-lead-name').value.trim();
      const url = $('f-lead-url').value.trim();
      const niche = $('f-lead-niche').value;
      const province = $('f-lead-province').value.trim() || 'VN';
      if (!name || !url) return showToast('Vui lòng nhập tên doanh nghiệp và địa chỉ website http(s)://', 'error');
      const btn = $('btn-discover-lead');
      btn.disabled = true; btn.textContent = '⏳ Đang phân tích (15–30s)…';
      startBusy(`Đang phân tích tốc độ & nội dung website ${url} (ước tính 15–30 giây)…`);
      try {
        const d = await apiPost('/workflows/wf01/discover', {
          legal_name: name, website: url, niche, province, source_url: url, run_audit: true,
        });
        finishBusy(`Đã phân tích xong ${d.lead.domain} — Điểm ${d.lead.score} (${statusLabel(d.lead.lead_class)}).`);
        showToast(`Đã lưu ${d.lead.domain} (điểm ${d.lead.score}, hạng ${d.lead.lead_class}).`, 'ok');
        $('f-lead-name').value = ''; $('f-lead-url').value = '';
        $('lead-form-details').open = false;
        await loadDashboard();
      } catch (err) { closeBusy(); showToast(`Lỗi phân tích website: ${err.message}`, 'error'); }
      finally { btn.disabled = false; btn.textContent = 'Phân tích & Chấm điểm website'; }
    }

    async function buildDemoFromLead(leadId) {
      const l = __leadsById.get(leadId);
      if (!l) return;
      openDecisionModal({
        title: `✨ Tạo bản xem thử AI cho ${l.domain}`,
        desc: `Hệ thống sẽ đọc nội dung & hình ảnh công khai trên website ${l.domain}, dựng bản thiết kế mẫu mới (ước tính 15–30 giây) và đưa vào Hộp thư Phê duyệt. Tiếp tục?`,
        confirmLabel: '✨ Tạo bản xem thử AI',
        confirmClass: 'btn-primary',
        showNote: false,
        onConfirm: async () => {
          startBusy(`Trợ lý AI đang đọc nội dung & dựng bản xem thử cho ${l.domain} (ước tính 15–30 giây)…`);
          try {
            const res = await apiPost('/stage1/demo-packs/build-from-lead', {
              lead_id: leadId, design_mode: 'ai_custom', layout_style: 'b2b_classic', include_source_images: true,
            });
            __selectedCardVer[res.pack.domain] = res.pack.id;
            finishBusy(
              `Đã dựng xong Bản xem thử v${res.pack.version} cho ${l.domain} và đưa lên Hộp thư Phê duyệt!`,
              res.preview_path || '',
              `👁 Mở xem trước v${res.pack.version} ↗`
            );
            showToast(`Đã tạo bản xem thử v${res.pack.version} cho ${l.domain}!`, 'ok');
            await loadDashboard();
          } catch (err) { closeBusy(); showToast(`Lỗi tạo bản xem thử: ${err.message}`, 'error'); }
        },
      });
    }

    async function copyGoogleSitesHtml(previewPath, label) {
      try {
        const res = await fetch(previewPath, { cache: 'no-store' });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const html = await res.text();
        await navigator.clipboard.writeText(html);
        showToast(`Đã copy mã HTML (${label})! Vào Google Sites → Chèn → Nhúng → Mã nhúng (Full-page embed) rồi bấm Ctrl+V.`, 'ok');
      } catch (err) { showToast(`Không copy được HTML: ${err.message}`, 'error'); }
    }

    function openOutreachModal(packId) {
      const d = __demosById.get(packId);
      if (!d) return;
      const absPreview = d.demo_url || (window.location.origin + d.preview_path);
      const docUrl = d.report_doc_url || '(đính kèm báo cáo PDF/Doc khi gửi)';
      const lead = [...__leadsById.values()].find((l) => l.domain === d.domain);
      $('out-lead-id').value = lead ? lead.id : '';
      $('out-info').textContent = `${d.company_name || d.domain} · Phiên bản v${d.version || 1} (${d.id})`;
      $('out-subject').value = `[THIETKEVIP] Gửi tặng Bản Redesign Demo & Báo cáo phân tích website ${d.domain}`;
      $('out-body').value = d.email_markdown || (
`Kính gửi Anh/Chị đại diện ${d.company_name || d.domain},

Em đại diện THIETKEVIP (đơn vị phân tích & thiết kế lại website cho doanh nghiệp B2B). Sau khi rà soát công khai website https://${d.domain}, bên em đã dựng sẵn một bản Redesign Demo riêng tư từ chính dữ liệu công khai của Quý công ty để Anh/Chị xem trước giá trị thực tế:

- Link bản Redesign Demo (riêng tư, noindex): ${absPreview}
- Báo cáo so sánh website hiện tại & bản mới: ${docUrl}

Bản demo hoàn toàn miễn phí và không ràng buộc. Nếu Anh/Chị thấy hướng thiết kế này phù hợp, em xin phép trao đổi 15–20 phút để thống nhất phạm vi triển khai chính thức. Nếu Quý công ty muốn gỡ link demo sớm, chỉ cần phản hồi để bên em gỡ ngay lập tức.

Trân trọng,
THIETKEVIP · https://thietkevip.com · Hotline/Zalo: 0908 253 547

(Ghi chú minh bạch: Nếu Anh/Chị không có nhu cầu nhận thông tin tương tự, vui lòng phản hồi "Từ chối" để bên em gỡ khỏi danh sách ngay.)`
      );
      $('outreach-modal').classList.add('open');
    }

    async function copyOutreachMessage(markContacted) {
      const text = `Tiêu đề: ${$('out-subject').value}\n\n${$('out-body').value}`;
      try {
        await navigator.clipboard.writeText(text);
        const leadId = $('out-lead-id').value;
        if (markContacted && leadId) {
          await apiPatch(`/leads/${encodeURIComponent(leadId)}`, {
            status: 'contacted',
            log_channel: 'email',
            log_note: 'Đã copy & chuẩn bị gửi mẫu tiếp cận kèm link Demo cho khách hàng',
          });
          showToast('Đã copy nội dung và ghi nhận trạng thái Đã liên hệ vào hồ sơ Lead!', 'ok');
          closeModal('outreach-modal');
          await loadDashboard();
        } else {
          showToast('Đã copy toàn bộ nội dung Email/Zalo vào clipboard!', 'ok');
        }
      } catch (err) { showToast(`Lỗi copy/cập nhật: ${err.message}`, 'error'); }
    }

    // --- Lead Care Modal ---
    function openLeadModal(leadId) {
      const l = __leadsById.get(leadId);
      if (!l) return;
      $('ld-id').value = l.id;
      const qualTxt = l.website_quality_score != null ? ` · Chất lượng web: ${l.website_quality_score}/100` : '';
      $('ld-header-info').textContent = `${l.company_name} (${l.domain}) · Cơ hội: ${l.score ?? '—'}đ (${l.lead_class || '—'})${qualTxt}`;
      const reasons = (l.score_breakdown && l.score_breakdown.opportunity_reasons) || [];
      $('ld-score-reasons').innerHTML = reasons.length
        ? `<ul style="margin:0;padding-left:18px">${reasons.map((r) => `<li>${esc(r)}</li>`).join('')}</ul>`
        : '<span style="color:var(--muted)">Chưa có phân tích chi tiết (bấm Tạo Demo hoặc Chấm điểm để cập nhật).</span>';
      $('ld-status').value = l.status || 'new';
      $('ld-followup').value = l.follow_up_date || '';
      $('ld-person').value = l.contact_person || '';
      $('ld-contact').value = l.primary_contact || '';
      $('ld-province').value = l.province || '';
      $('ld-value').value = l.estimated_value_vnd || '';
      $('ld-next-action').value = l.next_action || '';
      $('ld-notes').value = l.notes || '';
      $('ld-log-note').value = '';
      const logs = l.activity_log || [];
      $('ld-timeline').innerHTML = logs.length
        ? logs.map((it) => `<div class="tl-item"><div class="tl-head"><span><strong>${esc(CHANNEL_VI[it.channel] || it.channel || 'Ghi chú')}</strong> · ${esc(it.actor || 'founder')}</span><span class="mono">${shortTime(it.timestamp)}</span></div><div>${esc(it.note)}</div></div>`).join('')
        : '<div class="empty">Chưa có nhật ký tương tác. Thêm tương tác đầu tiên ở khung trên!</div>';
      $('lead-modal').classList.add('open');
    }

    async function saveLeadEdit() {
      const leadId = $('ld-id').value;
      const btn = $('btn-save-lead');
      btn.disabled = true; btn.textContent = '⏳ Đang lưu…';
      try {
        await apiPatch(`/leads/${encodeURIComponent(leadId)}`, {
          status: $('ld-status').value,
          follow_up_date: $('ld-followup').value.trim(),
          contact_person: $('ld-person').value.trim(),
          primary_contact: $('ld-contact').value.trim(),
          province: $('ld-province').value.trim(),
          estimated_value_vnd: Number($('ld-value').value || 0),
          next_action: $('ld-next-action').value.trim(),
          notes: $('ld-notes').value.trim(),
          log_channel: $('ld-log-channel').value,
          log_note: $('ld-log-note').value.trim() || null,
          actor: 'founder',
        });
        showToast('Đã lưu cập nhật hồ sơ khách hàng vào Firestore!', 'ok');
        closeModal('lead-modal');
        await loadDashboard();
      } catch (err) { showToast(`Lỗi lưu Lead: ${err.message}`, 'error'); }
      finally { btn.disabled = false; btn.textContent = '💾 Lưu hồ sơ Lead'; }
    }

    // --- Stage 2 Onboard & Milestone Actions ---
    function updateOnboardSimBanner() {
      const isSim = $('ob-sim').checked;
      const autoHit = looksLikeSimulation($('ob-customer').value);
      const box = $('ob-sim-banner');
      if (isSim && autoHit) {
        box.classList.add('show');
      } else {
        box.classList.remove('show');
      }
    }
    function onOnboardCustomerInput() {
      if (!__onboardSimTouched && looksLikeSimulation($('ob-customer').value)) {
        $('ob-sim').checked = true;
      }
      updateOnboardSimBanner();
    }
    function populateOnboardDemoSelect(domain, preselectId) {
      const dom = normDomain(domain || '');
      const versions = __demosByDomain.get(dom) || [];
      const sel = $('ob-demo-pack');
      if (!versions.length) {
        sel.innerHTML = '<option value="">(Chưa có Bản xem thử GĐ1 — sẽ gắn link ở Bước 4)</option>';
        return;
      }
      const approved = versions.find((v) => v.status === 'approved_to_send') || versions[0];
      const targetId = preselectId || (approved ? approved.id : '');
      sel.innerHTML = [
        '<option value="">(Chưa chọn — sẽ chọn ở Bước 4)</option>',
        ...versions.map((v) => {
          const tag = v.status === 'approved_to_send' ? '★ Đã duyệt' : statusLabel(v.status);
          return `<option value="${esc(v.id)}" ${v.id === targetId ? 'selected' : ''}>v${v.version || 1} · ${esc(tag)} (${esc(v.id)})</option>`;
        }),
      ].join('');
    }
    function onOnboardImplTypeChange() {
      const isCustom = $('ob-impl-type').value === 'custom_web';
      $('ob-demo-pack-wrap').style.display = isCustom ? 'block' : 'none';
      if (isCustom) populateOnboardDemoSelect($('ob-domain').value);
    }
    function openOnboardModal(customerName, domain, proposalId, pkg, price) {
      __onboardSimTouched = false;
      $('ob-customer').value = customerName || '';
      $('ob-domain').value = normDomain(domain || '');
      $('ob-proposal').value = proposalId || '';
      $('ob-package').value = pkg || 'RDS-1';
      $('ob-impl-type').value = 'wordpress';
      $('ob-price').value = price || 15000000;
      const stamp = new Date().toISOString().slice(0, 10).replace(/-/g, '');
      $('ob-contract').value = `HD-${stamp}-${(normDomain(domain || '') || 'WEB').split('.')[0].toUpperCase().slice(0, 8)}`;
      const isSimAuto = looksLikeSimulation(customerName);
      $('ob-sim').checked = isSimAuto;
      $('ob-drive-url').value = '';
      $('ob-allow-dup').checked = false;
      $('ob-dup-wrap').style.display = 'none';
      $('ob-err').classList.remove('show');
      const hasWsCli = Boolean(__lastData && __lastData.workspace_cli_available);
      $('ob-provision-ws').checked = !hasWsCli;
      $('ob-provision-ws-lbl').innerHTML = hasWsCli
        ? 'Tự động tạo <strong>Thư mục Google Drive &amp; Kế hoạch Khởi động (Google Docs)</strong> ngay khi khởi tạo (mất thêm ~15 giây)'
        : 'Tự động tạo <strong>Kế hoạch Khởi động</strong> ngay trên CRM (xem trực tiếp, in PDF &amp; copy sang Google Docs)';
      onOnboardImplTypeChange();
      updateOnboardSimBanner();
      $('onboard-modal').classList.add('open');
    }
    function openOnboardFromLeadModal() {
      const l = __leadsById.get($('ld-id').value);
      closeModal('lead-modal');
      if (l) openOnboardModal(l.company_name, l.domain, '', 'RDS-1', l.estimated_value_vnd || 15000000);
    }
    function dismissLeadFromModal() {
      const leadId = $('ld-id').value;
      const l = __leadsById.get(leadId);
      if (!l) return;
      closeModal('lead-modal');
      openDecisionModal({
        title: `🚫 Bỏ qua cơ hội — ${l.domain}`,
        desc: `Ghi lý do bỏ qua doanh nghiệp ${l.company_name} (vẫn giữ lịch sử để tránh quét trùng về sau).`,
        confirmLabel: '🚫 Xác nhận bỏ qua',
        confirmClass: 'btn-reject',
        showNote: true,
        defaultNote: 'Website hiện tại đã ổn hoặc chưa phù hợp ngân sách',
        onConfirm: async (note) => {
          const reason = (note || '').trim() || 'Không phù hợp hiện tại';
          try {
            await apiPost(`/leads/${encodeURIComponent(leadId)}/dismiss`, { reason, actor: 'founder' });
            showToast(`Đã bỏ qua cơ hội ${l.domain} (đã lưu lý do).`, 'ok');
            await loadDashboard();
          } catch (err) { showToast(`Lỗi bỏ qua cơ hội: ${err.message}`, 'error'); }
        },
      });
    }

    // --- Modal 15: Smart 3-Group Implementation Form (Demo -> Blueprint -> Stage 2) ---
    async function openImplFormModal(packId) {
      const d = __demosById.get(packId);
      if (!d) return;
      $('if-pack-id').value = packId;
      $('if-impl-type').value = 'custom_web';
      $('if-sim').checked = looksLikeSimulation(d.company_name || '');
      $('if-err').classList.remove('show');
      $('impl-form-modal').classList.add('open');
      await selectImplFormType('custom_web');
    }
    async function selectImplFormType(implType) {
      $('if-impl-type').value = implType;
      $('if-type-custom-btn').classList.toggle('active', implType === 'custom_web');
      $('if-type-wp-btn').classList.toggle('active', implType === 'wordpress');
      const packId = $('if-pack-id').value;
      if (!packId) return;
      $('if-auto-chips').innerHTML = '<span class="auto-chip">⏳ Đang tải thông tin tự điền…</span>';
      try {
        const form = await apiRequest('GET', `/stage1/demo-packs/${encodeURIComponent(packId)}/implementation-form?implementation_type=${encodeURIComponent(implType)}`);
        const bp = form.blueprint || {};
        const comp = bp.company || {};
        const groups = form.groups || {};
        const getVal = (arr, k) => {
          const hit = (arr || []).find((x) => x.key === k);
          return hit ? (hit.value ?? '') : '';
        };
        $('if-header').textContent = `${comp.name || bp.domain} (${bp.domain}) · Bản xem thử v${form.demo_version} · Blueprint ${bp.id || ''}`;
        $('if-auto-chips').innerHTML = (groups.auto_filled || []).map((it) => {
          const valDisp = it.key === 'price_vnd' ? fmtVnd(it.value) : String(it.value || '—');
          return `<span class="auto-chip"><strong>${esc(it.label)}:</strong> ${esc(valDisp)}</span>`;
        }).join('');
        $('if-customer').value = comp.name || '';
        $('if-domain').value = bp.domain || '';
        $('if-phone').value = comp.phone || '';
        $('if-email').value = comp.email || '';
        $('if-address').value = comp.address || '';
        $('if-mgmt-mode').value = getVal(groups.needs_confirmation, 'management_mode') || (implType === 'custom_web' ? 'agency_care_managed' : 'self_managed_wp');
        $('if-contract').value = getVal(groups.needs_input, 'contract_id') || '';
        $('if-price').value = Number(getVal(groups.auto_filled, 'price_vnd') || 15000000);
        $('if-hosting').value = getVal(groups.needs_input, 'hosting_provider') || '';
        $('if-registrar').value = getVal(groups.needs_input, 'domain_registrar') || '';
        const phCnt = Number(form.placeholder_count || 0);
        const warn = $('if-placeholder-warn');
        if (phCnt > 0) {
          warn.innerHTML = `⚠️ Bản xem thử hiện còn <strong>${phCnt} vị trí chữ giữ chỗ</strong> <code>[Cần khách cung cấp]</code>. Dự án thực tế sẽ cần điền thông tin thật ở Bước 4 trước khi Kiểm duyệt sống.`;
          warn.style.display = 'block';
        } else {
          warn.style.display = 'none';
        }
      } catch (err) {
        $('if-err').textContent = err.message;
        $('if-err').classList.add('show');
      }
    }
    async function submitImplFormModal() {
      const packId = $('if-pack-id').value;
      const contract_id = $('if-contract').value.trim();
      const customer_name = $('if-customer').value.trim();
      const domain = normDomain($('if-domain').value.trim());
      const errBox = $('if-err');
      if (!contract_id || !customer_name || !domain) {
        errBox.textContent = 'Vui lòng nhập đầy đủ Tên doanh nghiệp, Website và Mã hợp đồng.';
        errBox.classList.add('show');
        return;
      }
      errBox.classList.remove('show');
      const btn = $('btn-submit-if');
      btn.disabled = true; btn.textContent = '⏳ Đang khóa Blueprint & tạo dự án…';
      try {
        const res = await apiPost(`/stage1/demo-packs/${encodeURIComponent(packId)}/approve-and-configure`, {
          implementation_type: $('if-impl-type').value,
          contract_id,
          customer_name,
          domain,
          package_code: 'RDS-1',
          price_vnd: Number($('if-price').value || 15000000),
          contact_phone: $('if-phone').value.trim(),
          contact_email: $('if-email').value.trim(),
          company_address: $('if-address').value.trim(),
          form_recipient_email: $('if-email').value.trim(),
          hosting_provider: $('if-hosting').value.trim(),
          domain_registrar: $('if-registrar').value.trim(),
          admin_email: $('if-email').value.trim(),
          management_mode: $('if-mgmt-mode').value,
          notes: $('if-notes').value.trim(),
          is_simulation: $('if-sim').checked,
        });
        closeModal('impl-form-modal');
        showToast(res.deduplicated ? `Đã mở lại dự án ${res.project.id} (chống trùng tự động)!` : `Đã khóa Blueprint ${res.blueprint.id} & khởi tạo dự án ${res.project.id}!`, 'ok');
        await loadDashboard();
        openProjectDrawer(res.project.id);
      } catch (err) {
        errBox.textContent = err.message;
        errBox.classList.add('show');
        showToast(`Chưa thể tạo dự án: ${err.message}`, 'error');
      } finally {
        btn.disabled = false; btn.textContent = '✓ Duyệt Demo, Khóa Blueprint & Tạo Dự án GĐ2';
      }
    }

    async function createHandoverPackage(projectId) {
      showToast('⏳ Đang đóng gói & kiểm tra toàn vẹn Bộ bàn giao (.zip)…', 'ok');
      try {
        const res = await apiPost(`/projects/${encodeURIComponent(projectId)}/handover-package`, {});
        const pkg = res.package || {};
        showToast(`Đã đóng gói ${pkg.filename} (${pkg.files_count} tệp · SHA-256 & Quét bí mật ĐẠT)!`, 'ok');
        await loadDashboard();
      } catch (err) {
        showToast(`Chưa thể đóng gói: ${err.message}`, 'error');
      }
    }
    function onPackageChange() {
      const prices = { 'RDS-1': 15000000, 'RDS-2': 28000000, 'AUD-1': 1500000, 'AUD-2': 3000000 };
      const p = prices[$('ob-package').value];
      if (p) $('ob-price').value = p;
    }
    async function submitOnboardProject() {
      const customer_name = $('ob-customer').value.trim();
      const domain = normDomain($('ob-domain').value.trim());
      const contract_id = $('ob-contract').value.trim();
      if (!customer_name || !domain || !contract_id) return showToast('Vui lòng nhập đầy đủ tên khách hàng, website và mã hợp đồng.', 'error');
      const provision = $('ob-provision-ws').checked;
      const drive_folder_url = $('ob-drive-url').value.trim();
      const implementation_type = $('ob-impl-type').value || 'wordpress';
      const source_demo_pack_id = implementation_type === 'custom_web' ? ($('ob-demo-pack').value || null) : null;
      const allow_duplicate_domain = $('ob-allow-dup').checked;
      $('ob-err').classList.remove('show');
      const btn = $('btn-submit-onboard');
      btn.disabled = true; btn.textContent = '⏳ Đang khởi tạo…';
      try {
        const res = await apiPost('/workflows/wf05/onboard', {
          contract_id,
          proposal_id: $('ob-proposal').value.trim() || null,
          customer_name,
          domain,
          package_code: $('ob-package').value,
          implementation_type,
          source_demo_pack_id,
          price_vnd: Number($('ob-price').value || 0),
          is_simulation: $('ob-sim').checked,
          allow_duplicate_domain,
          provision_workspace: provision,
          drive_folder_url,
        });
        const warnNote = (res.workspace_warnings && res.workspace_warnings.length) ? ' (đã tạo Kế hoạch Khởi động trực tiếp trên CRM)' : '';
        showToast(`Đã khởi tạo dự án GĐ2 ${res.project.id} (7 mốc triển khai)${warnNote}!`, 'ok');
        closeModal('onboard-modal');
        await loadDashboard();
      } catch (err) {
        $('ob-err').textContent = err.message;
        $('ob-err').classList.add('show');
        if (/đang có dự án/i.test(err.message)) $('ob-dup-wrap').style.display = 'flex';
        showToast(`Chưa thể khởi tạo dự án: ${err.message}`, 'error');
      }
      finally { btn.disabled = false; btn.textContent = '🚀 Khởi tạo Dự án GĐ2 (7 mốc)'; }
    }

    // --- Modal 5: Staging Build (M4 — WordPress vs Custom Web + Live Probe) ---
    function populateStagingDemoSelect(domain, preselectId) {
      const dom = normDomain(domain || '');
      const versions = __demosByDomain.get(dom) || [];
      const sel = $('stg-demo-select');
      if (!versions.length) {
        sel.innerHTML = '<option value="">(Domain này chưa có Bản xem thử GĐ1 nào)</option>';
        $('stg-demo-preview-link').style.display = 'none';
        $('stg-demo-hint').textContent = 'Chưa có Bản xem thử GĐ1 cho tên miền này — hãy chuyển sang "🌐 Link chạy thử ngoài" hoặc tạo Demo ở Cột 1 trước.';
        return false;
      }
      const approved = versions.find((v) => v.status === 'approved_to_send') || versions[0];
      const chosen = preselectId || (approved ? approved.id : versions[0].id);
      sel.innerHTML = versions.map((v) => {
        const tag = v.status === 'approved_to_send' ? '★ Đã duyệt' : statusLabel(v.status);
        const mode = v.design_mode === 'ai_custom' ? 'Thiết kế AI' : layoutLabel(v.layout_style);
        return `<option value="${esc(v.id)}" ${v.id === chosen ? 'selected' : ''}>v${v.version || 1} · ${esc(tag)} · ${esc(mode)} (${esc(v.id)})</option>`;
      }).join('');
      onStagingDemoSelectChange();
      return true;
    }
    function onStagingDemoSelectChange() {
      const packId = $('stg-demo-select').value;
      const d = __demosById.get(packId);
      const link = $('stg-demo-preview-link');
      if (d && d.preview_path) {
        link.href = d.preview_path;
        link.style.display = 'inline-block';
        $('stg-demo-hint').textContent = d.status === 'approved_to_send'
          ? `★ Bản xem thử v${d.version || 1} đã được Giám đốc phê duyệt — sẵn sàng chạy thử sống ngay trên CRM.`
          : `Bản xem thử v${d.version || 1} (${statusLabel(d.status)}) — sẽ được gắn làm bản chạy thử sống nội bộ trên CRM.`;
      } else {
        link.style.display = 'none';
        $('stg-demo-hint').textContent = '';
      }
      validateStagingUrl();
    }
    function setCustomStagingSource(src) {
      $('stg-custom-source').value = src;
      $('stg-src-demo-btn').classList.toggle('active', src === 'demo');
      $('stg-src-ext-btn').classList.toggle('active', src === 'external');
      const isCustom = $('stg-impl-type').value === 'custom_web';
      $('stg-demo-picker-wrap').style.display = (isCustom && src === 'demo') ? 'block' : 'none';
      $('stg-url-wrap').style.display = (!isCustom || src === 'external') ? 'block' : 'none';
      $('stg-probe-box').className = 'probe-box';
      validateStagingUrl();
    }
    function onStagingImplTypeChange() {
      const isCustom = $('stg-impl-type').value === 'custom_web';
      $('stg-custom-source-wrap').style.display = isCustom ? 'block' : 'none';
      $('stg-vps-card').style.display = isCustom ? 'none' : 'block';
      $('stg-wp-fields').style.display = isCustom ? 'none' : 'grid';
      $('stg-custom-fields').style.display = isCustom ? 'grid' : 'none';
      if (isCustom) {
        const p = __projectsById.get($('stg-project-id').value);
        const hasDemos = populateStagingDemoSelect($('stg-prod-domain').value, p ? p.source_demo_pack_id : '');
        const preferDemo = hasDemos && (!(p && p.staging_url && /^https?:\/\//i.test(p.staging_url)) || Boolean(p && p.source_demo_pack_id));
        setCustomStagingSource(preferDemo ? 'demo' : 'external');
      } else {
        $('stg-demo-picker-wrap').style.display = 'none';
        $('stg-url-wrap').style.display = 'block';
        $('stg-probe-box').className = 'probe-box';
        if ($('stg-vps-err')) $('stg-vps-err').classList.remove('show');
        validateStagingUrl(true);
        refreshStagingVpsHealth();
      }
    }
    function openStagingModal(projectId) {
      const p = __projectsById.get(projectId);
      if (!p) return;
      $('stg-project-id').value = p.id;
      $('stg-prod-domain').value = normDomain(p.domain);
      $('stg-info').textContent = `${p.customer_name.replace(/^\[SIMULATION\]\s*/i, '')} (${p.domain})`;
      $('stg-impl-type').value = p.implementation_type || 'wordpress';
      const mf = p.wp_build_manifest || {};
      const defaultSlug = normDomain(p.domain).split('.')[0].replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 24);
      const existingStg = String(mf.vps_staging_domain || '');
      $('stg-vps-slug').value = existingStg.startsWith('stg-') ? existingStg.split('.')[0].slice(4) : defaultSlug;
      $('stg-url').value = (p.staging_url && /^https?:\/\//i.test(p.staging_url)) ? p.staging_url : '';
      $('stg-ver').value = mf.build_version || 'v1.0-staging';
      $('stg-theme').value = mf.theme || 'astra-child-tkv';
      $('stg-redirects').value = mf.redirect_301_count != null ? mf.redirect_301_count : 12;
      $('stg-tech-stack').value = p.tech_stack || mf.tech_stack || '';
      $('stg-repo-url').value = p.repo_url || mf.repo_url || '';
      $('stg-notes').value = mf.notes || '';
      $('stg-probe-box').className = 'probe-box';
      $('stg-probe-box').innerHTML = '';
      if ($('stg-vps-err')) { $('stg-vps-err').textContent = ''; $('stg-vps-err').classList.remove('show'); }
      onStagingImplTypeChange();
      $('staging-modal').classList.add('open');
    }

    function renderVpsHealthHtml(d) {
      if (!d || !d.configured) {
        const msg = (d && d.blockers && d.blockers[0]) || 'Chưa gắn khóa SSH VPS trên Cloud Run.';
        return `<div style="color:#92400e">⚠️ <strong>Chưa kết nối VPS Staging:</strong> ${esc(msg)}</div>`;
      }
      const ok = Boolean(d.safe_to_provision);
      const diskGb = ((d.disk_avail_mb || 0) / 1024).toFixed(1);
      const diskTotGb = ((d.disk_total_mb || 0) / 1024).toFixed(1);
      const inodesFree = Number(d.inodes_free || 0).toLocaleString('vi-VN');
      const stgSites = (d.managed_staging_sites || []);
      const stgListHtml = stgSites.length
        ? `<div style="margin-top:6px"><strong>Bản staging CRM đang chạy (${stgSites.length}):</strong> ${stgSites.map((s) => `<a href="https://${esc(s)}" target="_blank" rel="noopener">${esc(s)}</a>`).join(' · ')}</div>`
        : '<div style="margin-top:6px;color:var(--muted)">Chưa có bản <code>stg-*</code> nào đang chạy trên VPS.</div>';
      const blockersHtml = (d.blockers || []).length
        ? `<div style="margin-top:7px;padding:8px 10px;border-radius:8px;background:#fef2f2;border:1px solid #fecaca;color:#991b1b"><strong>⛔ Tạm khóa tự dựng để bảo vệ website thật:</strong><ul style="margin:4px 0 0 18px;padding:0">${d.blockers.map((b) => `<li>${esc(b)}</li>`).join('')}</ul></div>`
        : '';
      const warnsHtml = (d.warnings || []).length
        ? `<div style="margin-top:6px;color:#b45309">⚠️ ${d.warnings.map((w) => esc(w)).join(' · ')}</div>`
        : '';
      const dbAuthTag = d.db_root_ok === false ? ' · ❌ Lỗi xác thực DB' : (d.db_root_ok === true ? ' · ✓ DB sẵn sàng' : '');
      return `
        <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
          <span class="pill ${ok ? 'pill-ok' : 'pill-err'}">${ok ? '✅ Sẵn sàng dựng WordPress' : '⛔ Chặn an toàn tài nguyên'}</span>
          <span class="pill pill-muted">VPS ${esc(d.host || '')}</span>
          <span class="pill pill-info">PHP ${esc(d.php_version || '—')} · WP-CLI ${esc(d.wp_cli_version || '—')}</span>
        </div>
        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(145px,1fr));gap:8px;margin-top:8px">
          <div style="background:#fff;border:1px solid var(--border);border-radius:8px;padding:7px 9px">
            <div style="font-size:11px;color:var(--muted)">Ổ cứng còn trống</div>
            <strong style="color:${d.disk_avail_mb < 1024 ? '#b91c1c' : '#0f172a'}">${diskGb} GB / ${diskTotGb} GB (đã dùng ${d.disk_use_pct || 0}%)</strong>
          </div>
          <div style="background:#fff;border:1px solid var(--border);border-radius:8px;padding:7px 9px">
            <div style="font-size:11px;color:var(--muted)">Inodes còn trống</div>
            <strong style="color:${d.inodes_free < 15000 ? '#b91c1c' : '#0f172a'}">${inodesFree} (đã dùng ${d.inodes_use_pct || 0}%)</strong>
          </div>
          <div style="background:#fff;border:1px solid var(--border);border-radius:8px;padding:7px 9px">
            <div style="font-size:11px;color:var(--muted)">RAM khả dụng</div>
            <strong style="color:${d.ram_avail_mb < 250 ? '#b91c1c' : '#0f172a'}">${d.ram_avail_mb || 0} MB / ${d.ram_total_mb || 0} MB</strong>
          </div>
          <div style="background:#fff;border:1px solid var(--border);border-radius:8px;padding:7px 9px">
            <div style="font-size:11px;color:var(--muted)">Cơ sở dữ liệu &amp; Web</div>
            <strong>${esc((d.db_engine || 'mariadb').toUpperCase())} ${esc(d.db_version || '')} · ${d.total_websites_count || 0} web${esc(dbAuthTag)}</strong>
          </div>
        </div>
        ${stgListHtml}
        ${warnsHtml}
        ${blockersHtml}
      `;
    }

    async function loadVpsHealth(targetElId, syncProvisionBtn) {
      const box = $(targetElId);
      if (!box) return;
      box.innerHTML = '⏳ Đang kiểm tra ổ cứng, inodes, RAM &amp; WP-CLI trên VPS…';
      try {
        const res = await fetch('/vps/status', { credentials: 'same-origin' });
        const data = await res.json();
        if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`);
        box.innerHTML = renderVpsHealthHtml(data);
        if (syncProvisionBtn && $('btn-vps-provision')) {
          $('btn-vps-provision').disabled = !data.safe_to_provision;
        }
      } catch (err) {
        box.innerHTML = `<div style="color:#b91c1c">❌ Không thể kiểm tra VPS: ${esc(err.message)}</div>`;
        if (syncProvisionBtn && $('btn-vps-provision')) $('btn-vps-provision').disabled = true;
      }
    }
    function refreshStagingVpsHealth() { loadVpsHealth('stg-vps-health', true); }
    function openVpsStatusModal() {
      $('vps-status-modal').classList.add('open');
      loadVpsHealth('vps-modal-body', false);
    }

    async function provisionWpOnVpsNow() {
      const projectId = $('stg-project-id').value;
      const slug = ($('stg-vps-slug').value || '').trim().toLowerCase();
      const notes = ($('stg-notes').value || '').trim();
      const btn = $('btn-vps-provision');
      const vpsErr = $('stg-vps-err');
      if (vpsErr) { vpsErr.textContent = ''; vpsErr.classList.remove('show'); }
      btn.disabled = true;
      btn.textContent = '⏳ Đang dựng WordPress (30–90s)…';
      startBusy('Đang dựng WordPress Staging trên VPS CyberPanel (tạo subdomain + SSL + WP-CLI + Child Theme)…');
      try {
        const res = await apiPost(`/workflows/wf08/wp-provision/${encodeURIComponent(projectId)}`, {
          subdomain_slug: slug,
          notes,
        });
        showToast(`✅ Đã dựng xong WordPress Staging tại ${res.staging_url}!`, 'ok');
        finishBusy(`✅ Đã dựng WordPress Staging: ${res.staging_url}`, res.staging_url, '🌐 Mở bản chạy thử ↗');
        closeModal('staging-modal');
        await loadDashboard();
        if (res.one_time_secret && res.one_time_secret.share_path) {
          const fullUrl = `${window.location.origin}${res.one_time_secret.share_path}`;
          openHandoverZaloModal(projectId, fullUrl, res.one_time_secret.expires_at);
        }
      } catch (err) {
        closeBusy();
        const msg = `Chưa thể tự dựng WordPress trên VPS: ${err.message}`;
        if (vpsErr) { vpsErr.textContent = msg; vpsErr.classList.add('show'); }
        showToast(msg, 'error');
      } finally {
        btn.disabled = false;
        btn.textContent = '🚀 Tự dựng WordPress trên VPS';
      }
    }

    async function exportWpDbFromVps(projectId) {
      startBusy('Đang xuất cơ sở dữ liệu WordPress thật qua VPS Agent (quét an toàn bí mật)…');
      try {
        const res = await apiPost(`/projects/${encodeURIComponent(projectId)}/wp-export-db`, {});
        const v = res.sql_verification || {};
        const kb = Math.max(1, Math.round((v.size_bytes || 0) / 1024));
        finishBusy(`✅ Đã xuất & kiểm tra Database (${v.tables_detected || 0} bảng · ${kb} KB)!`);
        showToast(`✅ Đã xuất & kiểm tra Database (${v.tables_detected || 0} bảng · ${kb} KB)! Bấm "Đóng gói bản mới" để kèm vào .zip.`, 'ok');
        await loadDashboard();
        openProjectDrawer(projectId);
      } catch (err) {
        closeBusy();
        showToast(`Lỗi xuất Database từ VPS: ${err.message}`, 'error');
      }
    }

    async function cleanupWpStagingOnVps(projectId, stagingDomain) {
      const typed = window.prompt(
        `Xác nhận xóa bản chạy thử tạm trên VPS để giải phóng dung lượng.\nChỉ xóa được subdomain bắt đầu bằng "stg-" (an toàn tuyệt đối cho các website đang hoạt động trên VPS).\n\nNhập chính xác tên miền để xác nhận: ${stagingDomain}`,
        ''
      );
      if (typed === null) return;
      if (typed.trim().toLowerCase() !== stagingDomain.toLowerCase()) {
        return showToast('Tên miền xác nhận không khớp — đã hủy thao tác xóa.', 'error');
      }
      startBusy(`Đang dọn gọn bản staging ${stagingDomain} và database tạm trên VPS…`);
      try {
        await apiPost(`/projects/${encodeURIComponent(projectId)}/wp-cleanup-staging`, {
          confirm_domain: typed.trim().toLowerCase(),
        });
        finishBusy(`🧹 Đã dọn sạch ${stagingDomain} trên VPS!`);
        showToast(`🧹 Đã dọn sạch ${stagingDomain} trên VPS!`, 'ok');
        await loadDashboard();
        openProjectDrawer(projectId);
      } catch (err) {
        closeBusy();
        showToast(`Lỗi dọn bản Staging trên VPS: ${err.message}`, 'error');
      }
    }
    function validateStagingUrl(silent = false) {
      const isCustom = $('stg-impl-type').value === 'custom_web';
      const src = $('stg-custom-source').value;
      const err = $('stg-err');
      let msg = '';
      const val = ($('stg-url').value || '').trim();
      if (isCustom && src === 'demo') {
        if (!$('stg-demo-select').value) {
          msg = 'Chưa có Bản xem thử GĐ1 cho tên miền này — vui lòng chuyển sang "Link chạy thử ngoài".';
        }
      } else {
        const prodDom = $('stg-prod-domain').value;
        if (!/^https?:\/\/.+\..+/i.test(val)) {
          msg = 'Vui lòng nhập đường dẫn bản chạy thử thật bắt đầu bằng https:// (VD: https://staging.tenmien.vn)';
        } else if (normDomain(val) === prodDom) {
          msg = `Không được dùng trực tiếp website chính thức (${prodDom}) làm bản chạy thử! Hãy dùng địa chỉ riêng (staging/preview).`;
        }
      }
      const suppressEmpty = silent && !val && !(isCustom && src === 'demo');
      err.textContent = suppressEmpty ? '' : msg;
      err.classList.toggle('show', Boolean(msg) && !suppressEmpty);
      $('btn-submit-staging').disabled = Boolean(msg);
      return !msg;
    }
    function renderProbeSummaryHtml(res, titlePrefix) {
      const sum = res.summary || {};
      const defs = res.defects || [];
      const blockers = defs.filter((d) => d.severity === 'critical' || d.severity === 'high');
      const warns = defs.filter((d) => d.severity === 'medium' || d.severity === 'low');
      if (res.passed) {
        const meta = sum.probe_mode === 'skipped_simulation'
          ? 'Chế độ MÔ PHỎNG · Đã chọn bỏ qua quét mạng ngoài'
          : (sum.probe_mode === 'crm_internal_html'
            ? 'Bản chạy thử nội bộ trên CRM · HTTP 200'
            : `HTTP ${sum.http_status || 200} · ${sum.latency_ms ?? '—'} ms · HTTPS ${sum.ssl_valid ? '✓' : '—'}`);
        const warnHtml = warns.length
          ? `<div style="margin-top:5px;color:#b45309"><strong>Lưu ý nhỏ:</strong> ${warns.map((w) => esc(w.title)).join(' · ')}</div>`
          : '';
        return `<div><strong>✅ ${esc(titlePrefix)}: ĐẠT (${(res.checks_passed || []).length} tiêu chí)</strong></div><div>${esc(meta)}</div>${warnHtml}`;
      }
      const listHtml = blockers.map((d) => `<li><strong>${esc(d.title)}</strong></li>`).join('');
      return `<div><strong>❌ ${esc(titlePrefix)}: KHÔNG ĐẠT (${blockers.length} lỗi chặn)</strong></div><ul style="margin:5px 0 0 18px;padding:0">${listHtml}</ul>`;
    }
    async function probeStagingInputNow() {
      if (!validateStagingUrl()) return;
      const btn = $('btn-probe-staging');
      const box = $('stg-probe-box');
      btn.disabled = true; btn.textContent = '⏳ Đang quét…';
      box.className = 'probe-box show';
      box.innerHTML = '⏳ Máy chủ đang mở thử đường dẫn bản chạy thử (tối đa 15 giây)…';
      try {
        const res = await apiPost('/workflows/wf08/probe-staging', {
          staging_url: $('stg-url').value.trim(),
          implementation_type: $('stg-impl-type').value,
        });
        box.className = `probe-box show ${res.passed ? 'ok' : 'fail'}`;
        box.innerHTML = renderProbeSummaryHtml(res, 'Kết quả quét sống link chạy thử');
      } catch (err) {
        box.className = 'probe-box show fail';
        box.textContent = `Lỗi kiểm tra link: ${err.message}`;
      } finally {
        btn.disabled = false; btn.textContent = '🔍 Kiểm tra link sống';
      }
    }
    async function submitStagingModal() {
      if (!validateStagingUrl()) return;
      const projectId = $('stg-project-id').value;
      const implType = $('stg-impl-type').value;
      const useDemo = implType === 'custom_web' && $('stg-custom-source').value === 'demo';
      const btn = $('btn-submit-staging');
      btn.disabled = true; btn.textContent = '⏳ Đang lưu…';
      try {
        const payload = {
          implementation_type: implType,
          build_version: $('stg-ver').value.trim() || 'v1.0-staging',
          notes: $('stg-notes').value.trim(),
        };
        if (useDemo) {
          payload.source_demo_pack_id = $('stg-demo-select').value;
          payload.tech_stack = $('stg-tech-stack').value.trim();
          payload.repo_url = $('stg-repo-url').value.trim();
        } else {
          payload.staging_url = $('stg-url').value.trim();
          if (implType === 'wordpress') {
            payload.theme = $('stg-theme').value.trim() || 'astra-child-tkv';
            payload.redirect_301_count = Number($('stg-redirects').value || 0);
          } else {
            payload.tech_stack = $('stg-tech-stack').value.trim();
            payload.repo_url = $('stg-repo-url').value.trim();
          }
        }
        await apiPost(`/workflows/wf08/staging-build/${encodeURIComponent(projectId)}`, payload);
        showToast('Đã lưu bản chạy thử (Bước 4) — bấm "Kiểm duyệt chất lượng" để quét sống!', 'ok');
        closeModal('staging-modal');
        await loadDashboard();
      } catch (err) { showToast(`Chưa thể lưu bản chạy thử: ${err.message}`, 'error'); }
      finally { btn.disabled = false; btn.textContent = '✓ Lưu bản chạy thử (Bước 4)'; }
    }

    // --- Modal 9: Independent Live QA (M5) ---
    function openQaModal(projectId) {
      const p = __projectsById.get(projectId);
      if (!p) return;
      $('qa-project-id').value = p.id;
      $('qa-info').textContent = `${p.customer_name.replace(/^\[SIMULATION\]\s*/i, '')} (${p.domain})`;
      const implBadge = (p.implementation_type === 'custom_web')
        ? '<span class="pill pill-info">⚡ Tự phát triển</span>'
        : '<span class="pill pill-muted">🧩 WordPress</span>';
      const simBadge = p.is_simulation
        ? '<span class="pill pill-purple">MÔ PHỎNG</span>'
        : '<span class="pill pill-ok">THỰC TẾ</span>';
      $('qa-badges').innerHTML = implBadge + simBadge;
      const link = $('qa-staging-link');
      link.href = p.staging_url || '#';
      link.textContent = p.staging_url || '(Chưa có đường dẫn)';
      $('qa-skip-probe').checked = false;
      $('qa-skip-wrap').style.display = p.is_simulation ? 'flex' : 'none';
      $('qa-real-lock').style.display = p.is_simulation ? 'none' : 'block';
      $('btn-qa-change-url').style.display = 'inline-block';
      const hasPhDefect = Boolean(p.latest_qa && (p.latest_qa.defects || []).some((d) => d.id === 'QA-PLACEHOLDER-PENDING'));
      $('btn-qa-fill-ph').style.display = (p.has_internal_html && hasPhDefect) ? 'inline-block' : 'none';
      const resBox = $('qa-result-box');
      if (p.latest_qa && p.latest_qa.release_recommendation === 'fail') {
        resBox.className = 'probe-box show fail';
        resBox.innerHTML = renderProbeSummaryHtml(
          { passed: false, checks_passed: p.latest_qa.checks_passed, defects: p.latest_qa.defects, summary: p.latest_qa.probe_summary },
          'Kết quả lần kiểm duyệt gần nhất'
        );
      } else {
        resBox.className = 'probe-box';
        resBox.innerHTML = '';
      }
      $('qa-modal').classList.add('open');
    }
    function switchQaToEditStaging() {
      const pid = $('qa-project-id').value;
      closeModal('qa-modal');
      if (pid) openStagingModal(pid);
    }
    function switchQaToPlaceholderEditor() {
      const pid = $('qa-project-id').value;
      closeModal('qa-modal');
      if (pid) openPlaceholderModal(pid);
    }
    async function submitQaModal() {
      const projectId = $('qa-project-id').value;
      const p = __projectsById.get(projectId);
      const skipProbe = Boolean(p && p.is_simulation && $('qa-skip-probe').checked);
      const btn = $('btn-run-qa');
      const resBox = $('qa-result-box');
      btn.disabled = true;
      btn.textContent = skipProbe ? '⏳ Đang ghi nhận…' : '⏳ Đang quét sống bản chạy thử…';
      resBox.className = 'probe-box show';
      resBox.innerHTML = skipProbe
        ? '⏳ Đang ghi nhận kiểm duyệt chế độ MÔ PHỎNG (bỏ qua quét mạng)…'
        : '⏳ Máy chủ đang kết nối & kiểm tra sống 6 tiêu chí trên bản chạy thử…';
      try {
        const res = await apiPost(`/workflows/wf09/qa/${encodeURIComponent(projectId)}`, {
          actor: 'A09',
          skip_live_probe: skipProbe,
          defects: [],
        });
        await loadDashboard();
        if (res.passed) {
          showToast('Kiểm duyệt chất lượng ĐẠT — đã gửi phiếu duyệt xuất bản lên Hộp thư Phê duyệt!', 'ok');
          closeModal('qa-modal');
        } else {
          const qr = res.qa_report || {};
          const hasPh = (qr.defects || []).some((d) => d.id === 'QA-PLACEHOLDER-PENDING');
          $('btn-qa-fill-ph').style.display = (p && p.has_internal_html && hasPh) ? 'inline-block' : 'none';
          resBox.className = 'probe-box show fail';
          resBox.innerHTML = renderProbeSummaryHtml(
            { passed: false, checks_passed: qr.checks_passed, defects: qr.defects, summary: qr.probe_summary },
            'Kiểm duyệt bị CHẶN'
          );
          showToast('Bản chạy thử KHÔNG ĐẠT kiểm duyệt — vui lòng sửa lỗi hoặc đổi link bản chạy thử!', 'error');
        }
      } catch (err) {
        resBox.className = 'probe-box show fail';
        resBox.textContent = `Lỗi kiểm duyệt: ${err.message}`;
        showToast(`Lỗi kiểm duyệt: ${err.message}`, 'error');
      } finally {
        btn.disabled = false;
        btn.textContent = '🧪 Bắt đầu kiểm duyệt sống';
      }
    }

    // --- Modal 10: Quick Placeholder Editor (Custom Web) ---
    async function openPlaceholderModal(projectId) {
      const p = __projectsById.get(projectId);
      if (!p) return;
      $('ph-project-id').value = projectId;
      $('ph-info').textContent = `${p.customer_name.replace(/^\[SIMULATION\]\s*/i, '')} (${p.domain})`;
      $('ph-list').innerHTML = '<div class="empty">⏳ Đang quét các vị trí chữ giữ chỗ…</div>';
      $('placeholder-modal').classList.add('open');
      try {
        const res = await apiRequest('GET', `/projects/${encodeURIComponent(projectId)}/staging-placeholders`);
        const items = res.items || [];
        if (!items.length) {
          $('ph-list').innerHTML = '<div class="probe-box show ok"><strong>✅ Tuyệt vời!</strong> Không còn vị trí <code>[Cần khách cung cấp]</code> nào trên bản chạy thử.</div>';
          $('btn-save-ph').disabled = true;
          return;
        }
        $('btn-save-ph').disabled = false;
        $('ph-list').innerHTML = items.map((it) => `
          <div style="background:#f8fafc;border:1px solid var(--border);border-radius:8px;padding:9px 10px">
            <div style="font-size:11.5px;color:var(--muted);margin-bottom:4px">Vị trí #${it.index + 1}: <span>${esc(it.context_before)}</span> <strong style="color:var(--danger)">[Cần khách cung cấp]</strong> <span>${esc(it.context_after)}</span></div>
            <input type="text" class="ph-input" data-idx="${it.index}" placeholder="Nhập thông tin thật của khách (để trống nếu giữ nguyên)…" />
          </div>
        `).join('');
      } catch (err) {
        $('ph-list').innerHTML = `<div class="inline-err show">${esc(err.message)}</div>`;
        $('btn-save-ph').disabled = true;
      }
    }
    async function submitPlaceholderEditor() {
      const projectId = $('ph-project-id').value;
      const inputs = [...document.querySelectorAll('#ph-list .ph-input')];
      const replacements = inputs.map((el) => el.value.trim());
      const btn = $('btn-save-ph');
      btn.disabled = true; btn.textContent = '⏳ Đang cập nhật…';
      try {
        const res = await apiPost(`/projects/${encodeURIComponent(projectId)}/staging-content`, { replacements });
        showToast(`Đã cập nhật ${res.replaced_count} vị trí nội dung thật (còn ${res.remaining_placeholders} chỗ giữ chỗ)!`, 'ok');
        closeModal('placeholder-modal');
        await loadDashboard();
      } catch (err) { showToast(`Lỗi lưu nội dung: ${err.message}`, 'error'); }
      finally { btn.disabled = false; btn.textContent = '💾 Lưu nội dung thật & Kiểm tra lại'; }
    }

    // --- Slide-Over Project Detail Side Drawer (7-Step Stepper + Docs + Payments) ---
    const M_LABEL_VI = {
      M1: 'Bước 1 · Duyệt Hồ sơ yêu cầu',
      M2: 'Bước 2 · Lập phương án trải nghiệm',
      M3: 'Bước 3 · Chốt giao diện thiết kế',
      M4: 'Bước 4 · Dựng & gắn bản chạy thử',
      M5: 'Bước 5 · Kiểm duyệt chất lượng sống',
      M6: 'Bước 6 · Giám đốc duyệt xuất bản',
      M7: 'Bước 7 · Bàn giao & kích hoạt bảo trì',
    };
    function openProjectDrawer(projectId) {
      __openDrawerProjectId = projectId;
      renderProjectDrawer(projectId);
      $('project-drawer').classList.add('open');
    }
    function closeProjectDrawer() {
      __openDrawerProjectId = null;
      $('project-drawer').classList.remove('open');
    }
    function renderProjectDrawer(projectId) {
      const p = __projectsById.get(projectId);
      if (!p) return closeProjectDrawer();
      const isCustom = p.implementation_type === 'custom_web';
      const cleanCust = p.customer_name.replace(/^\[SIMULATION\]\s*/i, '');
      $('drw-title').textContent = `${normDomain(p.domain)} — ${cleanCust}`;
      $('drw-sub').innerHTML = `${esc(p.id)} · HĐ ${esc(p.contract_id || '—')} · ${esc(p.package_code)} (${fmtVnd(p.price_vnd)}) · ${isCustom ? '⚡ Website tự phát triển' : '🧩 WordPress'} · ${p.is_simulation ? 'MÔ PHỎNG' : 'THỰC TẾ'}`;

      const ms = p.milestones || [];
      let foundCurrent = false;
      const stepperHtml = ms.map((m) => {
        const done = m.status === 'done' || (m.code === 'M6' && p.production_approved);
        let cls = '';
        if (done) cls = 'done';
        else if (!foundCurrent) { cls = 'current'; foundCurrent = true; }
        let act = '';
        if (cls === 'current' && p.stage !== 'maintenance' && p.stage !== 'closed') {
          if (m.code === 'M1') act = `<button class="btn-purple btn-sm" onclick="advanceProjectStage('${esc(p.id)}','brief')">✓ Duyệt Bước 1</button>`;
          else if (m.code === 'M2' || m.code === 'M3') {
            act = p.stage === 'ux'
              ? `<button class="btn-purple btn-sm" onclick="advanceProjectStage('${esc(p.id)}','uxui')">🎨 Lập giao diện</button>`
              : `<button class="btn-purple btn-sm" onclick="advanceProjectStage('${esc(p.id)}','freeze')">🔒 Chốt thiết kế</button>`;
          } else if (m.code === 'M4') act = `<button class="btn-purple btn-sm" onclick="openStagingModal('${esc(p.id)}')">🏗 Gắn chạy thử</button>`;
          else if (m.code === 'M5') act = `<button class="btn-purple btn-sm" onclick="openQaModal('${esc(p.id)}')">🧪 Kiểm duyệt sống</button>`;
          else if (m.code === 'M6') act = `<button class="btn-subtle btn-sm" onclick="closeProjectDrawer();focusApprovalInbox('${esc(p.prod_deploy_approval_id || '')}')">⚡ Mở phiếu duyệt</button>`;
          else if (m.code === 'M7') act = `<button class="btn-approve btn-sm" onclick="openHandoverModal('${esc(p.id)}')">🚀 Bàn giao</button>`;
        }
        const icon = done ? '✅' : (cls === 'current' ? '👉' : '○');
        return `<div class="step-row ${cls}"><span>${icon} ${esc(M_LABEL_VI[m.code] || m.name)}</span><span>${act || (done ? shortTime(m.completed_at) : 'Chờ')}</span></div>`;
      }).join('');

      const docsLinks = [
        p.brief_doc_url ? `<a href="${esc(p.brief_doc_url)}" target="_blank" rel="noopener">📋 Kế hoạch Khởi động ↗</a>` : '',
        p.ux_ui_doc_url ? `<a href="${esc(p.ux_ui_doc_url)}" target="_blank" rel="noopener">🎨 Bản chốt Giao diện ↗</a>` : '',
        p.staging_url ? `<a href="${esc(p.staging_url)}" target="_blank" rel="noopener">🌐 Mở Bản chạy thử ↗</a>` : '',
        p.handover_doc_url ? `<a href="${esc(p.handover_doc_url)}" target="_blank" rel="noopener">📘 Hồ sơ Bàn giao ↗</a>` : '',
        p.drive_folder_url ? `<a href="${esc(p.drive_folder_url)}" target="_blank" rel="noopener">📁 Thư mục Drive ↗</a>` : '',
      ].filter(Boolean).join('');

      const customTools = p.has_internal_html ? `
        <div style="display:flex;gap:7px;flex-wrap:wrap;margin-top:8px">
          <button class="btn-primary btn-sm" onclick="openPlaceholderModal('${esc(p.id)}')">✏️ Điền nhanh thông tin khách</button>
          <a href="/projects/${encodeURIComponent(p.id)}/export-html" class="btn-subtle btn-sm" style="text-decoration:none;padding:5px 10px;border-radius:7px;font-weight:700">📦 Tải gói HTML bàn giao</a>
        </div>` : '';

      const lqa = p.latest_qa;
      const qaHtml = lqa
        ? `<div class="probe-box show ${lqa.release_recommendation === 'pass' ? 'ok' : 'fail'}">${renderProbeSummaryHtml({ passed: lqa.release_recommendation === 'pass', checks_passed: lqa.checks_passed, defects: lqa.defects, summary: { ...(lqa.probe_summary || {}), probe_mode: lqa.probe_mode || (lqa.probe_summary && lqa.probe_summary.probe_mode) } }, `Kiểm duyệt vòng ${p.qa_rounds}`)}</div>`
        : '<div class="empty">Chưa chạy vòng kiểm duyệt chất lượng nào.</div>';

      const pays = p.payments || [];
      const paysHtml = pays.length ? pays.map((pay) => {
        const isPaid = pay.status === 'paid';
        return `<div class="pay-row ${isPaid ? 'paid' : ''}">
          <div>
            <strong>${esc(pay.label)}</strong>
            <div class="kcard-meta">${fmtVnd(pay.amount_vnd)} · ${isPaid ? `✅ Đã thu (${shortTime(pay.paid_at)})` : '⏳ Chưa thu'}${pay.method ? ` · ${esc(pay.method)}` : ''}</div>
          </div>
          <button class="${isPaid ? 'btn-subtle' : 'btn-approve'} btn-sm" onclick="togglePaymentStatus('${esc(p.id)}','${esc(pay.id)}','${isPaid ? 'pending' : 'paid'}')">${isPaid ? '↩ Hoàn chưa thu' : '✓ Đánh dấu đã thu'}</button>
        </div>`;
      }).join('') : '<div class="empty">Chưa có đợt thanh toán nào.</div>';

      const aa = p.admin_access || {};
      const aaModeLabel = {
        self_managed_wp: '🧩 Khách tự quản trị WordPress (/wp-admin)',
        agency_care_managed: '🛡️ THIETKEVIP cập nhật qua gói Bảo trì',
        self_managed_custom: '🔑 Khách tự quản trị Hosting / Mã nguồn',
      }[aa.management_mode || (isCustom ? 'agency_care_managed' : 'self_managed_wp')] || '—';
      const pwdLabelMap = {
        client_email_reset: '📧 Khách tự đặt MK qua Email',
        one_time_link: '🔐 Link mật khẩu tự hủy 1 lần',
        agency_managed: '🛡️ Không dùng mật khẩu admin',
        other_secure: '💬 Gửi riêng qua Zalo / SMS',
      };
      const secs = p.handover_secrets || [];
      const secsHtml = secs.length ? secs.map((s) => {
        const stMap = {
          active: '<span class="pill pill-info">⏳ Chờ khách mở</span>',
          consumed: '<span class="pill pill-ok">✅ Đã mở &amp; tự hủy</span>',
          revoked: '<span class="pill pill-muted">🚫 Đã thu hồi</span>',
          expired: '<span class="pill pill-warn">⌛ Đã hết hạn</span>',
        };
        const revokeBtn = s.status === 'active'
          ? `<button class="btn-subtle btn-sm" onclick="revokeHandoverSecret('${esc(p.id)}','${esc(s.id)}')">🚫 Thu hồi</button>`
          : '';
        return `<div class="pay-row" style="margin-top:6px">
          <div>
            <strong class="mono" style="font-size:12px">${esc(s.id)}</strong> ${stMap[s.status] || ''}
            <div class="kcard-meta">Tạo ${shortTime(s.created_at)}${s.consumed_at ? ` · Mở lúc ${shortTime(s.consumed_at)}` : ` · Hạn ${shortTime(s.expires_at)}`}</div>
          </div>
          ${revokeBtn}
        </div>`;
      }).join('') : '<div class="kcard-meta" style="margin-top:6px">Chưa tạo link mật khẩu tự hủy 1 lần nào.</div>';

      const adminBoxHtml = `
        <div style="font-size:12.5px;display:flex;flex-direction:column;gap:4px">
          <div><strong>Hình thức:</strong> ${aaModeLabel}</div>
          ${aa.admin_login_url ? `<div><strong>Link Admin:</strong> <a href="${esc(aa.admin_login_url)}" target="_blank" rel="noopener">${esc(aa.admin_login_url)} ↗</a></div>` : ''}
          ${(aa.admin_username || aa.admin_email) ? `<div><strong>Tài khoản:</strong> <span class="mono">${esc(aa.admin_username || aa.admin_email)}</span></div>` : ''}
          ${aa.password_delivery_method ? `<div><strong>Mật khẩu:</strong> ${pwdLabelMap[aa.password_delivery_method] || esc(aa.password_delivery_method)}</div>` : ''}
          ${(aa.hosting_provider || aa.domain_registrar) ? `<div><strong>Hạ tầng:</strong> ${esc([aa.hosting_provider, aa.domain_registrar].filter(Boolean).join(' · '))}</div>` : ''}
        </div>
        <div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:9px">
          <button class="btn-subtle btn-sm" onclick="openAdminAccessModal('${esc(p.id)}')">✏️ Cập nhật quản trị</button>
          <button class="btn-primary btn-sm" onclick="openCreateSecretModal('${esc(p.id)}')">🔐 Tạo link mật khẩu 1 lần</button>
          <button class="btn-subtle btn-sm" onclick="openHandoverZaloModal('${esc(p.id)}', '')">💬 Mẫu tin Zalo bàn giao</button>
        </div>
        ${secsHtml}
      `;

      const pkgs = p.handover_packages || [];
      const canPackage = Boolean(p.qa_passed && p.production_approved);
      const mfVps = p.wp_build_manifest || {};
      let vpsStgDom = String(mfVps.vps_staging_domain || '').trim().toLowerCase();
      if (!vpsStgDom && p.staging_url && /^https?:\/\/stg-[a-z0-9-]+\./i.test(p.staging_url)) {
        try { vpsStgDom = new URL(p.staging_url).hostname.toLowerCase(); } catch {}
      }
      const isWpVpsManaged = p.implementation_type === 'wordpress' && Boolean(vpsStgDom);
      const vpsCleaned = Boolean(mfVps.vps_staging_cleaned_at);
      const vpsToolsHtml = isWpVpsManaged ? `
        <div style="background:#f0f9ff;border:1px solid #bae6fd;border-radius:8px;padding:9px 10px;margin-bottom:8px">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;flex-wrap:wrap">
            <span style="font-size:12px;color:#0c4a6e"><strong>🖥️ VPS Staging:</strong> <code>${esc(vpsStgDom)}</code>${p.wp_sql_attached ? ' · <span class="pill pill-ok">✓ Đã đính kèm DB thật</span>' : ''}${vpsCleaned ? ' · <span class="pill pill-muted">Đã dọn sạch trên VPS</span>' : ''}</span>
            <div style="display:flex;gap:6px;flex-wrap:wrap">
              ${!vpsCleaned ? `<button class="btn-subtle btn-sm" onclick="exportWpDbFromVps('${esc(p.id)}')">🗄️ Xuất DB từ VPS</button>` : ''}
              ${!vpsCleaned ? `<button class="btn-subtle btn-sm" style="color:#b91c1c" onclick="cleanupWpStagingOnVps('${esc(p.id)}','${esc(vpsStgDom)}')">🧹 Dọn Staging VPS</button>` : ''}
            </div>
          </div>
          ${p.wp_sql_source_note ? `<div class="kcard-meta" style="margin-top:4px;color:#0369a1">${esc(p.wp_sql_source_note)}</div>` : ''}
        </div>` : '';

      const pkgsListHtml = pkgs.length ? [...pkgs].reverse().map((pk) => {
        const kb = Math.max(1, Math.round((pk.size_bytes || 0) / 1024));
        const dbNote = pk.database_required && !pk.database_included
          ? ' · ⚠️ Chưa kèm DB WordPress (bấm "Xuất DB từ VPS" rồi đóng gói lại)'
          : (pk.database_included ? ' · ✅ Kèm database/website.sql thật' : ' · Không cần SQL');
        return `<div class="pay-row paid" style="margin-top:6px">
          <div>
            <strong>📦 ${esc(pk.filename)}</strong> <span class="pill pill-ok">✓ Đã kiểm tra SHA-256 &amp; Bí mật</span>
            <div class="kcard-meta">${pk.files_count} tệp · ${kb} KB · Đã tải ${pk.download_count || 0} lần${esc(dbNote)}</div>
          </div>
          <a href="/projects/${encodeURIComponent(p.id)}/handover-package/${encodeURIComponent(pk.id)}/download" class="btn-approve btn-sm" style="text-decoration:none;padding:6px 10px;border-radius:7px;font-weight:700">⬇️ Tải .zip</a>
        </div>`;
      }).join('') : `<div class="kcard-meta">${canPackage ? 'Sẵn sàng đóng gói Bộ bàn giao Website (.zip) gồm mã nguồn, tài liệu &amp; checksum SHA-256.' : 'Cần đạt Kiểm duyệt sống (Bước 5) và Giám đốc duyệt xuất bản (Bước 6) trước khi đóng gói.'}</div>`;

      $('drw-body').innerHTML = `
        <div class="drawer-sec">
          <h4><span>🗺 Lộ trình triển khai 7 bước</span><span class="pill pill-info">${p.milestones_done}/${p.milestones_total} mốc</span></h4>
          <div class="stepper">${stepperHtml}</div>
        </div>
        <div class="drawer-sec">
          <h4><span>📂 Tài liệu & Công cụ dự án</span>${p.staging_ready && !p.qa_passed ? `<button class="btn-subtle btn-sm" onclick="openStagingModal('${esc(p.id)}')">🔧 Đổi bản chạy thử</button>` : ''}</h4>
          <div class="kcard-links" style="margin-top:0">${docsLinks || '<span class="empty">Chưa có tài liệu</span>'}</div>
          ${customTools}
        </div>
        <div class="drawer-sec">
          <h4><span>📦 Bộ Bàn Giao Website (.zip)</span>${canPackage ? `<button class="btn-primary btn-sm" onclick="createHandoverPackage('${esc(p.id)}')">📦 Đóng gói bản mới</button>` : ''}</h4>
          ${vpsToolsHtml}
          ${pkgsListHtml}
        </div>
        <div class="drawer-sec">
          <h4><span>🔑 Thông tin Quản trị &amp; Mật khẩu Tự hủy</span></h4>
          ${adminBoxHtml}
        </div>
        <div class="drawer-sec">
          <h4><span>🧪 Kết quả Kiểm duyệt gần nhất</span><button class="btn-subtle btn-sm" onclick="openCRFormFor('${esc(p.id)}');closeProjectDrawer()">+ Yêu cầu GĐ4</button></h4>
          ${qaHtml}
        </div>
        <div class="drawer-sec">
          <h4><span>💰 Sổ Thanh toán & Công nợ</span><span><strong style="color:var(--ok)">${fmtVnd(p.paid_vnd || 0)}</strong> / ${fmtVnd((p.paid_vnd || 0) + (p.outstanding_vnd || 0))}</span></h4>
          ${p.is_simulation ? '<div class="kcard-meta" style="margin-bottom:6px;color:#6d28d9">Dự án MÔ PHỎNG — thanh toán thử nghiệm sẽ KHÔNG cộng vào doanh thu thật.</div>' : ''}
          ${paysHtml}
          <div class="pay-add-row">
            <input type="text" id="drw-pay-label" placeholder="VD: Phí bảo trì tháng 01/2027" />
            <input type="number" id="drw-pay-amount" step="100000" min="0" placeholder="Số tiền (VNĐ)" value="1000000" />
            <button class="btn-primary btn-sm" onclick="addProjectPayment('${esc(p.id)}')">+ Thêm đợt thu</button>
          </div>
        </div>
      `;
    }
    async function togglePaymentStatus(projectId, paymentId, nextStatus) {
      try {
        await apiPatch(`/projects/${encodeURIComponent(projectId)}/payments/${encodeURIComponent(paymentId)}`, {
          status: nextStatus,
          method: nextStatus === 'paid' ? 'Chuyển khoản ngân hàng' : '',
        });
        showToast(nextStatus === 'paid' ? 'Đã ghi nhận thu tiền thành công!' : 'Đã chuyển về trạng thái chưa thu.', 'ok');
        await loadDashboard();
      } catch (err) { showToast(`Lỗi cập nhật thanh toán: ${err.message}`, 'error'); }
    }
    async function addProjectPayment(projectId) {
      const label = ($('drw-pay-label').value || '').trim();
      const amount_vnd = Number($('drw-pay-amount').value || 0);
      if (label.length < 2 || amount_vnd <= 0) return showToast('Nhập tên đợt thu và số tiền > 0 ₫.', 'error');
      try {
        await apiPost(`/projects/${encodeURIComponent(projectId)}/payments`, { label, amount_vnd, status: 'pending' });
        showToast(`Đã thêm đợt thu "${label}" (${fmtVnd(amount_vnd)})!`, 'ok');
        await loadDashboard();
      } catch (err) { showToast(`Lỗi thêm đợt thu: ${err.message}`, 'error'); }
    }

    // --- Admin Access & One-Time Secret Helpers ---
    function fillStrongPassword(inputId) {
      const upper = 'ABCDEFGHJKLMNPQRSTUVWXYZ';
      const lower = 'abcdefghijkmnopqrstuvwxyz';
      const digits = '23456789';
      const syms = '@#$%!&*';
      const all = upper + lower + digits + syms;
      const arr = new Uint32Array(16);
      window.crypto.getRandomValues(arr);
      const chars = [
        upper[arr[0] % upper.length],
        lower[arr[1] % lower.length],
        digits[arr[2] % digits.length],
        syms[arr[3] % syms.length],
      ];
      for (let i = 4; i < 14; i++) chars.push(all[arr[i] % all.length]);
      for (let i = chars.length - 1; i > 0; i--) {
        const j = arr[i % arr.length] % (i + 1);
        [chars[i], chars[j]] = [chars[j], chars[i]];
      }
      $(inputId).value = chars.join('');
      showToast('Đã tạo mật khẩu mạnh 14 ký tự!', 'ok');
    }
    async function copyFieldText(inputId, label) {
      const val = $(inputId).value || '';
      if (!val) return showToast('Không có nội dung để copy.', 'error');
      try {
        await navigator.clipboard.writeText(val);
        showToast(`Đã copy ${label}!`, 'ok');
      } catch {
        $(inputId).select();
        showToast('Vui lòng bấm Ctrl+C để copy.');
      }
    }
    function buildHandoverZaloMessage(p, secretShareUrl) {
      const cleanCust = (p.customer_name || p.domain).replace(/^\[SIMULATION\]\s*/i, '');
      const prodUrl = (p.wp_build_manifest && p.wp_build_manifest.production_url) || `https://${normDomain(p.domain)}`;
      const aa = p.admin_access || {};
      const isCustom = p.implementation_type === 'custom_web';
      const mode = aa.management_mode || (isCustom ? 'agency_care_managed' : 'self_managed_wp');
      const lines = [
        `Kính gửi Anh/Chị đại diện ${cleanCust},`,
        '',
        `THIETKEVIP xin chúc mừng website chính thức của Quý công ty đã hoàn tất kiểm duyệt và chính thức đi vào hoạt động:`,
        `🌐 Website chính thức: ${prodUrl}`,
      ];
      if (!isCustom || mode === 'self_managed_custom') {
        const loginUrl = aa.admin_login_url || (!isCustom ? `${prodUrl.replace(/\/$/, '')}/wp-admin` : '');
        if (loginUrl) lines.push(`🔑 Trang đăng nhập quản trị: ${loginUrl}`);
        if (aa.admin_username || aa.admin_email) lines.push(`👤 Tài khoản quản trị: ${aa.admin_username || aa.admin_email}`);
      } else {
        lines.push(`⚙️ Quản trị nội dung: Website chạy kiến trúc tốc độ cao bảo mật (không dùng /wp-admin). Khi cần sửa chữ, ảnh hoặc giá sản phẩm, Anh/Chị nhắn trực tiếp Zalo này để THIETKEVIP cập nhật miễn phí (≤ 1,5h/lần trong gói bảo trì).`);
      }
      if (secretShareUrl) {
        lines.push('');
        lines.push(`🔐 Link nhận mật khẩu đăng nhập bảo mật (CHỈ XEM ĐƯỢC 1 LẦN rồi tự xóa vĩnh viễn):`);
        lines.push(secretShareUrl);
        lines.push(`⚠️ Nhờ Anh/Chị bấm mở link trên, đăng nhập và đổi sang mật khẩu riêng trong vòng 24 giờ nhé!`);
      } else if (!isCustom && aa.password_delivery_method === 'client_email_reset') {
        lines.push(`🔐 Mật khẩu lần đầu: Anh/Chị bấm "Quên mật khẩu" tại trang đăng nhập để tự đặt mật khẩu riêng về email quản trị (an toàn tuyệt đối).`);
      }
      lines.push('');
      lines.push(`🛡️ Website đã kích hoạt Bảo hành miễn phí 90 ngày & theo dõi ổn định 24/7.`);
      lines.push(`Cần hỗ trợ thêm bất kỳ lúc nào, Anh/Chị cứ nhắn trực tiếp Zalo/Hotline: 0908 253 547.`);
      lines.push(`Trân trọng, THIETKEVIP · https://thietkevip.com`);
      return lines.join('\n');
    }
    function openHandoverZaloModal(projectId, secretShareUrl, expiresAt) {
      const p = __projectsById.get(projectId);
      if (!p) return;
      const cleanCust = p.customer_name.replace(/^\[SIMULATION\]\s*/i, '');
      $('sr-info').textContent = `${cleanCust} (${p.domain}) · ${p.implementation_type === 'custom_web' ? 'Website tự phát triển' : 'WordPress'}`;
      if (secretShareUrl) {
        $('sr-link-section').style.display = 'flex';
        $('sr-link').value = secretShareUrl;
        $('sr-expiry').textContent = expiresAt
          ? `⏳ Link sẽ tự hủy ngay sau khi khách bấm mở 1 lần, hoặc tự xóa vào ${new Date(expiresAt).toLocaleString('vi-VN', { hour12: false })}.`
          : '⏳ Link tự hủy ngay sau khi khách bấm mở 1 lần.';
      } else {
        $('sr-link-section').style.display = 'none';
        $('sr-link').value = '';
      }
      $('sr-zalo-msg').value = buildHandoverZaloMessage(p, secretShareUrl || '');
      $('secret-result-modal').classList.add('open');
    }

    function openAdminAccessModal(projectId) {
      const p = __projectsById.get(projectId);
      if (!p) return;
      const isCustom = p.implementation_type === 'custom_web';
      const aa = p.admin_access || {};
      const prodUrl = (p.wp_build_manifest && p.wp_build_manifest.production_url) || `https://${normDomain(p.domain)}`;
      $('aa-project-id').value = p.id;
      $('aa-info').textContent = `${p.customer_name.replace(/^\[SIMULATION\]\s*/i, '')} (${p.domain})`;
      $('aa-mode').value = aa.management_mode || (isCustom ? 'agency_care_managed' : 'self_managed_wp');
      $('aa-url').value = aa.admin_login_url || (!isCustom ? `${prodUrl.replace(/\/$/, '')}/wp-admin` : '');
      $('aa-user').value = aa.admin_username || aa.admin_email || '';
      $('aa-pwd-method').value = aa.password_delivery_method || (isCustom ? 'agency_managed' : 'client_email_reset');
      $('aa-hosting').value = aa.hosting_provider || '';
      $('aa-registrar').value = aa.domain_registrar || '';
      $('aa-notes').value = aa.notes || '';
      onAdminAccessModalModeChange();
      $('admin-access-modal').classList.add('open');
    }
    function onAdminAccessModalModeChange() {
      const isCare = $('aa-mode').value === 'agency_care_managed';
      $('aa-login-wrap').style.display = isCare ? 'none' : 'grid';
      $('aa-pwd-wrap').style.display = isCare ? 'none' : 'block';
    }
    async function submitAdminAccessModal() {
      const projectId = $('aa-project-id').value;
      const mode = $('aa-mode').value;
      const userVal = $('aa-user').value.trim();
      const btn = $('btn-save-aa');
      btn.disabled = true; btn.textContent = '⏳ Đang lưu…';
      try {
        await apiPatch(`/projects/${encodeURIComponent(projectId)}/admin-access`, {
          management_mode: mode,
          admin_login_url: mode === 'agency_care_managed' ? '' : $('aa-url').value.trim(),
          admin_username: mode === 'agency_care_managed' ? '' : userVal,
          admin_email: userVal.includes('@') ? userVal : '',
          password_delivery_method: mode === 'agency_care_managed' ? 'agency_managed' : $('aa-pwd-method').value,
          hosting_provider: $('aa-hosting').value.trim(),
          domain_registrar: $('aa-registrar').value.trim(),
          notes: $('aa-notes').value.trim(),
        });
        showToast('Đã cập nhật Thông tin Quản trị vào Hồ sơ Bàn giao!', 'ok');
        closeModal('admin-access-modal');
        await loadDashboard();
      } catch (err) { showToast(`Lỗi lưu thông tin quản trị: ${err.message}`, 'error'); }
      finally { btn.disabled = false; btn.textContent = '💾 Lưu thông tin quản trị'; }
    }

    function openCreateSecretModal(projectId) {
      const p = __projectsById.get(projectId);
      if (!p) return;
      const aa = p.admin_access || {};
      const isCustom = p.implementation_type === 'custom_web';
      const prodUrl = (p.wp_build_manifest && p.wp_build_manifest.production_url) || `https://${normDomain(p.domain)}`;
      $('sc-project-id').value = p.id;
      $('sc-info').textContent = `${p.customer_name.replace(/^\[SIMULATION\]\s*/i, '')} (${p.domain})`;
      $('sc-url').value = aa.admin_login_url || (!isCustom ? `${prodUrl.replace(/\/$/, '')}/wp-admin` : '');
      $('sc-user').value = aa.admin_username || aa.admin_email || (!isCustom ? 'quantri_tkv' : '');
      $('sc-pass').value = '';
      $('sc-ttl').value = '24';
      $('sc-hosting').value = '';
      $('sc-domain').value = '';
      $('sc-notes').value = '';
      $('secret-create-modal').classList.add('open');
    }
    async function submitCreateSecretModal() {
      const projectId = $('sc-project-id').value;
      const btn = $('btn-create-sc');
      btn.disabled = true; btn.textContent = '⏳ Đang mã hóa…';
      try {
        const res = await apiPost(`/projects/${encodeURIComponent(projectId)}/handover-secret`, {
          admin_login_url: $('sc-url').value.trim(),
          admin_username: $('sc-user').value.trim(),
          admin_password: $('sc-pass').value.trim(),
          hosting_credentials: $('sc-hosting').value.trim(),
          domain_credentials: $('sc-domain').value.trim(),
          extra_notes: $('sc-notes').value.trim(),
          ttl_hours: Number($('sc-ttl').value || 24),
        });
        const fullUrl = window.location.origin + res.share_path;
        closeModal('secret-create-modal');
        await loadDashboard();
        openHandoverZaloModal(projectId, fullUrl, res.expires_at);
        showToast('Đã tạo Link Mật khẩu Tự hủy 1 lần thành công!', 'ok');
      } catch (err) { showToast(`Không tạo được link bảo mật: ${err.message}`, 'error'); }
      finally { btn.disabled = false; btn.textContent = '🔐 Mã hóa & Tạo Link Tự hủy 1 lần'; }
    }
    function revokeHandoverSecret(projectId, secretId) {
      openDecisionModal({
        title: '🚫 Thu hồi Link Mật khẩu Tự hủy',
        desc: `Xác nhận thu hồi ngay đường dẫn bảo mật ${secretId}? Dữ liệu mã hóa sẽ bị xóa vĩnh viễn và khách hàng không thể mở link này nữa.`,
        confirmLabel: '🚫 Thu hồi ngay',
        confirmClass: 'btn-reject',
        showNote: false,
        onConfirm: async () => {
          try {
            await apiRequest('DELETE', `/projects/${encodeURIComponent(projectId)}/handover-secret/${encodeURIComponent(secretId)}`);
            showToast(`Đã thu hồi và xóa vĩnh viễn link ${secretId}!`, 'ok');
            await loadDashboard();
          } catch (err) { showToast(`Lỗi thu hồi: ${err.message}`, 'error'); }
        },
      });
    }

    // --- Modal 6: Production Handover (M7 + Live Domain Check + Admin Access + Optional 1-Time Secret) ---
    function syncDefaultWpAdminUrl() {
      const p = __projectsById.get($('ho-project-id').value);
      if (!p || p.implementation_type === 'custom_web') return;
      const cur = ($('ho-admin-url').value || '').trim();
      const base = ($('ho-url').value || '').trim().replace(/\/$/, '');
      if (!cur || cur.endsWith('/wp-admin')) {
        $('ho-admin-url').value = base ? `${base}/wp-admin` : '';
      }
    }
    function onHandoverAdminModeChange() {
      const p = __projectsById.get($('ho-project-id').value);
      const isCustom = Boolean(p && p.implementation_type === 'custom_web');
      const mode = isCustom ? $('ho-mgmt-mode').value : 'self_managed_wp';
      const showLogin = !isCustom || mode === 'self_managed_custom';
      $('ho-admin-login-fields').style.display = showLogin ? 'flex' : 'none';
      if (!showLogin) {
        $('ho-secret-box').style.display = 'none';
      } else {
        onHandoverPwdMethodChange();
      }
    }
    function onHandoverPwdMethodChange() {
      const showSec = $('ho-admin-login-fields').style.display !== 'none' && $('ho-pwd-method').value === 'one_time_link';
      $('ho-secret-box').style.display = showSec ? 'flex' : 'none';
    }
    function openHandoverModal(projectId) {
      const p = __projectsById.get(projectId);
      if (!p) return;
      const isCustom = p.implementation_type === 'custom_web';
      const aa = p.admin_access || {};
      const dom = normDomain(p.domain);
      const matchedLead = [...__leadsById.values()].find((l) => normDomain(l.domain) === dom);
      const leadEmail = (matchedLead && /[^\s@]+@[^\s@]+\.[^\s@]+/.test(matchedLead.primary_contact || ''))
        ? (matchedLead.primary_contact.match(/[^\s@,;]+@[^\s@,;]+/) || [''])[0]
        : '';

      $('ho-project-id').value = p.id;
      $('ho-info').textContent = `${p.customer_name.replace(/^\[SIMULATION\]\s*/i, '')} (${p.domain})`;
      $('ho-badges').innerHTML = [
        p.qa_passed ? '<span class="pill pill-ok">Kiểm duyệt chất lượng ✓</span>' : '<span class="pill pill-danger">Chưa kiểm duyệt</span>',
        p.production_approved ? '<span class="pill pill-ok">Giám đốc đã duyệt xuất bản ✓</span>' : '<span class="pill pill-warn">Chờ Giám đốc duyệt xuất bản</span>',
      ].join('');
      $('ho-url').value = `https://${dom}`;
      $('ho-platform-tag').textContent = isCustom ? '⚡ Website tự phát triển' : '🧩 WordPress';
      $('ho-custom-mode-wrap').style.display = isCustom ? 'block' : 'none';
      $('ho-mgmt-mode').value = aa.management_mode || (isCustom ? 'agency_care_managed' : 'self_managed_wp');
      $('ho-admin-url').value = aa.admin_login_url || (isCustom ? '' : `https://${dom}/wp-admin`);
      $('ho-admin-user').value = aa.admin_username || aa.admin_email || leadEmail || '';
      $('ho-pwd-method').value = (aa.password_delivery_method && aa.password_delivery_method !== 'agency_managed')
        ? aa.password_delivery_method
        : 'client_email_reset';
      $('ho-hosting').value = aa.hosting_provider || (isCustom ? 'Firebase Hosting / Cloud Run' : '');
      $('ho-registrar').value = aa.domain_registrar || '';
      $('ho-sec-pass').value = '';
      $('ho-sec-extra').value = '';
      $('ho-sec-ttl').value = '24';
      onHandoverAdminModeChange();

      const hasDriveAndCli = Boolean(p.drive_folder_url && __lastData && __lastData.workspace_cli_available);
      $('ho-publish-doc').disabled = false;
      $('ho-publish-doc').checked = true;
      $('ho-doc-label').textContent = hasDriveAndCli
        ? 'Tự động xuất Hồ sơ Bàn giao & Hướng dẫn sử dụng lên Google Docs (trong thư mục Drive dự án)'
        : 'Tự động tạo Hồ sơ Bàn giao & Hướng dẫn sử dụng trên CRM (xem trực tiếp, in PDF & copy sang Google Docs)';
      $('ho-skip-probe').checked = false;
      $('ho-skip-wrap').style.display = p.is_simulation ? 'flex' : 'none';
      $('ho-real-lock').style.display = p.is_simulation ? 'none' : 'block';
      $('ho-probe-box').className = 'probe-box';
      $('ho-probe-box').innerHTML = '';
      validateHandoverUrl();
      $('handover-modal').classList.add('open');
      $('ho-url').focus();
    }
    function validateHandoverUrl() {
      const val = ($('ho-url').value || '').trim();
      const err = $('ho-err');
      const ok = /^https?:\/\/.+\..+/i.test(val);
      err.textContent = ok ? '' : 'Vui lòng nhập địa chỉ website chính thức hợp lệ bắt đầu bằng https://';
      err.classList.toggle('show', !ok);
      $('btn-submit-handover').disabled = !ok;
      return ok;
    }
    async function probeHandoverUrlNow() {
      if (!validateHandoverUrl()) return;
      const p = __projectsById.get($('ho-project-id').value);
      const btn = $('btn-probe-ho');
      const box = $('ho-probe-box');
      btn.disabled = true; btn.textContent = '⏳ Đang quét…';
      box.className = 'probe-box show';
      box.textContent = '⏳ Đang kiểm tra kết nối sống website chính thức…';
      try {
        const res = await apiPost('/workflows/wf08/probe-staging', {
          staging_url: $('ho-url').value.trim(),
          implementation_type: (p && p.implementation_type) || 'wordpress',
        });
        const sum = res.summary || {};
        const reachable = !sum.error && sum.http_status >= 200 && sum.http_status < 400;
        box.className = `probe-box show ${reachable ? 'ok' : 'fail'}`;
        box.innerHTML = reachable
          ? `<strong>✅ Website chính thức đang hoạt động!</strong> HTTP ${sum.http_status} · ${sum.latency_ms ?? '—'} ms · HTTPS ${sum.ssl_valid ? '✓' : '—'}`
          : `<strong>❌ Không truy cập được website chính:</strong> ${esc(sum.error || ('HTTP ' + sum.http_status))}`;
      } catch (err) {
        box.className = 'probe-box show fail';
        box.textContent = `Lỗi kiểm tra: ${err.message}`;
      } finally {
        btn.disabled = false; btn.textContent = '🔍 Kiểm tra web chính';
      }
    }
    async function submitHandoverModal() {
      if (!validateHandoverUrl()) return;
      const projectId = $('ho-project-id').value;
      const p = __projectsById.get(projectId);
      const isCustom = Boolean(p && p.implementation_type === 'custom_web');
      const mode = isCustom ? $('ho-mgmt-mode').value : 'self_managed_wp';
      const showLogin = !isCustom || mode === 'self_managed_custom';
      const userVal = $('ho-admin-user').value.trim();
      const pwdMethod = showLogin ? $('ho-pwd-method').value : 'agency_managed';
      const wantOneTimeSecret = showLogin && pwdMethod === 'one_time_link' && (
        $('ho-sec-pass').value.trim() || $('ho-sec-extra').value.trim()
      );
      const publishDoc = $('ho-publish-doc').checked && !$('ho-publish-doc').disabled;
      const skipProbe = Boolean(p && p.is_simulation && $('ho-skip-probe').checked);
      const btn = $('btn-submit-handover');
      btn.disabled = true; btn.textContent = skipProbe ? '⏳ Đang hoàn tất bàn giao…' : '⏳ Đang kiểm tra web chính & bàn giao…';
      try {
        await apiPost(`/projects/${encodeURIComponent(projectId)}/handover`, {
          actor: 'A10',
          production_url: $('ho-url').value.trim(),
          publish_doc: publishDoc,
          skip_live_probe: skipProbe,
          admin_access: {
            management_mode: mode,
            admin_login_url: showLogin ? $('ho-admin-url').value.trim() : '',
            admin_username: showLogin ? userVal : '',
            admin_email: userVal.includes('@') ? userVal : '',
            password_delivery_method: pwdMethod,
            hosting_provider: $('ho-hosting').value.trim(),
            domain_registrar: $('ho-registrar').value.trim(),
          },
        });
        let createdSecretUrl = '';
        let createdSecretExp = '';
        if (wantOneTimeSecret) {
          const secRes = await apiPost(`/projects/${encodeURIComponent(projectId)}/handover-secret`, {
            admin_login_url: $('ho-admin-url').value.trim(),
            admin_username: userVal,
            admin_password: $('ho-sec-pass').value.trim(),
            hosting_credentials: $('ho-sec-extra').value.trim(),
            ttl_hours: Number($('ho-sec-ttl').value || 24),
          });
          createdSecretUrl = window.location.origin + secRes.share_path;
          createdSecretExp = secRes.expires_at;
        }
        showToast(`Đã bàn giao ${p ? p.domain : projectId} → chuyển sang GĐ3 Quản lý & Bảo trì!`, 'ok');
        closeModal('handover-modal');
        await loadDashboard();
        openHandoverZaloModal(projectId, createdSecretUrl, createdSecretExp);
      } catch (err) {
        $('ho-probe-box').className = 'probe-box show fail';
        $('ho-probe-box').textContent = err.message;
        const cleanMsg = String(err.message || '').startsWith('Chưa thể bàn giao') ? err.message : `Chưa thể bàn giao: ${err.message}`;
        showToast(cleanMsg, 'error');
      }
      finally { btn.disabled = false; btn.textContent = '🚀 Xác nhận bàn giao & Vào GĐ3'; }
    }

    function focusApprovalInbox(approvalId) {
      toggleApprovalPanel(true);
      const sec = $('sec-approvals');
      if (sec) {
        sec.scrollIntoView({ behavior: 'smooth', block: 'start' });
        const target = approvalId ? document.getElementById(`apr-card-${approvalId}`) : sec;
        if (target) {
          target.classList.remove('flash-highlight');
          void target.offsetWidth;
          target.classList.add('flash-highlight');
        }
      }
      showToast('Vui lòng bấm "Phê duyệt" trong Hộp thư Phê duyệt ở đầu trang trước khi bàn giao.', 'ok');
    }

    async function advanceProjectStage(projectId, step) {
      const p = __projectsById.get(projectId);
      if (!p) return;
      if (step === 'staging') return openStagingModal(projectId);
      if (step === 'qa') return openQaModal(projectId);
      if (step === 'handover') return openHandoverModal(projectId);
      if (step === 'brief') {
        return openDecisionModal({
          title: `✓ Duyệt Hồ sơ yêu cầu (Bước 1)`,
          desc: `Xác nhận duyệt Hồ sơ yêu cầu cho dự án ${p.domain} để mở khóa bước thiết kế giao diện?`,
          confirmLabel: '✓ Duyệt Bước 1',
          confirmClass: 'btn-purple',
          showNote: true,
          defaultNote: 'Duyệt Hồ sơ yêu cầu từ CRM',
          onConfirm: async (note) => {
            try {
              await apiPost(`/projects/${encodeURIComponent(projectId)}/brief-approve`, { actor: 'founder', note });
              showToast(`Đã duyệt Hồ sơ yêu cầu (Bước 1) cho ${p.domain}.`, 'ok');
              await loadDashboard();
            } catch (err) { showToast(`Chưa thể chuyển bước: ${err.message}`, 'error'); }
          },
        });
      }
      if (step === 'uxui') {
        try {
          await apiPost(`/workflows/wf07/ux-ui/${encodeURIComponent(projectId)}`, { publish_doc: false });
          showToast(`Đã hoàn tất phương án giao diện cho ${p.domain}.`, 'ok');
          await loadDashboard();
        } catch (err) { showToast(`Chưa thể chuyển bước: ${err.message}`, 'error'); }
        return;
      }
      if (step === 'freeze') {
        return openDecisionModal({
          title: `🔒 Chốt giao diện thiết kế (Bước 2–3)`,
          desc: `Xác nhận chốt giao diện thiết kế cho ${p.domain} để chuyển sang dựng bản chạy thử (Bước 4)?`,
          confirmLabel: '🔒 Chốt giao diện',
          confirmClass: 'btn-purple',
          showNote: true,
          defaultNote: 'Chốt giao diện từ CRM',
          onConfirm: async (note) => {
            try {
              await apiPost(`/projects/${encodeURIComponent(projectId)}/design-freeze`, { actor: 'founder', note });
              showToast(`Đã chốt giao diện thiết kế cho ${p.domain}.`, 'ok');
              await loadDashboard();
            } catch (err) { showToast(`Chưa thể chuyển bước: ${err.message}`, 'error'); }
          },
        });
      }
    }

    // --- Audit, Proposal, Maintenance & CR Actions ---
    function approveAudit(auditId) {
      openDecisionModal({
        title: `✓ Duyệt báo cáo phân tích`,
        desc: `Xác nhận duyệt báo cáo phân tích ${auditId} để mở khóa tạo Đề xuất báo giá?`,
        confirmLabel: '✓ Duyệt phân tích',
        confirmClass: 'btn-primary',
        showNote: true,
        defaultNote: 'Duyệt từ Trung tâm Điều hành',
        onConfirm: async (note) => {
          try {
            await apiPost(`/audits/${encodeURIComponent(auditId)}/approve`, { actor: 'founder', note });
            showToast(`Đã duyệt báo cáo phân tích ${auditId}.`, 'ok');
            await loadDashboard();
          } catch (err) { showToast(err.message, 'error'); }
        },
      });
    }
    function generateProposal(auditId) {
      openDecisionModal({
        title: `📄 Tạo Đề xuất báo giá`,
        desc: `Tạo bản nháp Đề xuất báo giá từ báo cáo phân tích ${auditId} và gửi lên Hộp thư Phê duyệt?`,
        confirmLabel: '📄 Tạo đề xuất báo giá',
        confirmClass: 'btn-primary',
        showNote: false,
        onConfirm: async () => {
          try {
            const d = await apiPost('/workflows/wf04/proposal', { audit_id: auditId, publish_workspace: false });
            showToast(d.deduplicated ? `Đề xuất báo giá cho ${auditId} đã tồn tại.` : `Đã tạo Đề xuất ${d.proposal.id} & gửi lên Hộp thư Phê duyệt.`, 'ok');
            await loadDashboard();
          } catch (err) { showToast(err.message, 'error'); }
        },
      });
    }
    async function runMaintCheck(projectId, url) {
      showToast(`Đang quét sống ${url}…`, 'ok');
      try {
        const d = await apiPost('/workflows/wf10/maintenance-check', { project_id: projectId, url });
        const httpTxt = d.http_status != null ? `HTTP ${d.http_status}` : 'Không kết nối được / Lỗi DNS';
        showToast(`${url}: ${httpTxt} · ${d.latency_ms ?? '—'}ms · SSL còn ${d.ssl_days_remaining ?? '—'} ngày (${statusLabel(d.status)})`, d.status === 'ok' ? 'ok' : 'error');
        await loadDashboard();
      } catch (err) { showToast(`Lỗi quét bảo trì: ${err.message}`, 'error'); }
    }
    async function runScheduledMaintenanceSweep() {
      startBusy('Đang quét sống toàn bộ website GĐ3 Bảo trì (HTTP · SSL · Tốc độ · Biểu mẫu)…');
      try {
        const res = await apiPost('/workflows/wf10/scheduled-sweep', {
          max_targets: 20,
          include_simulations: __scopeFilter !== 'real',
          include_agency_site: true,
          actor: 'founder',
        });
        const msg = `Đã quét ${res.checked_count} website: ${res.ok_count} ổn định · ${res.warning_count} cảnh báo · ${res.incident_count} sự cố.`;
        finishBusy(msg);
        showToast(msg, res.incident_count > 0 ? 'error' : 'ok');
        await loadDashboard();
      } catch (err) {
        closeBusy();
        showToast(`Lỗi quét hàng loạt: ${err.message}`, 'error');
      }
    }
    async function runOpsCleanupExpired() {
      try {
        const res = await apiPost('/ops/cleanup-expired', {});
        showToast(`Đã dọn xong: xóa mã hóa ${res.secrets_scrubbed} link mật khẩu hết hạn · đóng ${res.demos_expired} bản mẫu quá hạn 30 ngày.`, 'ok');
        await loadDashboard();
      } catch (err) { showToast(`Lỗi dọn dữ liệu: ${err.message}`, 'error'); }
    }
    function runOpsPurgeSimulations() {
      openDecisionModal({
        title: '🧪 Dọn sạch toàn bộ dữ liệu MÔ PHỎNG',
        desc: 'Hệ thống sẽ chỉ xóa các dự án, yêu cầu GĐ4, link bí mật và lượt quét mang cờ MÔ PHỎNG (is_simulation = true). Mọi khách hàng, dự án thương mại THỰC TẾ và dữ liệu thietkevip.com được giữ nguyên 100%.',
        confirmLabel: '🧹 Xác nhận dọn dữ liệu MÔ PHỎNG',
        confirmClass: 'btn-reject',
        showNote: false,
        onConfirm: async () => {
          try {
            const res = await apiPost('/ops/purge-simulations', {});
            const d = res.deleted || {};
            showToast(`Đã dọn sạch ${res.total_deleted || 0} bản ghi mô phỏng (${d.projects || 0} dự án, ${d.change_requests || 0} CR, ${d.handover_secrets || 0} link bí mật).`, 'ok');
            await loadDashboard();
          } catch (err) { showToast(`Lỗi dọn dữ liệu mô phỏng: ${err.message}`, 'error'); }
        },
      });
    }
    function updateCRQuotePreview() {
      const box = $('cr-quote-preview');
      if (!box) return;
      const cat = $('f-cr-cat').value;
      const hrs = Math.max(0.5, parseFloat($('f-cr-hours').value) || 0.5);
      const care = $('f-cr-care').checked;
      const eligibleFree = care && (cat === 'bug_fix' || cat === 'content_edit') && hrs <= 1.5;
      const vnd = eligibleFree ? 0 : Math.round(hrs * 500000);
      box.classList.toggle('free', eligibleFree);
      if (eligibleFree) {
        box.innerHTML = `💰 Tạm tính báo giá: <strong>0 ₫</strong> (Miễn phí trong gói bảo trì)<small>Áp dụng cho sửa lỗi / chỉnh nội dung ≤ 1,5 giờ</small>`;
      } else if (care) {
        box.innerHTML = `💰 Tạm tính báo giá: <strong>${fmtVnd(vnd)}</strong> (${hrs} giờ × 500.000 ₫/giờ)<small>Ngoài hạn mức miễn phí gói bảo trì (chỉ miễn phí sửa lỗi / chỉnh nội dung ≤ 1,5 giờ)</small>`;
      } else {
        box.innerHTML = `💰 Tạm tính báo giá: <strong>${fmtVnd(vnd)}</strong> (${hrs} giờ × 500.000 ₫/giờ)<small>Khách hàng chỉ thanh toán sau khi đồng ý báo giá</small>`;
      }
    }
    async function createCR() {
      const project_id = $('f-cr-project').value;
      const request_summary = $('f-cr-summary').value.trim();
      const category = $('f-cr-cat').value;
      const est_hours = parseFloat($('f-cr-hours').value) || 2;
      const included_in_care_plan = $('f-cr-care').checked;
      if (!project_id || request_summary.length < 5) return showToast('Chọn dự án và mô tả yêu cầu tối thiểu 5 ký tự.', 'error');
      const btn = $('btn-create-cr');
      btn.disabled = true; btn.textContent = '⏳ Đang tạo yêu cầu…';
      try {
        const d = await apiPost('/stage4/change-requests', {
          project_id, request_summary, category, est_hours, included_in_care_plan, requested_by: 'founder',
        });
        showToast(`Đã tạo ${d.change_request.id} (${fmtVnd(d.change_request.quote_vnd)}) · gửi lên Hộp thư Phê duyệt!`, 'ok');
        $('f-cr-summary').value = '';
        $('cr-form-details').open = false;
        await loadDashboard();
      } catch (err) { showToast(`Lỗi tạo yêu cầu GĐ4: ${err.message}`, 'error'); }
      finally { btn.disabled = false; btn.textContent = 'Tạo yêu cầu & Gửi duyệt báo giá'; }
    }
    async function startCR(crId) {
      try {
        await apiPost(`/stage4/change-requests/${encodeURIComponent(crId)}/start`, { actor: 'A07', staging_note: 'Đang triển khai trên bản chạy thử trước khi bàn giao' });
        showToast(`Đã bắt đầu triển khai ${crId} trên bản chạy thử.`, 'ok');
        await loadDashboard();
      } catch (err) { showToast(err.message, 'error'); }
    }
    function completeCR(crId) {
      const c = __crsById.get(crId);
      $('crc-id').value = crId;
      $('crc-info').textContent = c ? `${c.id} · ${normDomain(c.domain)} — ${c.request_summary}` : crId;
      $('crc-url').value = c ? `https://${normDomain(c.domain)}` : '';
      $('crc-note').value = 'Kiểm duyệt đạt chuẩn, đã bàn giao và quay về GĐ3 Bảo trì';
      $('crc-skip-probe').checked = false;
      const isSim = Boolean(c && c.is_simulation);
      $('crc-skip-wrap').style.display = isSim ? 'flex' : 'none';
      $('crc-real-lock').style.display = isSim ? 'none' : 'block';
      $('crc-err').classList.remove('show');
      $('cr-complete-modal').classList.add('open');
    }
    async function submitCompleteCRModal() {
      const crId = $('crc-id').value;
      const c = __crsById.get(crId);
      const skipProbe = Boolean(c && c.is_simulation && $('crc-skip-probe').checked);
      const btn = $('btn-submit-crc');
      btn.disabled = true; btn.textContent = skipProbe ? '⏳ Đang hoàn tất…' : '⏳ Đang quét sống website…';
      $('crc-err').classList.remove('show');
      try {
        await apiPost(`/stage4/change-requests/${encodeURIComponent(crId)}/complete`, {
          qa_actor: 'A09',
          qa_passed: true,
          handover_note: $('crc-note').value.trim() || 'Kiểm duyệt đạt chuẩn, bàn giao & quay về GĐ3 Bảo trì',
          verify_url: $('crc-url').value.trim(),
          skip_live_probe: skipProbe,
        });
        showToast(
          skipProbe
            ? `Hoàn tất ${crId} (Mô phỏng — bỏ qua quét mạng) & quay về GĐ3 Bảo trì!`
            : `Hoàn tất ${crId} — đã quét sống ổn định & quay về GĐ3 Bảo trì!`,
          'ok'
        );
        closeModal('cr-complete-modal');
        await loadDashboard();
      } catch (err) {
        $('crc-err').textContent = err.message;
        $('crc-err').classList.add('show');
        showToast(err.message, 'error');
      } finally {
        btn.disabled = false; btn.textContent = '✓ Quét sống & Hoàn tất về GĐ3';
      }
    }
    function openCRFormFor(projectId) {
      const det = $('cr-form-details');
      det.open = true;
      const sel = $('f-cr-project');
      if (projectId && [...sel.options].some((o) => o.value === projectId)) {
        sel.value = projectId;
      }
      updateCRQuotePreview();
      det.scrollIntoView({ behavior: 'smooth', block: 'center' });
      det.classList.remove('flash-highlight');
      void det.offsetWidth;
      det.classList.add('flash-highlight');
      $('f-cr-summary').focus();
    }

    // --- Redesign Modal & Image Paste ---
    function clearRefImage() {
      __refImageDataUrl = '';
      $('rd-file').value = '';
      $('rd-img-preview').style.display = 'none';
      $('rd-img-actions').style.display = 'none';
      $('rd-img-hint').innerHTML = '📋 Bấm chọn ảnh PNG/JPG/WebP hoặc nhấn <strong>Ctrl+V</strong> để dán ảnh chụp màn hình mẫu';
    }
    function handleRefFile(file) {
      if (!file || !file.type.startsWith('image/')) return showToast('Vui lòng chọn ảnh PNG, JPG hoặc WebP.', 'error');
      const reader = new FileReader();
      reader.onload = (ev) => {
        const img = new Image();
        img.onload = () => {
          const maxW = 1440;
          const scale = img.width > maxW ? (maxW / img.width) : 1;
          const canvas = document.createElement('canvas');
          canvas.width = Math.round(img.width * scale);
          canvas.height = Math.round(img.height * scale);
          canvas.getContext('2d').drawImage(img, 0, 0, canvas.width, canvas.height);
          __refImageDataUrl = canvas.toDataURL('image/jpeg', 0.85);
          $('rd-img-preview').src = __refImageDataUrl;
          $('rd-img-preview').style.display = 'inline-block';
          $('rd-img-actions').style.display = 'block';
          $('rd-img-hint').textContent = `✓ Đã nhận ảnh mẫu (${canvas.width}×${canvas.height}px) — AI sẽ thiết kế theo bố cục ảnh này`;
        };
        img.src = ev.target.result;
      };
      reader.readAsDataURL(file);
    }
    document.addEventListener('paste', (ev) => {
      if (!$('redesign-modal').classList.contains('open')) return;
      const items = (ev.clipboardData && ev.clipboardData.items) || [];
      for (const it of items) {
        if (it.type && it.type.startsWith('image/')) {
          handleRefFile(it.getAsFile());
          ev.preventDefault();
          break;
        }
      }
    });
    function checkRefUrlHint(val) {
      const warn = $('rd-ref-warn');
      if (/sites\.google\.com\/d\/.*\/edit|docs\.google\.com\/.*\/edit|figma\.com\/(file|design)\//i.test(val || '')) {
        warn.textContent = '⚠ Đây là link quản trị riêng tư (/edit) — AI không mở trực tiếp được. Hãy dán ảnh chụp màn hình (Ctrl+V) vào ô phía trên hoặc dùng link Publish công khai!';
        warn.style.display = 'block';
      } else { warn.style.display = 'none'; }
    }
    function openRedesignModal(packId, label, currentLayout, currentColor) {
      $('rd-pack-id').value = packId;
      $('rd-target-info').textContent = `Thiết kế lại từ: ${label} (${packId})`;
      $('rd-feedback').value = '';
      $('rd-char-count').textContent = '(0 / 20.000 ký tự)';
      $('rd-ref-url').value = '';
      $('rd-ref-warn').style.display = 'none';
      $('rd-mode').value = 'ai_custom';
      $('rd-layout').value = currentLayout || 'b2b_classic';
      $('rd-color').value = currentColor || '';
      $('rd-cta').value = '';
      $('rd-use-imgs').checked = true;
      clearRefImage();
      $('redesign-modal').classList.add('open');
      $('rd-feedback').focus();
    }
    async function submitRedesignDemo() {
      const packId = $('rd-pack-id').value;
      const feedback = $('rd-feedback').value.trim();
      if (feedback.length < 5) return showToast('Vui lòng nhập góp ý chỉnh sửa tối thiểu 5 ký tự.', 'error');
      const btn = $('btn-submit-redesign');
      btn.disabled = true; btn.textContent = '⏳ Trợ lý AI đang thiết kế mới (15–30s)…';
      startBusy('Trợ lý AI đang thiết kế lại bản xem thử theo góp ý của bạn (ước tính 15–30 giây)…');
      try {
        const res = await apiPost(`/stage1/demo-packs/${encodeURIComponent(packId)}/redesign`, {
          feedback,
          design_mode: $('rd-mode').value,
          include_source_images: $('rd-use-imgs').checked,
          reference_url: $('rd-ref-url').value.trim(),
          reference_image_base64: __refImageDataUrl,
          layout_style: $('rd-layout').value,
          color_override: $('rd-color').value,
          cta_override: $('rd-cta').value.trim(),
          refetch_source: true,
        });
        __selectedCardVer[res.pack.domain] = res.pack.id;
        closeModal('redesign-modal');
        finishBusy(
          `Đã tạo xong phiên bản xem thử v${res.pack.version} và gửi lên Hộp thư Phê duyệt!`,
          res.preview_path || '',
          `👁 Mở xem trước v${res.pack.version} ↗`
        );
        showToast(`Đã tạo xong bản xem thử v${res.pack.version}!`, 'ok');
        await loadDashboard();
      } catch (err) { closeBusy(); showToast(`Lỗi thiết kế lại bản xem thử: ${err.message}`, 'error'); }
      finally { btn.disabled = false; btn.textContent = '✨ Thiết kế lại bản Demo ngay'; }
    }

    // --- CSV Export (UTF-8 BOM for Excel) ---
    function exportLeadsCsv() {
      if (!__lastData) return showToast('Chưa có dữ liệu để xuất.', 'error');
      const leads = (__lastData.business.leads || []).filter((l) => matchesSearch(l.company_name, l.domain, l.primary_contact, l.contact_person, l.province, l.next_action));
      const header = ['Mã Lead', 'Doanh nghiệp', 'Website', 'Ngành', 'Tỉnh/TP', 'Người liên hệ', 'Kênh liên hệ', 'Điểm', 'Hạng', 'Trạng thái', 'Giá trị dự kiến', 'Ngày hẹn chăm sóc', 'Hành động kế tiếp', 'Ghi chú'];
      const q = (v) => '"' + String(v ?? '').replace(/"/g, '""') + '"';
      const rows = leads.map((l) => [
        l.id, l.company_name, l.domain, nicheLabel(l.niche), l.province, l.contact_person || '',
        l.primary_contact || '', l.score ?? '', l.lead_class || '', statusLabel(l.status),
        l.estimated_value_vnd || 0, l.follow_up_date || '', l.next_action || '', l.notes || '',
      ].map(q).join(','));
      const csv = '\uFEFF' + [header.map(q).join(','), ...rows].join('\r\n');
      const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
      const a = document.createElement('a');
      a.href = URL.createObjectURL(blob);
      a.download = `thietkevip_leads_${todayIso()}.csv`;
      a.click();
      URL.revokeObjectURL(a.href);
      showToast(`Đã xuất ${leads.length} khách hàng B2B ra file CSV!`, 'ok');
    }

    // --- Founder Session & Password Management ---
    function openChangePasswordModal() {
      $('pw-cur').value = '';
      $('pw-new').value = '';
      $('pw-cfm').value = '';
      $('pw-err').classList.remove('show');
      $('password-modal').classList.add('open');
      $('pw-cur').focus();
    }
    async function submitChangePassword() {
      const cur = $('pw-cur').value;
      const nw = $('pw-new').value;
      const cfm = $('pw-cfm').value;
      const err = $('pw-err');
      if (!cur || nw.length < 10 || !/[A-Za-z]/.test(nw) || !/[0-9]/.test(nw) || nw !== cfm) {
        err.textContent = nw !== cfm
          ? 'Mật khẩu mới và nhập lại chưa khớp.'
          : 'Mật khẩu mới cần tối thiểu 10 ký tự, gồm cả chữ cái và chữ số.';
        err.classList.add('show');
        return;
      }
      err.classList.remove('show');
      const btn = $('btn-submit-pw');
      btn.disabled = true; btn.textContent = '⏳ Đang cập nhật…';
      try {
        const res = await apiPost('/auth/change-password', {
          current_password: cur, new_password: nw, confirm_password: cfm,
        });
        closeModal('password-modal');
        showToast(res.message || 'Đã đổi mật khẩu quản trị thành công!', 'ok');
      } catch (e) {
        err.textContent = e.message;
        err.classList.add('show');
      } finally {
        btn.disabled = false; btn.textContent = '🔑 Cập nhật mật khẩu';
      }
    }
    function logoutSession() {
      openDecisionModal({
        title: '🚪 Đăng xuất tài khoản Giám đốc',
        desc: 'Anh muốn đăng xuất khỏi Trung tâm Điều hành CRM trên thiết bị này?',
        confirmLabel: '🚪 Đăng xuất ngay',
        confirmClass: 'btn-reject',
        showNote: false,
        onConfirm: async () => {
          try { await apiPost('/auth/logout', {}); } catch {}
          window.location.replace('/login?logged_out=1');
        },
      });
    }

    // --- Main Render ---
    function render(d) {
      __lastData = d;
      $('hdr-backend').textContent = `${d.storage_backend} · v${d.version}`;
      if (d.auth_enabled) {
        $('hdr-account-wrap').style.display = 'block';
        $('hdr-auth-user').textContent = `👤 ${d.founder_email || 'Giám đốc'} ▾`;
      }
      $('last-updated').textContent = `Cập nhật ${shortTime(d.generated_at)}`;
      $('link-sheets').href = d.workspace_links.crm_sheets;
      $('link-drive').href = d.workspace_links.drive_root;
      $('link-budgets').href = d.workspace_links.gcp_budgets;
      $('badge-adk').textContent = d.ai_operations.adk_llm_enabled
        ? '✨ Trợ lý AI: Đang bật'
        : 'Trợ lý AI: Đang tắt';
      $('badge-adk').title = d.ai_operations.adk_llm_enabled
        ? `Mô hình đang chạy: ${d.ai_operations.adk_model}`
        : 'Chưa bật khóa API trợ lý AI';

      const demos = d.business.demo_packs || [];
      const leads = d.business.leads || [];
      const projects = d.production.projects || [];
      const maint = d.production.maintenance_checks || [];
      const crs = d.production.change_requests || [];
      const pending = d.ai_operations.pending_approvals || [];

      __demosById = new Map(demos.map((x) => [x.id, x]));
      __leadsById = new Map(leads.map((l) => [l.id, l]));
      __projectsById = new Map(projects.map((p) => [p.id, p]));
      __crsById = new Map(crs.map((c) => [c.id, c]));
      __projectsByDomain = new Map();
      for (const p of [...projects].sort((a, b) => (a.is_simulation === b.is_simulation ? 0 : (a.is_simulation ? 1 : -1)))) {
        const dk = normDomain(p.domain);
        if (dk && !__projectsByDomain.has(dk)) __projectsByDomain.set(dk, p);
      }
      __demosByDomain = new Map();
      for (const x of demos) {
        if (!__demosByDomain.has(x.domain)) __demosByDomain.set(x.domain, []);
        __demosByDomain.get(x.domain).push(x);
      }
      for (const list of __demosByDomain.values()) {
        list.sort((a, b) => (b.version || 1) - (a.version || 1));
      }

      // KPIs
      const today = todayIso();
      const dueLeads = leads.filter((l) => l.follow_up_date && l.follow_up_date <= today && !['won', 'lost', 'disqualified'].includes(l.status)).length;
      $('kpi-pending').textContent = pending.length;
      $('badge-pending').textContent = `${pending.length} đang chờ`;
      $('kpi-leads').textContent = `${leads.length} / ${__demosByDomain.size}`;
      $('kpi-leads-sub').textContent = `${leads.length} khách · ${demos.length} bản mẫu${dueLeads ? ` · ⏰ ${dueLeads} đến hạn` : ''}`;
      $('kpi-projects').textContent = `${d.business.active_projects}`;
      $('kpi-projects-sub').textContent = `Thật: ${d.business.active_projects} (${fmtVnd(d.business.contracted_value_vnd || 0)}) · Mô phỏng: ${d.business.simulation_projects || 0}`;

      const latestByDom = new Map();
      for (const m of maint) {
        const dk = normDomain(m.domain || m.url);
        if (dk && !latestByDom.has(dk)) latestByDom.set(dk, m);
      }
      const uniqueMaint = [...latestByDom.values()];
      const okMaint = uniqueMaint.filter((m) => m.status === 'ok').length;
      const badMaint = uniqueMaint.length - okMaint;
      const minSsl = uniqueMaint.map((m) => m.ssl_days_remaining).filter((x) => typeof x === 'number');
      $('kpi-maint').textContent = `${okMaint}/${uniqueMaint.length}`;
      if (!uniqueMaint.length) {
        $('kpi-maint-sub').textContent = 'Chưa có lượt quét';
      } else if (badMaint > 0) {
        $('kpi-maint-sub').innerHTML = `<span style="color:#b45309;font-weight:700">⚠️ Có sự cố (${badMaint} web cần kiểm tra)</span>${minSsl.length ? ` · SSL: ${Math.min(...minSsl)}n` : ''}`;
      } else {
        $('kpi-maint-sub').textContent = minSsl.length ? `Ổn định · SSL ngắn nhất: ${Math.min(...minSsl)} ngày` : 'Ổn định';
      }

      const openCrs = crs.filter((c) => !['done', 'cancelled', 'rejected'].includes(c.status)).length;
      $('kpi-revenue').textContent = fmtVnd(d.business.revenue_vnd || 0);
      $('kpi-cost-sub').textContent = `Công nợ thật: ${fmtVnd(d.business.outstanding_payments_vnd || 0)} · Nâng cấp mở: ${openCrs}`;

      const decided = d.ai_operations.decided_approvals || [];
      $('compact-decided-count').textContent = decided.length;
      toggleApprovalPanel(__approvalPanelForcedOpen);

      // Approval Inbox (with Demo Version Picker & Non-Tech Labels)
      const demoByApr = new Map(demos.map((x) => [x.approval_id, x]));
      $('approval-list').innerHTML = pending.length ? pending.map((a) => {
        const refHtml = humanizeTargetRef(a.target_ref || '');
        const linkedDemo = demoByApr.get(a.approval_id);
        const domainVersions = (a.action_type === 'send_redesign_demo' && linkedDemo)
          ? (__demosByDomain.get(linkedDemo.domain) || [linkedDemo])
          : [];
        const versionPickerHtml = domainVersions.length
          ? `<div class="version-picker">
              <label for="ver-sel-${esc(a.approval_id)}">📌 Chọn phiên bản phê duyệt (${domainVersions.length} bản):</label>
              <select id="ver-sel-${esc(a.approval_id)}" onchange="onApprovalVersionChange('${esc(a.approval_id)}')">
                ${domainVersions.map((v) => {
                  const metaTags = [
                    v.id === linkedDemo.id ? 'Đang chờ duyệt' : statusLabel(v.status),
                    v.is_google_sites_template ? '🌐 Google Sites mẫu' : (v.design_mode === 'ai_custom' ? '✨ Thiết kế AI' : layoutLabel(v.layout_style)),
                    (v.psi_old != null && v.psi_new != null) ? `Tốc độ ${v.psi_old}→${v.psi_new}` : (v.source_images_count ? `${v.source_images_count} ảnh` : ''),
                  ].filter(Boolean).join(' · ');
                  return `<option value="${esc(v.id)}" ${v.id === linkedDemo.id ? 'selected' : ''}>v${v.version || 1} — ${esc(metaTags)} (${esc(v.id)})</option>`;
                }).join('')}
              </select>
              <a id="ver-prev-${esc(a.approval_id)}" href="${esc(linkedDemo.preview_path || linkedDemo.demo_url || '#')}" target="_blank" rel="noopener">👁 Xem trước v${linkedDemo.version || 1} ↗</a>
            </div>`
          : '';
        const approveBtn = domainVersions.length
          ? `<button class="btn-approve" id="ver-btn-${esc(a.approval_id)}" onclick="approveSelectedDemoVersion('${esc(a.approval_id)}')">✓ Phê duyệt v${linkedDemo.version || 1}</button>`
          : `<button class="btn-approve" onclick="decideApproval('${esc(a.approval_id)}','approved')">✓ Phê duyệt</button>`;
        const redesignBtn = domainVersions.length
          ? `<button class="btn-primary" onclick="redesignSelectedDemoVersion('${esc(a.approval_id)}')">🔄 Thiết kế lại</button>`
          : '';
        return `<div class="approval-card" id="apr-card-${esc(a.approval_id)}">
          <div class="approval-top">
            <div><span class="mono" style="font-weight:700">${esc(a.approval_id)}</span> · <span class="pill pill-warn">${esc(actionLabel(a.action_type))}</span></div>
            <div style="font-size:11.5px;color:var(--muted)">Đề xuất bởi: <strong>${esc(actorLabel(a.requested_by))}</strong> · ${shortTime(a.created_at)}</div>
          </div>
          <div class="approval-impact">${esc(humanizeImpact(a.impact))}</div>
          <div class="approval-meta">Đối tượng: ${refHtml}</div>
          ${versionPickerHtml}
          <div class="approval-controls">
            <input type="text" id="note-${esc(a.approval_id)}" placeholder="Ghi chú quyết định (tùy chọn)..." />
            ${approveBtn}
            ${redesignBtn}
            <button class="btn-reject" onclick="decideApproval('${esc(a.approval_id)}','rejected')">✕ Từ chối</button>
          </div>
        </div>`;
      }).join('') : '<div class="empty">✓ Không có yêu cầu nào đang chờ Giám đốc phê duyệt.</div>';

      $('decided-count').textContent = decided.length;
      $('decided-body').innerHTML = decided.length
        ? decided.map((a) => `<tr><td class="mono">${esc(a.approval_id)}</td><td>${esc(actionLabel(a.action_type))}</td><td>${statusPill(a.status)}</td><td>${esc(actorLabel(a.decided_by || ''))}</td><td>${esc(a.note || '—')}</td><td class="mono nowrap">${shortTime(a.decided_at)}</td></tr>`).join('')
        : '<tr><td colspan="6" class="empty">Chưa có quyết định lịch sử.</td></tr>';

      // Populate CR Project select dropdown
      const sel = $('f-cr-project');
      const prevSel = sel.value;
      sel.innerHTML = projects.length
        ? projects.map((p) => `<option value="${esc(p.id)}">${esc(normDomain(p.domain))} (${esc(p.id)}${p.is_simulation ? ' · MÔ PHỎNG' : ''})</option>`).join('')
        : '<option value="">Chưa có dự án</option>';
      if (prevSel && [...sel.options].some((o) => o.value === prevSel)) sel.value = prevSel;
      updateCRQuotePreview();

      renderFiltered();
      if (__openDrawerProjectId) renderProjectDrawer(__openDrawerProjectId);
    }

    function renderFiltered() {
      if (!__lastData) return;
      const d = __lastData;
      const q = ($('global-search').value || '').trim();
      $('btn-clear-filter').style.display = (q || __scopeFilter !== 'all') ? 'inline-block' : 'none';
      const scopeMatch = (isSim) => __scopeFilter === 'all' || (__scopeFilter === 'sim' ? Boolean(isSim) : !isSim);

      const leads = (d.business.leads || []).filter((l) => scopeMatch(looksLikeSimulation(l.company_name)) && matchesSearch(l.company_name, l.domain, l.primary_contact, l.contact_person, l.province, l.next_action, l.notes));
      const props = (d.business.proposals || []).filter((p) => scopeMatch(looksLikeSimulation(p.company_name)) && matchesSearch(p.company_name, p.domain, p.package_code, p.package_name));
      const projects = (d.production.projects || []).filter((p) => scopeMatch(p.is_simulation) && matchesSearch(p.customer_name, p.domain, p.id, p.package_code));
      const maint = (d.production.maintenance_checks || []).filter((m) => {
        const linked = __projectsById.get(m.linked_project_id || m.project_id) || __projectsByDomain.get(normDomain(m.domain || m.url));
        const isSim = m.is_simulation !== undefined ? Boolean(m.is_simulation) : (linked ? Boolean(linked.is_simulation) : false);
        return scopeMatch(isSim) && matchesSearch(m.url, m.domain, m.project_id, m.status);
      });
      const crs = (d.production.change_requests || []).filter((c) => scopeMatch(c.is_simulation) && matchesSearch(c.id, c.domain, c.request_summary, c.project_id));
      const today = todayIso();

      $('kanban-filter-hint').textContent = (q || __scopeFilter !== 'all')
        ? `Đang lọc: "${q || 'tất cả'}" · Phạm vi: ${__scopeFilter === 'real' ? 'Chỉ dữ liệu thật' : (__scopeFilter === 'sim' ? 'Chỉ mô phỏng' : 'Tất cả')}`
        : 'Mỗi doanh nghiệp được gom gọn thành 1 thẻ có bộ chuyển phiên bản';

      // --- TODAY'S ACTION QUEUE (Prioritized for Solo Founder) ---
      const todayItems = [];
      for (const a of (d.ai_operations.pending_approvals || []).slice(0, 3)) {
        const refDom = (() => {
          const rawRef = String(a.target_ref || '');
          const ref = rawRef.replace(/^(project|demo|proposal|cr|audit):/i, '');
          const prj = __projectsById.get(ref);
          if (prj) return normDomain(prj.domain);
          const dm = __demosById.get(ref);
          if (dm) return normDomain(dm.domain);
          const cr = __crsById.get(ref);
          if (cr) return normDomain(cr.domain);
          const pr = (d.business.proposals || []).find((x) => x.id === ref);
          if (pr) return normDomain(pr.domain);
          return '';
        })();
        todayItems.push({
          cls: 'urgent',
          text: `⚡ Chờ duyệt: ${actionLabel(a.action_type)}${refDom ? ` · ${refDom}` : ''}`,
          btn: `<button class="btn-approve btn-sm" onclick="focusApprovalInbox('${esc(a.approval_id)}')">Duyệt ngay</button>`,
        });
      }
      for (const l of leads) {
        if (l.follow_up_date && l.follow_up_date <= today && !['won', 'lost', 'disqualified'].includes(l.status)) {
          todayItems.push({
            cls: 'urgent',
            text: `📞 Đến hạn chăm sóc: ${l.domain} (${l.follow_up_date})`,
            btn: `<button class="btn-primary btn-sm" onclick="openLeadModal('${esc(l.id)}')">Chăm sóc</button>`,
          });
        }
      }
      for (const p of projects) {
        if (p.stage === 'maintenance' || p.stage === 'closed') continue;
        if (p.latest_qa && p.latest_qa.release_recommendation === 'fail' && !p.qa_passed) {
          todayItems.push({
            cls: 'danger',
            text: `❌ QA cần xử lý: ${normDomain(p.domain)}`,
            btn: `<button class="btn-purple btn-sm" onclick="openQaModal('${esc(p.id)}')">Xem &amp; sửa</button>`,
          });
        } else if (p.qa_passed && p.production_approved) {
          todayItems.push({
            cls: '',
            text: `📦 Sẵn sàng đóng gói & bàn giao: ${normDomain(p.domain)}`,
            btn: `<button class="btn-approve btn-sm" onclick="openProjectDrawer('${esc(p.id)}')">Mở dự án</button>`,
          });
        }
      }
      const tqBox = $('today-queue');
      if (todayItems.length) {
        $('today-queue-cnt').textContent = `${todayItems.length} việc`;
        $('today-queue-list').innerHTML = todayItems.slice(0, 6).map((it) => `
          <div class="today-chip ${it.cls}"><span>${esc(it.text)}</span>${it.btn}</div>
        `).join('');
        tqBox.classList.add('show');
      } else {
        tqBox.classList.remove('show');
      }

      // --- KANBAN COL 1: Grouped Domain Demo Cards + Actionable Lead Cards ---
      const demoGroups = [];
      for (const [domain, versions] of __demosByDomain.entries()) {
        const approvedVer = versions.find((v) => v.status === 'approved_to_send');
        const defaultVer = approvedVer || versions[0];
        const chosenId = __selectedCardVer[domain];
        const x = versions.find((v) => v.id === chosenId) || defaultVer;
        const linkedLead = [...__leadsById.values()].find((l) => normDomain(l.domain) === normDomain(domain));
        const isSimDemo = looksLikeSimulation(x.company_name) || (linkedLead && looksLikeSimulation(linkedLead.company_name));
        if (!scopeMatch(isSimDemo)) continue;
        if (!matchesSearch(domain, x.company_name, x.id, x.revision_feedback, x.model_used)) continue;
        demoGroups.push({ domain, versions, x });
      }

      const groupedDemoCards = demoGroups.map(({ domain, versions, x }) => {
        const isApproved = x.status === 'approved_to_send';
        const anyFirebase = x.demo_url || (versions.find((v) => v.demo_url) || {}).demo_url || '';
        const anyDoc = x.report_doc_url || (versions.find((v) => v.report_doc_url) || {}).report_doc_url || '';
        const psiBadge = (x.psi_old != null && x.psi_new != null)
          ? `<span class="pill pill-ok">Tốc độ ${x.psi_old}→${x.psi_new}</span>`
          : `<span class="pill pill-info">${versions.length} bản</span>`;
        const aiBadge = x.design_mode === 'ai_custom'
          ? `<span class="pill pill-purple">✨ Thiết kế AI</span>`
          : (x.model_used === 'deterministic_fallback' ? '<span class="pill pill-danger">⚠ Dự phòng</span>' : '');
        const gsBadge = x.is_google_sites_template ? '<span class="pill pill-ok">🌐 Google Sites mẫu</span>' : '';
        const imgBadge = x.source_images_count ? `<span class="pill pill-muted">🖼 ${x.source_images_count} ảnh thật</span>` : '';
        const chosenBadge = isApproved ? '<span class="pill pill-ok">★ Bản chính thức</span>' : '';
        const cwv = (x.lcp_old != null && x.lcp_new != null)
          ? `<div class="kcard-meta">Mở trang ${x.lcp_old}s→${x.lcp_new}s · Độ ổn định ${x.cls_old ?? '—'}→${x.cls_new ?? '—'} · xử lý ${x.resolved_count || 0} lỗi</div>`
          : (x.revision_feedback
              ? `<div class="kcard-meta clamp-2" title="${esc(x.revision_feedback)}">Góp ý v${x.version}: ${esc(x.revision_feedback)}</div>`
              : '');
        const verSwitcher = versions.length > 1
          ? `<div class="card-ver-bar">
               <span style="font-size:11px;font-weight:700;color:var(--muted)">Phiên bản:</span>
               <select onchange="onCardVersionChange('${esc(domain)}', this.value)">
                 ${versions.map((v) => {
                   const flag = v.status === 'approved_to_send' ? '★ Đã duyệt' : (v.status === 'awaiting_founder_approval' ? 'Chờ duyệt' : statusLabel(v.status));
                   const tag = v.is_google_sites_template ? 'Google Sites' : (v.design_mode === 'ai_custom' ? 'AI HTML' : layoutLabel(v.layout_style));
                   return `<option value="${esc(v.id)}" ${v.id === x.id ? 'selected' : ''}>v${v.version || 1} · ${esc(flag)} · ${esc(tag)}</option>`;
                 }).join('')}
               </select>
             </div>`
          : '';
        const directApproveBtn = isApproved
          ? ''
          : `<button class="btn-approve btn-sm" onclick="approveDemoVersionDirect('${esc(x.id)}')">✓ Chọn duyệt v${x.version || 1}</button>`;
        return `<div class="kcard" style="border-left:3.5px solid ${isApproved ? 'var(--c3)' : 'var(--c1)'}">
          <div class="kcard-title"><span>🎨 ${esc(x.company_name || domain)} <small style="color:var(--muted)">v${x.version || 1}</small></span>${psiBadge}</div>
          <div class="kcard-meta">${esc(domain)} · ${esc(layoutLabel(x.layout_style))} · Hết hạn ${esc((x.expires_at || '').slice(0, 10))}</div>
          ${verSwitcher}
          ${cwv}
          <div style="margin-top:5px;display:flex;gap:4px;flex-wrap:wrap">${statusPill(x.status)}${chosenBadge}${gsBadge}${aiBadge}${imgBadge}</div>
          <div class="kcard-links">
            ${directApproveBtn}
            <button class="btn-purple btn-sm" onclick="openImplFormModal('${esc(x.id)}')">🚀 Triển khai GĐ2</button>
            ${x.preview_path ? `<a href="${esc(x.preview_path)}" target="_blank" rel="noopener">👁 Xem trước v${x.version || 1} ↗</a>` : ''}
            ${x.preview_path ? `<button class="btn-subtle btn-sm" onclick="copyGoogleSitesHtml('${esc(x.preview_path)}','v${x.version || 1}')">📋 Copy HTML</button>` : ''}
            <button class="btn-subtle btn-sm" onclick="openOutreachModal('${esc(x.id)}')">✉️ Mẫu Email</button>
            <button class="btn-subtle btn-sm" onclick="openRedesignModal('${esc(x.id)}','${esc(x.company_name || domain)} · v${x.version || 1}','${esc(x.layout_style || 'b2b_classic')}','${esc(x.color_override || '')}')">🔄 Thiết kế lại</button>
            ${anyFirebase ? `<a href="${esc(anyFirebase)}" target="_blank" rel="noopener">🔥 Firebase ↗</a>` : ''}
            ${anyDoc ? `<a href="${esc(anyDoc)}" target="_blank" rel="noopener">📄 Báo cáo Doc ↗</a>` : ''}
          </div>
        </div>`;
      });

      const leadCards = leads.map((l) => {
        const hasDemo = __demosByDomain.has(l.domain);
        const isDue = l.follow_up_date && l.follow_up_date <= today && !['won', 'lost', 'disqualified'].includes(l.status);
        const contactLine = [l.contact_person, l.primary_contact].filter(Boolean).join(' · ');
        return `<div class="kcard">
          <div class="kcard-title"><span>${esc(l.domain)}</span><span class="pill pill-muted">${l.score ?? '—'}đ · ${esc(l.lead_class || '—')}</span></div>
          <div class="kcard-meta" style="color:var(--text);font-weight:600">${esc(l.company_name)}</div>
          <div class="kcard-meta">${contactLine ? '📞 ' + esc(contactLine) : '⚠ Chưa cập nhật SĐT / Email'}</div>
          ${l.follow_up_date ? `<div class="kcard-meta">${isDue ? '<span class="pill pill-danger">⏰ Đến hạn chăm sóc: ' + esc(l.follow_up_date) + '</span>' : '📅 Hẹn chăm sóc: ' + esc(l.follow_up_date)}</div>` : ''}
          <div style="margin-top:4px;display:flex;gap:4px;flex-wrap:wrap">${statusPill(l.status)} <span class="pill pill-muted">${esc(nicheLabel(l.niche))}</span>${l.estimated_value_vnd ? `<span class="pill pill-info">${fmtVnd(l.estimated_value_vnd)}</span>` : ''}</div>
          <div class="kcard-links">
            <button class="btn-subtle btn-sm" onclick="openLeadModal('${esc(l.id)}')">✏️ Chăm sóc</button>
            ${!hasDemo ? `<button class="btn-primary btn-sm" onclick="buildDemoFromLead('${esc(l.id)}')">✨ Tạo Demo AI</button>` : ''}
            <button class="btn-subtle btn-sm" onclick="openOnboardModal('${esc(l.company_name)}','${esc(l.domain)}','','RDS-1',${Number(l.estimated_value_vnd || 15000000)})">🚀 Chốt HĐ GĐ2</button>
          </div>
        </div>`;
      });

      $('cnt-s1').textContent = demoGroups.length + leads.length;
      $('mcnt-s1').textContent = demoGroups.length + leads.length;
      const s1Blocks = [];
      if (groupedDemoCards.length) {
        s1Blocks.push(`<div class="section-divider"><span>Bản Demo thiết kế (${groupedDemoCards.length} doanh nghiệp)</span></div>`, ...groupedDemoCards);
      }
      if (leadCards.length) {
        s1Blocks.push(`<div class="section-divider"><span>Khách hàng tiềm năng (${leadCards.length})</span></div>`, ...leadCards);
      }
      $('col-s1-cards').innerHTML = s1Blocks.join('') || '<div class="empty">Không có Demo hoặc Lead phù hợp bộ lọc.</div>';

      // --- KANBAN COL 2: Stage 2 (Clean Single-CTA Cards + Slide-Over 7-Step Drawer) ---
      $('cnt-s2').textContent = projects.length;
      $('mcnt-s2').textContent = projects.length;
      $('col-s2-cards').innerHTML = projects.length ? projects.map((p) => {
        const pct = p.milestones_total ? Math.round((p.milestones_done / p.milestones_total) * 100) : 0;
        const simTag = p.is_simulation ? '<span class="pill pill-purple">MÔ PHỎNG</span>' : '<span class="pill pill-ok">THỰC TẾ</span>';
        const isCustom = p.implementation_type === 'custom_web';
        const implTag = isCustom
          ? '<span class="pill pill-info">⚡ Tự phát triển</span>'
          : '<span class="pill pill-muted">🧩 WordPress</span>';
        const lqa = p.latest_qa || null;
        let nextActionBtn = '';
        let secondaryBtn = '';
        if (p.stage !== 'maintenance' && p.stage !== 'closed') {
          if (!p.brief_approved) nextActionBtn = `<button class="btn-purple btn-sm" onclick="advanceProjectStage('${esc(p.id)}','brief')">✓ Duyệt Bước 1</button>`;
          else if (p.stage === 'ux') nextActionBtn = `<button class="btn-purple btn-sm" onclick="advanceProjectStage('${esc(p.id)}','uxui')">🎨 Lập giao diện</button>`;
          else if (!p.design_frozen) nextActionBtn = `<button class="btn-purple btn-sm" onclick="advanceProjectStage('${esc(p.id)}','freeze')">🔒 Chốt thiết kế</button>`;
          else if (!p.staging_ready) nextActionBtn = `<button class="btn-purple btn-sm" onclick="advanceProjectStage('${esc(p.id)}','staging')">🏗 ${isCustom ? 'Dựng chạy thử' : 'Gắn chạy thử'}</button>`;
          else if (!p.qa_passed) {
            const qaBtnText = (lqa && lqa.release_recommendation === 'fail') ? '🧪 Kiểm duyệt lại' : '🧪 Kiểm duyệt sống';
            nextActionBtn = `<button class="btn-purple btn-sm" onclick="advanceProjectStage('${esc(p.id)}','qa')">${qaBtnText}</button>`;
            secondaryBtn = `<button class="btn-subtle btn-sm" onclick="openStagingModal('${esc(p.id)}')">🔧 Đổi link</button>`;
          }
          else if (!p.production_approved) nextActionBtn = `<button class="btn-subtle btn-sm" style="border-color:#f59e0b;background:#fffbeb;color:#b45309" onclick="focusApprovalInbox('${esc(p.prod_deploy_approval_id || '')}')">⏳ Chờ duyệt xuất bản ↑</button>`;
          else nextActionBtn = `<button class="btn-approve btn-sm" onclick="advanceProjectStage('${esc(p.id)}','handover')">🚀 Bàn giao & Vào GĐ3</button>`;
        }
        let qaBoxHtml = '';
        if (lqa) {
          if (lqa.release_recommendation === 'fail') {
            const blockers = (lqa.defects || []).filter((d) => d.severity === 'critical' || d.severity === 'high');
            const firstErr = blockers.length ? blockers[0].title : 'Bản chạy thử chưa đạt tiêu chuẩn kiểm duyệt';
            const moreTxt = blockers.length > 1 ? ` (+${blockers.length - 1} lỗi khác)` : '';
            qaBoxHtml = `<div class="qa-card-box fail"><strong>❌ Kiểm duyệt KHÔNG ĐẠT:</strong> ${esc(firstErr)}${esc(moreTxt)}</div>`;
          } else if (lqa.release_recommendation === 'pass') {
            const sum = lqa.probe_summary || {};
            const modeTxt = lqa.probe_mode === 'skipped_simulation'
              ? 'Mô phỏng · bỏ qua quét mạng'
              : (lqa.probe_mode === 'crm_internal_html'
                  ? `Quét sống CRM · HTTP 200`
                  : `Quét sống HTTP ${sum.http_status || 200} · ${sum.latency_ms ?? '—'} ms`);
            qaBoxHtml = `<div class="qa-card-box ok"><strong>✓ Kiểm duyệt ĐẠT:</strong> ${esc(modeTxt)}</div>`;
          }
        }
        const totalPay = (p.paid_vnd || 0) + (p.outstanding_vnd || 0);
        const payMeta = totalPay > 0
          ? `💰 Đã thu <strong>${fmtVnd(p.paid_vnd || 0)}</strong> / ${fmtVnd(totalPay)}`
          : `${esc(p.package_code)} (${fmtVnd(p.price_vnd)})`;
        return `<div class="kcard" style="border-left:3.5px solid var(--c2)">
          <div class="kcard-title">
            <a href="javascript:void(0)" onclick="openProjectDrawer('${esc(p.id)}')" style="color:var(--navy);text-decoration:none">${esc(normDomain(p.domain))}</a>
            <span style="display:flex;gap:4px;align-items:center">${implTag}${simTag}</span>
          </div>
          <div class="kcard-meta">${esc(p.customer_name.replace(/^\[SIMULATION\]\s*/i, ''))}</div>
          <div class="prog"><span style="width:${pct}%"></span></div>
          <div class="kcard-meta" style="display:flex;justify-content:space-between;gap:6px;flex-wrap:wrap">
            <span><strong>${p.milestones_done}/${p.milestones_total} mốc</strong> (${pct}%) · ${statusPill(p.stage)}</span>
            <span>${payMeta}</span>
          </div>
          ${qaBoxHtml}
          <div class="kcard-links">
            ${nextActionBtn}
            ${secondaryBtn}
            <button class="btn-subtle btn-sm" onclick="openProjectDrawer('${esc(p.id)}')">📋 Chi tiết & Thu tiền</button>
          </div>
        </div>`;
      }).join('') : '<div class="empty">Không có dự án phù hợp bộ lọc.</div>';

      // --- KANBAN COL 3: Stage 3 (Maintenance — Deduplicated by Canonical Domain & Project-Linked) ---
      const latestByDomCol = new Map();
      for (const m of maint) {
        const dk = normDomain(m.domain || m.url);
        if (dk && !latestByDomCol.has(dk)) latestByDomCol.set(dk, m);
      }
      const uniqueMaint = [...latestByDomCol.values()];
      $('cnt-s3').textContent = uniqueMaint.length;
      $('mcnt-s3').textContent = uniqueMaint.length;
      $('col-s3-cards').innerHTML = uniqueMaint.length ? uniqueMaint.map((m) => {
        const cleanDom = normDomain(m.domain || m.url);
        const cleanUrl = `https://${cleanDom}`;
        const linkedProj = __projectsById.get(m.linked_project_id || m.project_id) || __projectsByDomain.get(cleanDom);
        const probeProjId = linkedProj ? linkedProj.id : (m.project_id || 'INTERNAL-TKV');
        const isPending = m.status === 'pending' && m.http_status == null;
        return `<div class="kcard" style="border-left:3.5px solid var(--c3)">
          <div class="kcard-title"><span>${esc(cleanDom)}</span>${isPending ? '<span class="pill pill-muted">Chưa quét</span>' : statusPill(m.status)}</div>
          ${isPending
            ? '<div class="kcard-meta">Mới bàn giao — bấm "Quét ngay" để kiểm tra tốc độ, chứng chỉ bảo mật & biểu mẫu liên hệ.</div>'
            : `<div class="kcard-meta">HTTP <strong>${m.http_status ?? 'LỖI'}</strong> · ${m.latency_ms ?? '—'} ms · Biểu mẫu ${m.form_ok ? '✓' : '✕'}</div>
               <div class="kcard-meta">Bảo mật SSL còn: <strong>${m.ssl_days_remaining != null ? m.ssl_days_remaining + ' ngày' : '—'}</strong> · ${shortTime(m.checked_at)}</div>`}
          <div class="kcard-links">
            <button class="btn-approve btn-sm" onclick="runMaintCheck('${esc(probeProjId)}','${esc(cleanUrl)}')">🔍 Quét ngay</button>
            ${linkedProj ? `<button class="btn-subtle btn-sm" onclick="openProjectDrawer('${esc(linkedProj.id)}')">🔑 Quản trị &amp; Hồ sơ</button>` : ''}
            ${linkedProj ? `<button class="btn-subtle btn-sm" onclick="openCRFormFor('${esc(linkedProj.id)}')">+ Yêu cầu GĐ4</button>` : ''}
          </div>
        </div>`;
      }).join('') : '<div class="empty">Chưa có website giám sát phù hợp.</div>';

      // --- KANBAN COL 4: Stage 4 (Change Requests Loop) ---
      $('cnt-s4').textContent = crs.length;
      $('mcnt-s4').textContent = crs.length;
      $('col-s4-cards').innerHTML = crs.length ? crs.map((c) => {
        let actionBtn = '';
        if (c.status === 'approved') actionBtn = `<button class="btn-primary btn-sm" onclick="startCR('${esc(c.id)}')">▶ Bắt đầu triển khai</button>`;
        else if (c.status === 'in_progress') actionBtn = `<button class="btn-approve btn-sm" onclick="completeCR('${esc(c.id)}')">✓ Kiểm duyệt đạt & Về GĐ3</button>`;
        const simTag = c.is_simulation ? '<span class="pill pill-purple">MÔ PHỎNG</span>' : '<span class="pill pill-ok">THỰC TẾ</span>';
        const stageNote = c.status === 'in_progress' && c.staging_note
          ? `<div class="kcard-meta" style="color:var(--c1)">🏗 ${esc(c.staging_note)}</div>`
          : '';
        return `<div class="kcard" style="border-left:3.5px solid var(--c4)">
          <div class="kcard-title"><span class="mono">${esc(c.id)}</span>${simTag}</div>
          <div style="font-weight:600;font-size:12.5px;margin:3px 0">${esc(c.request_summary)}</div>
          <div class="kcard-meta">${esc(normDomain(c.domain))} · ${esc(categoryLabel(c.category))} · ${c.est_hours} giờ · <strong>${fmtVnd(c.quote_vnd)}</strong></div>
          ${stageNote}
          <div style="margin-top:4px;display:flex;gap:4px;flex-wrap:wrap">${statusPill(c.status)}${c.returned_to_stage3 ? '<span class="pill pill-ok">↩ Đã quay về GĐ3 Bảo trì</span>' : ''}</div>
          ${actionBtn ? `<div class="kcard-links">${actionBtn}</div>` : ''}
        </div>`;
      }).join('') : '<div class="empty">Không có yêu cầu nâng cấp phù hợp.</div>';

      // --- TAB 1: Leads Table ---
      $('badge-leads').textContent = leads.length;
      $('leads-body').innerHTML = leads.length ? leads.map((l) => {
        const hasDemo = __demosByDomain.has(l.domain);
        const isDue = l.follow_up_date && l.follow_up_date <= today && !['won', 'lost', 'disqualified'].includes(l.status);
        const contactHtml = [
          l.contact_person ? `<div><strong>${esc(l.contact_person)}</strong></div>` : '',
          l.primary_contact ? `<div class="mono">${esc(l.primary_contact)}</div>` : '<span style="color:var(--warn);font-size:11.5px">Chưa cập nhật</span>',
        ].join('');
        const followHtml = l.follow_up_date
          ? `<div style="margin-bottom:3px">${isDue ? `<span class="pill pill-danger">⏰ Đến hạn ${esc(l.follow_up_date)}</span>` : `<span class="pill pill-info">📅 ${esc(l.follow_up_date)}</span>`}</div>`
          : '';
        return `<tr>
          <td><strong>${esc(l.company_name)}</strong><br><a href="https://${esc(l.domain)}" target="_blank" rel="noopener" class="mono">${esc(l.domain)}</a></td>
          <td><span class="pill pill-muted">${esc(nicheLabel(l.niche))}</span><div class="kcard-meta">${esc(l.province)}</div></td>
          <td>${contactHtml}</td>
          <td class="num"><strong>${l.score ?? '—'}</strong><br>${statusPill(l.lead_class || '—')}</td>
          <td>${statusPill(l.status)}${l.estimated_value_vnd ? `<div class="kcard-meta">${fmtVnd(l.estimated_value_vnd)}</div>` : ''}</td>
          <td>${followHtml}<div>${esc(l.next_action)}</div></td>
          <td class="nowrap">
            <button class="btn-subtle btn-sm" onclick="openLeadModal('${esc(l.id)}')">✏️ Chăm sóc</button>
            ${!hasDemo ? `<button class="btn-primary btn-sm" onclick="buildDemoFromLead('${esc(l.id)}')">✨ Tạo Demo</button>` : ''}
          </td>
        </tr>`;
      }).join('') : '<tr><td colspan="7" class="empty">Không tìm thấy khách hàng phù hợp.</td></tr>';

      // --- TAB 2: Audits & Proposals ---
      const audits = (d.production.audits || []).filter((a) => matchesSearch(a.url, a.audit_id, a.status));
      $('badge-audits').textContent = audits.length + props.length;
      $('proposals-body').innerHTML = props.length ? props.map((p) => `<tr>
        <td><strong>${esc(p.company_name)}</strong><div class="mono">${esc(p.domain)}</div></td>
        <td class="nowrap"><span class="pill pill-info">${esc(p.package_code)}</span></td>
        <td class="num"><strong>${fmtVnd(p.total_vnd)}</strong></td>
        <td>${statusPill(p.status)}</td>
        <td class="nowrap">
          ${p.doc_url ? `<a href="${esc(p.doc_url)}" target="_blank" rel="noopener" style="margin-right:6px">Tài liệu ↗</a>` : ''}
          ${p.status === 'approved' ? `<button class="btn-purple btn-sm" onclick="openOnboardModal('${esc(p.company_name)}','${esc(p.domain)}','${esc(p.id)}','${esc(p.package_code)}',${Number(p.total_vnd || 15000000)})">🚀 Tạo dự án GĐ2</button>` : ''}
        </td>
      </tr>`).join('') : '<tr><td colspan="5" class="empty">Chưa có báo giá đề xuất.</td></tr>';

      $('audits-body').innerHTML = audits.length ? audits.map((a) => {
        const s = a.psi_scores;
        const psi = s ? `Tốc độ:${s.performance ?? '—'} · Dễ dùng:${s.accessibility ?? '—'} · Google:${s.seo ?? '—'}` : esc(a.psi_metrics || 'Chưa đo tốc độ Google');
        let act = '';
        if (a.status !== 'approved') act = `<button class="btn-primary btn-sm" onclick="approveAudit('${esc(a.audit_id)}')">Duyệt phân tích</button>`;
        else act = `<button class="btn-subtle btn-sm" onclick="generateProposal('${esc(a.audit_id)}')">Tạo đề xuất báo giá</button>`;
        return `<tr>
          <td><a href="${esc(a.url)}" target="_blank" rel="noopener" class="mono">${esc(a.url)}</a></td>
          <td class="mono nowrap">${psi}</td>
          <td>${statusPill(a.status)}</td>
          <td class="nowrap">${act}</td>
        </tr>`;
      }).join('') : '<tr><td colspan="4" class="empty">Chưa có báo cáo kiểm toán.</td></tr>';

      // --- TAB 3: AI Agents & Tasks (with Hide Cancelled filter & Humanized Roles) ---
      const agents = d.ai_operations.agents_registered || [];
      $('agents-summary').innerHTML = agents.map((ag) => `<span class="pill pill-info" style="margin-right:6px" title="${esc(ag.id)}">${esc(actorLabel(ag.id))}</span>`).join('');
      const allTasks = d.ai_operations.tasks || [];
      const cancelledCnt = allTasks.filter((t) => t.status === 'cancelled').length;
      $('lbl-hide-cancelled').textContent = `Ẩn công việc đã hủy (${cancelledCnt})`;
      const hideCancelled = $('chk-hide-cancelled').checked;
      const visibleTasks = allTasks.filter((t) => (!hideCancelled || t.status !== 'cancelled') && matchesSearch(t.task_id, t.to_agent, actorLabel(t.to_agent), t.task_type, t.approval_id, t.status));
      $('badge-tasks').textContent = `${visibleTasks.length}/${allTasks.length}`;
      $('tasks-body').innerHTML = visibleTasks.length ? visibleTasks.map((t) => `<tr>
        <td class="mono nowrap">${esc(t.task_id)}</td>
        <td class="nowrap"><span class="pill pill-info" title="${esc(t.to_agent)}">${esc(actorLabel(t.to_agent))}</span></td>
        <td>${esc(actionLabel(t.task_type))}</td>
        <td>${statusPill(t.status)}</td>
        <td class="mono nowrap">${esc(t.approval_id || '—')}</td>
      </tr>`).join('') : '<tr><td colspan="5" class="empty">Không có công việc đang hoạt động (bỏ chọn "Ẩn công việc đã hủy" để xem lịch sử).</td></tr>';

      // --- TAB 4: System Events (Localized + Filtered) ---
      const evFilter = $('event-filter').value;
      const events = (d.ai_operations.recent_events || []).filter((e) => {
        const typ = String(e.type || '');
        const groupOk = evFilter === 'all'
          || (evFilter === 'demo' && typ.startsWith('demo.'))
          || (evFilter === 'approval' && typ.startsWith('approval.'))
          || (evFilter === 'lead' && typ.startsWith('lead.'))
          || (evFilter === 'project' && (typ.startsWith('project.') || typ.startsWith('maintenance.') || typ.startsWith('cr.') || typ.startsWith('stage4.')));
        return groupOk && matchesSearch(typ, eventLabel(typ), e.actor, actorLabel(e.actor), e.details, e.target_ref);
      });
      $('events-body').innerHTML = events.length ? events.map((e) => `<tr>
        <td class="mono nowrap">${shortTime(e.timestamp)}</td>
        <td class="nowrap"><strong>${esc(eventLabel(e.type))}</strong></td>
        <td class="nowrap"><span class="pill pill-muted" title="${esc(e.actor || '')}">${esc(actorLabel(e.actor || ''))}</span></td>
        <td>${esc(e.details || e.target_ref || '—')}</td>
      </tr>`).join('') : '<tr><td colspan="4" class="empty">Không có hoạt động phù hợp bộ lọc.</td></tr>';
    }

    function switchTab(id, btn) {
      document.querySelectorAll('.tab-pane').forEach((el) => el.classList.remove('active'));
      document.querySelectorAll('.tab-btn').forEach((el) => el.classList.remove('active'));
      $(id).classList.add('active'); btn.classList.add('active');
    }

    async function loadDashboard() {
      const btn = $('btn-refresh'); btn.disabled = true; btn.textContent = 'Đang tải…';
      try {
        const res = await fetch('/dashboard/full', { cache: 'no-store' });
        if (res.status === 401) {
          window.location.replace('/login?expired=1');
          return;
        }
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        render(await res.json());
        $('hdr-status').textContent = '● TRỰC TUYẾN'; $('hdr-status').className = 'pill pill-live';
      } catch (err) {
        $('hdr-status').textContent = '● MẤT KẾT NỐI'; $('hdr-status').className = 'pill pill-danger';
        showToast(`Không tải được dữ liệu: ${err.message}`, 'error');
      } finally { btn.disabled = false; btn.textContent = '↻ Làm mới'; }
    }
    $('btn-refresh').addEventListener('click', loadDashboard);
    loadDashboard();
