// =====================
// KIOSK SHARED STATE
// =====================
window.kioskState = {
  statusMeta: [],
  statusList: [],
  statusRank: {},
  currentRouteFilter: "__all__",
  currentMobileStatusFilter: "__all__",
  lastCards: [],
};

(() => {
  let historyIds=[], customerHistoryOpen=false, orderModalRequest=0;
  function setupCardHistory(){
    const parent=$('#orderModal'),modal=$('#customerHistoryModal'),button=$('#customerHistoryOpen');
    if(!parent||!modal||!button||!window.BoardCardHistory)return;
    document.body.appendChild(parent);document.body.appendChild(modal);
    parent.addEventListener('hidden.bs.modal',()=>{if(!customerHistoryOpen){orderModalRequest++;historyIds=[];button.hidden=true;}});
    const viewer=window.BoardCardHistory.create({prefix:'customerHistory',url:()=>'/kiosk/api/order-history?ids='+historyIds.join(',')});
    button.onclick=()=>{
      if(!historyIds.length||customerHistoryOpen||parent.querySelector('[data-detail-order-status]:disabled'))return;
      customerHistoryOpen=true;
      parent.addEventListener('hidden.bs.modal',()=>window.bootstrap.Modal.getOrCreateInstance(modal).show(),{once:true});
      window.bootstrap.Modal.getOrCreateInstance(parent).hide();
    };
    modal.addEventListener('show.bs.modal',()=>document.body.classList.add('board-history-open'));
    modal.addEventListener('shown.bs.modal',()=>viewer.shown());
    modal.addEventListener('hidden.bs.modal',()=>{viewer.hidden();document.body.classList.remove('board-history-open');customerHistoryOpen=false;window.bootstrap.Modal.getOrCreateInstance(parent).show();});
  }
  const API_ALL = "/kiosk/api/board/all?only_active=1&show_closed_today=1";
  const API_ORDER = (id) => `/kiosk/api/order/${id}`;
  const API_ORDER_DELIVERY = (id) => `/kiosk/api/order/${id}/delivery`;
  const API_ORDER_DELETE = (id) => `/kiosk/api/order/${id}`;
  const API_REPARSE_DELIVERIES = "/kiosk/api/orders/reparse-deliveries";
  const API_DELIVERY_SCHEDULE = "/kiosk/api/delivery-schedule";
  const API_DELIVERY_ROUTES = "/kiosk/api/delivery-routes";
  const API_STATUSES = "/kiosk/api/statuses";
  const API_CUSTOMERS = "/route-orders/api/customers";
  const API_ORDER_CUSTOMER = (id) => `/route-orders/api/orders/${id}/customer`;
  const API_MANUAL_ORDER_DESTINATIONS = "/route-orders/api/manual-order-destinations";
  const API_MANUAL_ORDERS = "/route-orders/api/manual-orders";

  let refreshTimer = null;
  let statusesLoaded = false;
  let deliveryScheduleState = { routes: [], rules: [], weekdays: [], frequencies: [] };
  let activeCardDropdown = null;
  let lastRenderedCardsSignature = null;
  let pendingCardRender = false;
  let customerSearchTimer = null;
  let customerSearchRequest = 0;
  let newOrderCustomerSearchTimer = null;
  let newOrderCustomerRequest = 0;

  // Drag context (single dragged card at a time)
  let dragCtx = {
    el: null,
    fromColBody: null,
    fromStatus: null,
    payload: null, // { orderIds:[], fromStatus:"..." }
    isDragging: false,
  };

  function $(sel) {
    return document.querySelector(sel);
  }
  function $all(sel) {
    return Array.from(document.querySelectorAll(sel));
  }

  function escapeHtml(s) {
    return String(s)
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', '&quot;')
      .replaceAll("'", "&#39;");
  }

  function setNowText() {
    const el = $("#ui-now");
    if (!el) return;
    const d = new Date();
    const pad = (n) => String(n).padStart(2, "0");
    el.textContent = `${pad(d.getDate())}/${pad(d.getMonth() + 1)}/${d.getFullYear()} ${pad(
      d.getHours()
    )}:${pad(d.getMinutes())}`;
  }

  function getPrevNextStatus(code) {
    const meta = kioskState.statusMeta || [];
    const idx = meta.findIndex((s) => String(s.code) === String(code));
    const prev = idx > 0 ? meta[idx - 1] : null;
    const next = idx >= 0 && idx < meta.length - 1 ? meta[idx + 1] : null;
    return { prev, next, idx };
  }

  function renderColumnsFromStatuses() {
    const wrap = document.querySelector(".kiosk-cols");
    if (!wrap) return;

    wrap.innerHTML = "";

    kioskState.statusMeta.forEach((st) => {
      const col = document.createElement("div");
      col.className = "kiosk-col";
      col.dataset.status = st.code;

      col.innerHTML = `
        <div class="kiosk-col__head">
          <div class="kiosk-col__title">${escapeHtml(st.label || st.code)}</div>
          <div class="kiosk-col__count"><span data-count>0</span></div>
        </div>
        <div class="kiosk-col__body" aria-label="drop-zone-${escapeHtml(st.code)}">
          <div class="kiosk-empty">Nessun ordine</div>
        </div>
      `;

      wrap.appendChild(col);
    });

    enableDnDForColumns();
    ensureMobileStatusTabs();
    applyMobileStatusFilter();
  }

  function ensureMobileStatusTabs() {
    const board = document.querySelector(".kiosk-board");
    if (!board) return null;

    let host = document.querySelector(".kiosk-status-tabs");
    if (!host) {
      host = document.createElement("div");
      host.className = "kiosk-status-tabs";
      host.setAttribute("role", "tablist");
      host.setAttribute("aria-label", "Filtro stato ordini");
      board.parentElement.insertBefore(host, board);

      host.addEventListener("click", (ev) => {
        const btn = ev.target.closest("[data-mobile-status-filter]");
        if (!btn) return;
        kioskState.currentMobileStatusFilter = btn.getAttribute("data-mobile-status-filter") || "__all__";
        syncMobileStatusTabs();
        applyMobileStatusFilter();
      });
    }

    const statuses = Array.isArray(kioskState.statusMeta) ? kioskState.statusMeta : [];
    const buttons = [
      `<button class="kiosk-status-tab" type="button" data-mobile-status-filter="__all__">Tutti <span data-mobile-status-count="__all__">0</span></button>`,
      ...statuses.map((st) => {
        const code = escapeHtml(st.code || "");
        const label = escapeHtml(st.label || st.code || "");
        return `<button class="kiosk-status-tab" type="button" data-mobile-status-filter="${code}">${label} <span data-mobile-status-count="${code}">0</span></button>`;
      }),
    ];
    host.innerHTML = buttons.join("");
    return host;
  }

  function syncMobileStatusTabs() {
    const host = ensureMobileStatusTabs();
    if (!host) return;

    let total = 0;
    document.querySelectorAll(".kiosk-col").forEach((col) => {
      const status = col.dataset.status || "";
      const count = Number(col.querySelector("[data-count]")?.textContent || 0);
      total += count;
      const badge = Array.from(host.querySelectorAll("[data-mobile-status-count]")).find(
        (el) => el.getAttribute("data-mobile-status-count") === status
      );
      if (badge) badge.textContent = String(count);
    });

    const totalBadge = host.querySelector('[data-mobile-status-count="__all__"]');
    if (totalBadge) totalBadge.textContent = String(total);

    host.querySelectorAll("[data-mobile-status-filter]").forEach((btn) => {
      const isActive = btn.getAttribute("data-mobile-status-filter") === kioskState.currentMobileStatusFilter;
      btn.classList.toggle("active", isActive);
      btn.setAttribute("aria-selected", isActive ? "true" : "false");
    });
  }

  function applyMobileStatusFilter() {
    const active = kioskState.currentMobileStatusFilter || "__all__";
    const cols = document.querySelectorAll(".kiosk-col");
    const hasActive = active === "__all__" || Array.from(cols).some((col) => col.dataset.status === active);
    const effective = hasActive ? active : "__all__";
    if (effective !== active) kioskState.currentMobileStatusFilter = effective;

    cols.forEach((col) => {
      const hidden = effective !== "__all__" && col.dataset.status !== effective;
      col.classList.toggle("is-mobile-status-hidden", hidden);
    });
    syncMobileStatusTabs();
  }

  async function loadStatuses() {
    try {
      const res = await fetch(API_STATUSES, { cache: "no-store" });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);

      const data = await res.json();
      const meta = Array.isArray(data) ? data : [];

      meta.sort((a, b) => (a.order_index ?? 1e9) - (b.order_index ?? 1e9));
      if (statusesLoaded && JSON.stringify(meta) === JSON.stringify(kioskState.statusMeta)) return;
      statusesLoaded = true;
      closeActiveCardDropdown();
      lastRenderedCardsSignature = null;

      kioskState.statusMeta = meta;
      kioskState.statusList = meta.map((s) => s.code);
      kioskState.statusRank = {};
      meta.forEach((s, i) => {
        kioskState.statusRank[s.code] = i;
      });

      renderColumnsFromStatuses();
    } catch (e) {
      console.error("[kiosk_overview] loadStatuses error", e);
      const wrap = document.querySelector(".kiosk-cols");
      if (wrap && !statusesLoaded) wrap.innerHTML = `<div class="alert alert-danger">Errore caricamento stati</div>`;
      return;
    }
  }

  function statusOptionsFor(currentCode) {
    const meta = kioskState.statusMeta;
    if (!Array.isArray(meta) || !meta.length) return [];
    return meta.filter((s) => s.code !== currentCode);
  }

  function closeActiveCardDropdown(exceptToggle = null, flushPending = true) {
    if (!activeCardDropdown || activeCardDropdown.toggle === exceptToggle) return false;
    const currentDropdown = activeCardDropdown;
    const dropdown = window.bootstrap
      ? window.bootstrap.Dropdown.getInstance(currentDropdown.toggle)
      : null;
    activeCardDropdown = null;
    if (dropdown) {
      dropdown.hide();
    } else if (currentDropdown.restore) {
      currentDropdown.restore();
    }
    if (flushPending && pendingCardRender) {
      pendingCardRender = false;
      applyFilterAndRender();
    }
    return true;
  }

  document.addEventListener("pointerdown", (ev) => {
    if (!activeCardDropdown) return;
    const menu = activeCardDropdown.menu;
    const toggle = activeCardDropdown.toggle;
    if ((menu && menu.contains(ev.target)) || (toggle && toggle.contains(ev.target))) return;
    closeActiveCardDropdown();
  }, true);

  document.addEventListener("contextmenu", (ev) => {
    if (!window.matchMedia("(hover: none), (pointer: coarse)").matches) return;
    if (!ev.target.closest(".order-card, .dropdown-menu.kiosk-floating-menu")) return;
    ev.preventDefault();
  }, true);

  document.addEventListener("focusin", (ev) => {
    if (!activeCardDropdown) return;
    if (performance.now() - (activeCardDropdown.openedAt || 0) < 250) return;
    const menu = activeCardDropdown.menu;
    const toggle = activeCardDropdown.toggle;
    if ((menu && menu.contains(ev.target)) || (toggle && toggle.contains(ev.target))) return;
    closeActiveCardDropdown();
  }, true);

  document.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape") closeActiveCardDropdown();
  });

  window.addEventListener("blur", () => closeActiveCardDropdown());
  window.addEventListener("resize", () => closeActiveCardDropdown());
  document.addEventListener("scroll", (ev) => {
    if (!activeCardDropdown) return;
    if (performance.now() - (activeCardDropdown.openedAt || 0) < 250) return;
    const menu = activeCardDropdown.menu;
    // Lo scroll interno serve a raggiungere tutte le azioni sui display bassi.
    // Chiudiamo soltanto se a scorrere e' la pagina o un contenitore esterno.
    if (menu && (ev.target === menu || menu.contains(ev.target))) return;
    closeActiveCardDropdown();
  }, true);
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) closeActiveCardDropdown();
  });

  async function setOrderStatus(orderId, targetCode) {
    const res = await fetch(`/kiosk/api/order/${orderId}/set-status`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ status: targetCode }),
      cache: "no-store",
    });

    const json = await res.json().catch(() => ({}));
    if (!res.ok || !json.ok) {
      const msg = json.error ? `${json.error}` : `HTTP ${res.status}`;
      throw new Error(msg);
    }
    return json;
  }

  async function setManyOrdersStatus(orderIds, targetCode) {
    for (const id of orderIds) {
      await setOrderStatus(id, targetCode);
    }
  }

  async function deleteOrder(orderId) {
    const res = await fetch(API_ORDER_DELETE(orderId), {
      method: "DELETE",
      credentials: "same-origin",
      cache: "no-store",
    });
    const json = await res.json().catch(() => ({}));
    if (!res.ok || json.ok === false) {
      throw new Error(json.error || `HTTP ${res.status}`);
    }
    return json;
  }

  function buildSeqIndicator(seqTotal, seqOnSet) {
    if (!seqTotal || seqTotal <= 1) return "";
    const parts = [];
    parts.push(`<div class="order-seq">`);
    for (let i = 1; i <= seqTotal; i += 1) {
      const on = seqOnSet.has(i);
      parts.push(`<span class="seq-dot ${on ? "on" : ""}">#${i}</span>`);
    }
    parts.push(`</div>`);
    return parts.join("");
  }

  function deliveryStateFor(order, status) {
    if (!order || !order.planned_delivery_at) return "";
    const statusNorm = String(status || "").toLowerCase();
    if ((kioskState.statusMeta || []).some(s => s.code === status && s.is_terminal) || ["annullato", "annullata", "cancellato", "cancelled"].includes(statusNorm)) return "";

    const due = new Date(order.planned_delivery_at);
    if (Number.isNaN(due.getTime())) return "";

    const now = new Date();
    const diffMs = due.getTime() - now.getTime();
    const deliveryWindowMs = 30 * 60 * 1000;
    const soonWindowMs = 2 * 60 * 60 * 1000;
    const isDelivering = ["inconsegna", "in_consegna", "in consegna", "consegna"].includes(statusNorm);

    if (isDelivering) return "";
    if (diffMs < -deliveryWindowMs) return "overdue";
    if (diffMs <= deliveryWindowMs) return "due-now";
    if (diffMs <= soonWindowMs && diffMs > deliveryWindowMs) return "soon";
    return "";
  }

  function pickPrimaryOrder(orders) {
    return [...orders].sort((a, b) => {
      const sa = a.group_seq ?? 1;
      const sb = b.group_seq ?? 1;
      if (sa !== sb) return sa - sb;
      return (a.id ?? 0) - (b.id ?? 0);
    })[0];
  }

  function recountColumnsFromDOM() {
    const filter = kioskState.currentRouteFilter || "__all__";
    const visibleCards =
      filter === "__all__"
        ? $all(".kiosk-col__body .order-card")
        : $all(`.kiosk-col__body .order-card[data-route-id="${filter}"]`);

    document.querySelectorAll(".kiosk-col").forEach((col) => {
      const body = col.querySelector(".kiosk-col__body");
      const cards = body ? Array.from(body.querySelectorAll(".order-card")) : [];

      const badge = col.querySelector("[data-count]");
      if (badge) badge.textContent = String(cards.length);

      if (body) {
        const empty = body.querySelector(".kiosk-empty");
        if (cards.length === 0) {
          if (!empty) {
            const d = document.createElement("div");
            d.className = "kiosk-empty";
            d.textContent = "Nessun ordine";
            body.appendChild(d);
          }
        } else {
          if (empty) empty.remove();
        }
      }
    });

    const pillTotal = document.getElementById("pill-total");
    if (pillTotal) {
      const count = filter === "__all__" ? $all(".kiosk-col__body .order-card").length : visibleCards.length;
      pillTotal.textContent = String(count);
    }
  }

  function enableDnDForColumns() {
    document.querySelectorAll(".kiosk-col").forEach((col) => {
      const body = col.querySelector(".kiosk-col__body");
      if (!body) return;

      body.addEventListener("dragover", (ev) => {
        if (!dragCtx.isDragging) return;
        ev.preventDefault();
        body.classList.add("is-over");
      });

      body.addEventListener("dragleave", () => {
        body.classList.remove("is-over");
      });

      body.addEventListener("drop", async (ev) => {
        if (!dragCtx.isDragging) return;
        ev.preventDefault();
        body.classList.remove("is-over");

        const targetStatus = col.dataset.status;
        const payload = dragCtx.payload;

        if (!payload || !targetStatus) return;
        if (payload.fromStatus === targetStatus) return;

        const dragged = dragCtx.el;
        if (!dragged) return;

        const prevParent = dragCtx.fromColBody;

        try {
          body.appendChild(dragged);
          recountColumnsFromDOM();

          dragged.classList.add("is-busy");
          await setManyOrdersStatus(payload.orderIds, targetStatus);

          await loadAndRender();
        } catch (e) {
          console.error("[kiosk_overview] dnd move error", e);

          if (prevParent && dragged) prevParent.appendChild(dragged);
          recountColumnsFromDOM();

          alert(`Errore spostamento: ${String(e.message || e)}`);
        } finally {
          if (dragged) dragged.classList.remove("is-busy");
        }
      });
    });
  }

  function buildCard(vm) {
    const div = document.createElement("div");
    div.className = "order-card";
    div.style.setProperty("--route-bg", vm.route_color || "#f1f3f5");
    div.dataset.routeId = String(vm.route_id || "");
    div.setAttribute("data-route-id", String(vm.route_id || ""));

    const primary = vm.primary;
    const cust = primary.customer_display || "";
    const isGroup = vm.type === "group";
    const title = isGroup ? `${cust} (grouped)` : `${cust}`;
    const groupBadge = isGroup ? `${vm.orders.length}` : ``;

    const notesSum = vm.orders.reduce((acc, o) => acc + (o.notes_count || 0), 0);
    const issuesSum = vm.orders.reduce((acc, o) => acc + (o.issues_count ? 1 : 0), 0);
    const attachmentsSum = vm.orders.reduce((acc, o) => acc + (o.attachment_count || 0), 0);

    const seqTotal = vm.seq_total || 1;
    const seqOn = new Set(vm.orders.map((o) => o.group_seq || 1));
    const seqIndicator = buildSeqIndicator(seqTotal, seqOn);

    const deliveryLabel = primary.delivery_label || "";
    const preview = primary.preview || "";
    const deliveryFromMessage = vm.orders.some((o) => o.delivery_from_message);
    const deliveryState = deliveryStateFor(primary, vm.status);
    if (deliveryState) div.classList.add(`delivery-${deliveryState}`);
    const deliveryBadge = deliveryLabel
      ? `<button type="button" class="order-delivery-badge ${deliveryFromMessage ? "is-from-message" : ""}" data-edit-delivery="${primary.id}" title="${
          deliveryFromMessage ? "Consegna indicata nel messaggio Slack" : "Consegna stimata dal giro"
        }">${escapeHtml(deliveryLabel)}</button>`
      : "";

    const { prev, next } = getPrevNextStatus(vm.status);

    const moveOpts = statusOptionsFor(vm.status);
    const moveMenuHtml = `
        <div class="order-actions dropdown">
          <button class="btn btn-sm btn-dark dropdown-toggle" type="button" data-bs-toggle="dropdown" data-bs-auto-close="outside" aria-expanded="false">⋯</button>
          <ul class="dropdown-menu">
            ${moveOpts.length ? `<li class="dropdown-header">Sposta in</li>` : ``}
            ${moveOpts
              .map(
                (s) =>
                  `<li><a class="dropdown-item" href="#" data-move-to="${escapeHtml(s.code)}">${escapeHtml(
                    s.label
                  )}</a></li>`
              )
              .join("")}
            ${moveOpts.length ? `<li><hr class="dropdown-divider"></li>` : ``}
            <li><a class="dropdown-item" href="#" data-associate-customer="1">Associa a cliente</a></li>
            <li><hr class="dropdown-divider"></li>
            <li><a class="dropdown-item text-danger" href="#" data-delete-order="1">Elimina ordine</a></li>
          </ul>
        </div>
      `;

    // Hot-zones laterali
    const edgeLeft = `
      <button type="button" class="kiosk-edge kiosk-edge--left" data-step="prev" ${
        prev ? "" : "disabled"
      } aria-label="retrocedi">
        <span class="kiosk-edge__arrow">←</span>
      </button>
    `;
    const edgeRight = `
      <button type="button" class="kiosk-edge kiosk-edge--right" data-step="next" ${
        next ? "" : "disabled"
      } aria-label="promuovi">
        <span class="kiosk-edge__arrow">→</span>
      </button>
    `;

    div.innerHTML = `
      ${edgeLeft}
      ${edgeRight}

      <div class="order-topbar d-flex align-items-center justify-content-end" style="gap:8px; position: relative; z-index: 30;">
        ${deliveryBadge}
        ${moveMenuHtml}
      </div>

      <div class="order-title">${escapeHtml(title)}</div>
      <div class="order-meta">Giro: ${escapeHtml(vm.route_name || "")}${deliveryLabel ? ` · ${escapeHtml(deliveryLabel)}` : ``}</div>
      ${seqIndicator}
      <div class="order-badges">
        ${groupBadge ? `<span class="badge bg-secondary">${escapeHtml(groupBadge)}</span>` : ``}
        ${notesSum > 0 ? `<span class="badge bg-info">${notesSum}</span>` : ``}
        ${attachmentsSum > 0 ? `<span class="badge bg-warning text-dark">Foto ${attachmentsSum}</span>` : ``}
        ${issuesSum > 0 ? `<span class="badge bg-danger">${issuesSum}</span>` : ``}
      </div>
      ${preview ? `<div class="order-preview">${escapeHtml(preview)}</div>` : ``}
    `;

    const openFn = () => {
      if (isGroup) openGroupModal(vm);
      else openOrderModal(primary.id);
    };
    let suppressCardClick = false;
    let longPressTimer = null;
    let longPressStart = null;
    let longPressReady = false;
    let longPressMenuEvent = null;
    let contextMenuPoint = null;

    function cancelLongPress() {
      window.clearTimeout(longPressTimer);
      longPressTimer = null;
      longPressStart = null;
      longPressReady = false;
      longPressMenuEvent = null;
    }

    function isCardMenuExcludedTarget(target) {
      return Boolean(
        target.closest(".order-actions") ||
          target.closest(".kiosk-edge") ||
          target.closest(".order-delivery-badge") ||
          target.closest("a, button, input, select, textarea")
      );
    }

    function isLongPressExcludedTarget(target) {
      return Boolean(
        target.closest(".order-actions") ||
          target.closest(".order-delivery-badge") ||
          target.closest("a, input, select, textarea")
      );
    }

    function openCardContextMenu(ev, { fromLongPress = false } = {}) {
      if (!ddToggle || !window.bootstrap) return;
      if (ev && (fromLongPress ? isLongPressExcludedTarget(ev.target) : isCardMenuExcludedTarget(ev.target))) return;
      if (ev) {
        ev.preventDefault();
        ev.stopPropagation();
        contextMenuPoint = { x: ev.clientX, y: ev.clientY };
      }
      closeActiveCardDropdown(ddToggle);
      const dropdown = window.bootstrap.Dropdown.getOrCreateInstance(ddToggle, {
        autoClose: "outside",
        boundary: document.body,
      });
      dropdown.show();
      div.classList.add("menu-open");
    }

    div.addEventListener("click", (ev) => {
      if (dragCtx.isDragging) return;
      if (suppressCardClick) {
        // Il browser genera un click sintetico quando il dito viene sollevato
        // dopo la pressione lunga. Se arriva fino a document, Bootstrap lo
        // interpreta come click esterno e richiude immediatamente il dropdown.
        ev.preventDefault();
        ev.stopPropagation();
        suppressCardClick = false;
        return;
      }
      if (ev.target.closest(".order-actions")) return;
      if (ev.target.closest(".kiosk-edge")) return; // edge gestisce click
      if (ev.target.closest(".order-delivery-badge")) return;
      openFn();
    });

    div.addEventListener("contextmenu", (ev) => {
      if (longPressStart) {
        // Su touch/pen questo e' il callout nativo generato dal long press:
        // lo blocchiamo e lasciamo che il nostro menu si apra al pointerup.
        ev.preventDefault();
        ev.stopImmediatePropagation();
        longPressReady = true;
        longPressMenuEvent = {
          target: ev.target,
          clientX: ev.clientX,
          clientY: ev.clientY,
          preventDefault() {},
          stopPropagation() {},
        };
        return;
      }
      openCardContextMenu(ev);
    });

    div.addEventListener("pointerdown", (ev) => {
      if (ev.pointerType !== "touch" && ev.pointerType !== "pen") return;
      if (isLongPressExcludedTarget(ev.target)) return;
      cancelLongPress();
      longPressStart = { pointerId: ev.pointerId, x: ev.clientX, y: ev.clientY };
      longPressMenuEvent = {
        target: ev.target,
        clientX: ev.clientX,
        clientY: ev.clientY,
        preventDefault() {},
        stopPropagation() {},
      };
      longPressTimer = window.setTimeout(() => {
        longPressTimer = null;
        longPressReady = true;
        suppressCardClick = true;
        if (navigator.vibrate) navigator.vibrate(18);
      }, 420);
    });

    div.addEventListener("pointermove", (ev) => {
      if (!longPressStart || ev.pointerId !== longPressStart.pointerId) return;
      const distance = Math.hypot(ev.clientX - longPressStart.x, ev.clientY - longPressStart.y);
      if (distance > 20) cancelLongPress();
    });
    const finishLongPress = (ev) => {
      if (!longPressStart || ev.pointerId !== longPressStart.pointerId) return;
      const shouldOpen = longPressReady;
      const menuEvent = longPressMenuEvent;
      if (shouldOpen) {
        ev.preventDefault();
        ev.stopPropagation();
      }
      cancelLongPress();
      if (shouldOpen) {
        const suppressReleaseClick = (clickEv) => {
          if (clickEv.pointerType && clickEv.pointerType !== "touch" && clickEv.pointerType !== "pen") return;
          clickEv.preventDefault();
          clickEv.stopImmediatePropagation();
          document.removeEventListener("click", suppressReleaseClick, true);
        };
        document.addEventListener("click", suppressReleaseClick, true);
        // Il click sintetico segue immediatamente pointerup/pointercancel. Una
        // finestra breve evita di intercettare il successivo tap intenzionale.
        window.setTimeout(() => document.removeEventListener("click", suppressReleaseClick, true), 180);
        contextMenuPoint = { x: menuEvent.clientX, y: menuEvent.clientY };
        openCardContextMenu(null, { fromLongPress: true });
        window.setTimeout(() => { suppressCardClick = false; }, 240);
      }
    };
    div.addEventListener("pointerup", finishLongPress);
    div.addEventListener("pointercancel", finishLongPress);
    div.addEventListener("pointerleave", cancelLongPress);

    div.querySelectorAll("[data-edit-delivery]").forEach((btn) => {
      btn.addEventListener("click", (ev) => {
        ev.preventDefault();
        ev.stopPropagation();
        openOrderDeliveryModal(primary);
      });
    });

    // Menu “…”: spostamento diretto a qualunque status
    div.querySelectorAll("[data-move-to]").forEach((btn) => {
      btn.addEventListener("click", async (ev) => {
        ev.preventDefault();
        ev.stopPropagation();
        const target = ev.currentTarget.getAttribute("data-move-to");
        if (!target) return;

        closeActiveCardDropdown(null, false);

        const ids = isGroup ? vm.orders.map((o) => o.id) : [primary.id];

        div.classList.add("is-busy");
        try {
          await setManyOrdersStatus(ids, target);
          await loadAndRender();
        } catch (e) {
          console.error("[kiosk_overview] move error", e);
          alert(`Errore spostamento: ${String(e.message || e)}`);
        } finally {
          div.classList.remove("is-busy");
        }
      });
    });

    div.querySelectorAll("[data-delete-order]").forEach((btn) => {
      btn.addEventListener("click", async (ev) => {
        ev.preventDefault();
        ev.stopPropagation();
        closeActiveCardDropdown(null, false);
        const ids = isGroup ? vm.orders.map((o) => o.id) : [primary.id];
        const label = isGroup ? `${ids.length} ordini` : "questo ordine";
        if (!confirm(`Eliminare ${label} da bacheca, plancia e Slack?`)) return;

        div.classList.add("is-busy");
        try {
          const warnings = [];
          for (const id of ids) {
            const result = await deleteOrder(id);
            if (result.warning) warnings.push(result.warning);
          }
          if (warnings.length) alert(warnings.join("\n"));
          await loadAndRender();
        } catch (e) {
          console.error("[kiosk_overview] delete order error", e);
          alert(`Errore eliminazione: ${String(e.message || e)}`);
        } finally {
          div.classList.remove("is-busy");
        }
      });
    });

    div.querySelectorAll("[data-associate-customer]").forEach((btn) => {
      btn.addEventListener("click", async (ev) => {
        ev.preventDefault();
        ev.stopPropagation();
        closeActiveCardDropdown(null, false);
        await openOrderCustomerModal(isGroup ? vm.orders : [primary]);
      });
    });

    // Stepper edges ← →
    div.querySelectorAll("[data-step]").forEach((btn) => {
      btn.addEventListener("click", async (ev) => {
        ev.preventDefault();
        ev.stopPropagation();
        if (suppressCardClick) {
          suppressCardClick = false;
          return;
        }

        const dir = ev.currentTarget.getAttribute("data-step");
        const current = vm.status;

        const { prev: p, next: n } = getPrevNextStatus(current);
        const target = dir === "prev" ? (p ? p.code : null) : (n ? n.code : null);
        if (!target) return;

        const ids = isGroup ? vm.orders.map((o) => o.id) : [primary.id];

        div.classList.add("is-busy");
        try {
          await setManyOrdersStatus(ids, target);
          await loadAndRender();
        } catch (e) {
          console.error("[kiosk_overview] edge step error", e);
          alert(`Errore cambio stato: ${String(e.message || e)}`);
        } finally {
          div.classList.remove("is-busy");
        }
      });
    });

    // Dropdown stacking helper
    const ddToggle = div.querySelector('[data-bs-toggle="dropdown"]');
    if (ddToggle) {
      const ddMenu = div.querySelector(".order-actions .dropdown-menu");
      const ddParent = ddMenu ? ddMenu.parentElement : null;
      const restoreFloatingMenu = () => {
        if (!ddMenu || !ddParent) return;
        ddMenu.classList.remove("kiosk-floating-menu");
        ddMenu.style.left = "";
        ddMenu.style.top = "";
        ddMenu.style.right = "";
        ddMenu.style.bottom = "";
        ddMenu.style.position = "";
        ddMenu.style.transform = "";
        ddMenu.style.inset = "";
        ddMenu.style.maxHeight = "";
        ddMenu.classList.remove("is-touch-menu");
        ddMenu.removeAttribute("data-bs-popper");
        ddParent.appendChild(ddMenu);
        contextMenuPoint = null;
      };
      const positionFloatingMenu = () => {
        if (!ddMenu) return;
        document.body.appendChild(ddMenu);
        ddMenu.classList.add("kiosk-floating-menu");
        const isTouchMenu = window.matchMedia("(max-width: 820px), (pointer: coarse)").matches;
        ddMenu.classList.toggle("is-touch-menu", isTouchMenu);
        const viewport = window.visualViewport;
        const viewportLeft = viewport ? viewport.offsetLeft : 0;
        const viewportTop = viewport ? viewport.offsetTop : 0;
        const viewportWidth = viewport ? viewport.width : window.innerWidth;
        const viewportHeight = viewport ? viewport.height : window.innerHeight;
        const anchor = contextMenuPoint || (() => {
          const rect = div.getBoundingClientRect();
          return { x: rect.left + Math.min(rect.width * 0.58, rect.width - 16), y: rect.top + Math.min(56, rect.height * 0.5) };
        })();
        const margin = isTouchMenu ? 14 : 8;
        ddMenu.style.setProperty("position", "fixed", "important");
        ddMenu.style.setProperty("inset", "auto", "important");
        ddMenu.style.setProperty("transform", "none", "important");
        ddMenu.style.setProperty("max-height", `${Math.max(160, viewportHeight - margin * 2)}px`, "important");
        const menuRect = ddMenu.getBoundingClientRect();
        const cardRect = div.getBoundingClientRect();
        const preferredLeft = isTouchMenu ? cardRect.left + (cardRect.width - menuRect.width) / 2 : anchor.x;
        const cardCenter = cardRect.top + cardRect.height / 2;
        const preferredTop = isTouchMenu ? cardCenter - menuRect.height / 2 : anchor.y;
        const left = Math.min(
          Math.max(preferredLeft, viewportLeft + margin),
          viewportLeft + viewportWidth - menuRect.width - margin
        );
        const top = Math.min(
          Math.max(preferredTop, viewportTop + margin),
          viewportTop + viewportHeight - menuRect.height - margin
        );
        ddMenu.style.setProperty("left", `${left}px`, "important");
        ddMenu.style.setProperty("top", `${top}px`, "important");
        ddMenu.style.setProperty("right", "auto", "important");
        ddMenu.style.setProperty("bottom", "auto", "important");
      };
      ddToggle.addEventListener("shown.bs.dropdown", () => {
        div.classList.add("menu-open");
        positionFloatingMenu();
        // Popper completa il proprio aggiornamento dopo l'evento shown:
        // ribadiamo le coordinate sulla viewport al frame successivo.
        window.requestAnimationFrame(positionFloatingMenu);
        activeCardDropdown = {
          toggle: ddToggle,
          menu: ddMenu,
          card: div,
          restore: restoreFloatingMenu,
          openedAt: performance.now(),
        };
      });
      ddToggle.addEventListener("hidden.bs.dropdown", () => {
        div.classList.remove("menu-open");
        restoreFloatingMenu();
        if (activeCardDropdown && activeCardDropdown.toggle === ddToggle) activeCardDropdown = null;
      });
    }

    // ---------------------
    // Drag & Drop: CARD
    // ---------------------
    const orderIds = isGroup ? vm.orders.map((o) => o.id) : [primary.id];
    div.dataset.orderIds = JSON.stringify(orderIds);
    div.dataset.fromStatus = String(vm.status || "");
    window.KioskBoardTools?.attachCard(div, vm);

    const coarsePointer = window.matchMedia("(pointer: coarse)").matches;
    div.draggable = !coarsePointer;

    div.addEventListener("dragstart", (ev) => {
      if (window.KioskBoardTools?.isSelecting()) { ev.preventDefault(); return; }
      if (ev.target && ev.target.closest && ev.target.closest(".order-actions")) {
        ev.preventDefault();
        return;
      }
      if (ev.target && ev.target.closest && ev.target.closest(".kiosk-edge")) {
        ev.preventDefault();
        return;
      }

      dragCtx.isDragging = true;
      dragCtx.el = div;
      dragCtx.fromStatus = String(vm.status || "");

      const fromCol = div.closest(".kiosk-col");
      const fromBody = fromCol ? fromCol.querySelector(".kiosk-col__body") : null;
      dragCtx.fromColBody = fromBody;

      dragCtx.payload = {
        orderIds,
        fromStatus: dragCtx.fromStatus,
      };

      try {
        ev.dataTransfer.setData("application/json", JSON.stringify(dragCtx.payload));
      } catch (e) {
        ev.dataTransfer.setData("text/plain", JSON.stringify(dragCtx.payload));
      }

      ev.dataTransfer.effectAllowed = "move";
      div.classList.add("is-dragging");
    });

    div.addEventListener("dragend", () => {
      div.classList.remove("is-dragging");
      dragCtx.isDragging = false;
      dragCtx.el = null;
      dragCtx.fromColBody = null;
      dragCtx.fromStatus = null;
      dragCtx.payload = null;
      document.querySelectorAll(".kiosk-col__body.is-over").forEach((b) => b.classList.remove("is-over"));
    });

    div.tabIndex = 0;
    div.role = "button";
    return div;
  }

  async function openOrderModal(orderId) {
    const request=++orderModalRequest;
    historyIds=[];if($('#customerHistoryOpen'))$('#customerHistoryOpen').hidden=true;
    const body = $("#orderModalBody");
    const title = $("#orderModalTitle");

    if (body) body.innerHTML = `<div class="text-muted">Caricamento...</div>`;
    if (title) title.textContent = `Ordine #${orderId}`;

    const modalEl = $("#orderModal");
    if (modalEl && window.bootstrap) {
      const modal = window.bootstrap.Modal.getOrCreateInstance(modalEl);
      modal.show();
    }

    try {
      const res = await fetch(API_ORDER(orderId), { cache: "no-store" });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      if(request!==orderModalRequest)return;
      historyIds=[data.id];if($('#customerHistoryOpen'))$('#customerHistoryOpen').hidden=false;

      if (title) title.textContent = `${data.customer_display || "Ordine"} — ${data.route_name || ""} (${data.status || ""})`;

      const safeTitle = escapeHtml(data.customer_display || "Ordine");
      const safeRoute = escapeHtml(data.route_name || "");
      const safeStatus = escapeHtml(data.status || "");
      const configuredStatuses = Array.isArray(kioskState.statusMeta) ? kioskState.statusMeta : [];
      const statusChoices = [...configuredStatuses];
      if (!statusChoices.some(status => String(status.code || "") === String(data.status || ""))) {
        statusChoices.unshift({ code: data.status || "", label: data.status || "Stato" });
      }
      const statusOptions = statusChoices.map(status => {
        const code = String(status.code || "");
        return `<option value="${escapeHtml(code)}"${code === data.status ? " selected" : ""}>${escapeHtml(status.label || code)}</option>`;
      }).join("");
      const deliveryText = data.planned_delivery_at
        ? new Date(data.planned_delivery_at).toLocaleString("it-IT", {
            day: "2-digit",
            month: "2-digit",
            year: "numeric",
            hour: "2-digit",
            minute: "2-digit",
          })
        : "";
      const deliveryHint = data.delivery_hint || "";

      const parts = [];
      parts.push(`
        <div class="row g-2">
          <div class="col-12"><div class="fw-bold">Cliente</div><div>${safeTitle}</div></div>
          <div class="col-12"><div class="fw-bold">Giro</div><div>${safeRoute}</div></div>
          <div class="col-12 col-md-6">
            <label class="fw-bold form-label" for="orderDetailStatus">Stato</label>
            <select class="form-select" id="orderDetailStatus" data-detail-order-status data-order-id="${escapeHtml(data.id)}" data-original-status="${safeStatus}">
              ${statusOptions}
            </select>
            <div class="form-text" data-detail-order-status-feedback></div>
          </div>
          ${
            deliveryText
              ? `<div class="col-12"><div class="fw-bold">Consegna prevista</div><div>${escapeHtml(deliveryText)}${
                  deliveryHint ? ` <span class="badge bg-warning text-dark">da messaggio</span>` : ``
                }</div></div>`
              : ``
          }
          <div class="col-12"><div class="fw-bold">Testo</div><pre class="kiosk-pre">${escapeHtml(data.raw_text || "")}</pre></div>
        </div>
      `);

      if (Array.isArray(data.attachments) && data.attachments.length) {
        parts.push(`
          <hr/>
          <div class="fw-bold">Allegati</div>
          <div class="kiosk-attachments">
            ${data.attachments
              .map((a) => {
                const titleText = escapeHtml(a.title || a.name || "Allegato");
                if (a.is_image) {
                  return `
                    <a class="kiosk-attachment kiosk-attachment--image" href="${escapeHtml(a.url || "#")}" target="_blank" rel="noopener">
                      <img src="${escapeHtml(a.thumb_url || a.url || "")}" alt="${titleText}" loading="lazy">
                      <span>${titleText}</span>
                    </a>
                  `;
                }
                return `
                  <a class="kiosk-attachment" href="${escapeHtml(a.url || "#")}" target="_blank" rel="noopener">
                    <span>${titleText}</span>
                  </a>
                `;
              })
              .join("")}
          </div>
        `);
      }

      if (Array.isArray(data.children) && data.children.length) {
        parts.push(`
          <hr/>
          <div class="fw-bold">Messaggi</div>
          <ul class="mb-0">
            ${data.children.map((c) => `<li><span class="text-muted">${escapeHtml(c.label)}</span> — ${escapeHtml(c.text || "")}</li>`).join("")}
          </ul>
        `);
      }

      if (Array.isArray(data.thread_notes) && data.thread_notes.length) {
        parts.push(`
          <hr/>
          <div class="fw-bold">Note</div>
          <ul class="mb-0">
            ${data.thread_notes.map((n) => `<li>${escapeHtml(n.text || "")}</li>`).join("")}
          </ul>
        `);
      }

      if (body) {
        body.innerHTML = parts.join("");
        const statusSelect = body.querySelector("[data-detail-order-status]");
        const statusFeedback = body.querySelector("[data-detail-order-status-feedback]");
        statusSelect?.addEventListener("change", async () => {
          const previousStatus = statusSelect.dataset.originalStatus || data.status || "";
          const nextStatus = statusSelect.value;
          statusSelect.disabled = true;
          if (statusFeedback) {
            statusFeedback.className = "form-text text-muted";
            statusFeedback.textContent = "Aggiornamento in corso...";
          }
          try {
            await setOrderStatus(data.id, nextStatus);
            statusSelect.dataset.originalStatus = nextStatus;
            data.status = nextStatus;
            const selectedLabel = statusSelect.selectedOptions[0]?.textContent || nextStatus;
            if (title) title.textContent = `${data.customer_display || "Ordine"} — ${data.route_name || ""} (${selectedLabel})`;
            if (statusFeedback) {
              statusFeedback.className = "form-text text-success";
              statusFeedback.textContent = "Stato aggiornato.";
            }
            await loadAndRender();
          } catch (error) {
            statusSelect.value = previousStatus;
            if (statusFeedback) {
              statusFeedback.className = "form-text text-danger";
              statusFeedback.textContent = `Aggiornamento non riuscito: ${String(error.message || error)}`;
            }
          } finally {
            statusSelect.disabled = false;
          }
        });
      }
    } catch (err) {
      if(request!==orderModalRequest)return;
      if (body) body.innerHTML = `<div class="alert alert-danger">Errore caricamento ordine: ${escapeHtml(String(err))}</div>`;
    }
  }

  function setOrderCustomerError(message = "") {
    const error = $("#orderCustomerError");
    if (!error) return;
    error.textContent = message;
    error.classList.toggle("d-none", !message);
  }

  async function loadOrderCustomers(query = "") {
    const select = $("#orderCustomerSelect");
    const requestId = ++customerSearchRequest;
    if (select) select.innerHTML = `<option value="" disabled>Ricerca in corso...</option>`;
    setOrderCustomerError();

    const res = await fetch(`${API_CUSTOMERS}?q=${encodeURIComponent(query)}`, {
      credentials: "same-origin",
      cache: "no-store",
    });
    const json = await res.json().catch(() => ({}));
    if (requestId !== customerSearchRequest) return;
    if (!res.ok || !json.ok) throw new Error(json.error || `HTTP ${res.status}`);

    const customers = Array.isArray(json.customers) ? json.customers : [];
    if (!select) return;
    select.innerHTML = customers.length
      ? customers.map((customer) => {
          const details = [customer.source_code ? `cod. ${customer.source_code}` : "", customer.city || ""]
            .filter(Boolean)
            .join(" · ");
          return `<option value="${escapeHtml(customer.id)}">${escapeHtml(customer.display || "Cliente")}${
            details ? ` — ${escapeHtml(details)}` : ""
          }</option>`;
        }).join("")
      : `<option value="" disabled>Nessun cliente trovato</option>`;
  }

  function setNewOrderError(message = "") {
    const error = $("#newOrderError");
    if (!error) return;
    error.textContent = message;
    error.classList.toggle("d-none", !message);
  }

  function applyNewOrderDestinationDefault() {
    const select = $("#newOrderDestination");
    const dateInput = $("#newOrderDeliveryDate");
    const help = $("#newOrderDestinationHelp");
    const option = select && select.selectedOptions ? select.selectedOptions[0] : null;
    if (!option) return;
    if (dateInput) dateInput.value = option.dataset.deliveryDate || "";
    if (help) {
      help.textContent = option.value === "direct"
        ? "Consegna diretta proposta per oggi; puoi modificare la data."
        : "Data proposta in base al prossimo giro; puoi modificarla.";
    }
  }

  async function loadNewOrderDestinations() {
    const res = await fetch(API_MANUAL_ORDER_DESTINATIONS, {
      credentials: "same-origin",
      cache: "no-store",
    });
    const json = await res.json().catch(() => ({}));
    if (!res.ok || !json.ok) throw new Error(json.error || `HTTP ${res.status}`);

    const select = $("#newOrderDestination");
    if (!select) return;
    const routes = Array.isArray(json.destinations) ? json.destinations : [];
    select.innerHTML = [
      `<option value="direct" data-delivery-date="${escapeHtml(json.today || "")}">Diretto</option>`,
      ...routes.map((route) => (
        `<option value="route:${escapeHtml(route.id)}" data-route-id="${escapeHtml(route.id)}" ` +
        `data-delivery-date="${escapeHtml(route.next_delivery_date || "")}">${escapeHtml(route.name || "Giro")}</option>`
      )),
    ].join("");
    applyNewOrderDestinationDefault();
  }

  async function loadNewOrderCustomers(query = "") {
    const select = $("#newOrderCustomerSelect");
    const requestId = ++newOrderCustomerRequest;
    if (select) select.innerHTML = `<option value="" selected>Ricerca in corso...</option>`;

    const res = await fetch(`${API_CUSTOMERS}?q=${encodeURIComponent(query)}`, {
      credentials: "same-origin",
      cache: "no-store",
    });
    const json = await res.json().catch(() => ({}));
    if (requestId !== newOrderCustomerRequest) return;
    if (!res.ok || !json.ok) throw new Error(json.error || `HTTP ${res.status}`);

    const customers = Array.isArray(json.customers) ? json.customers : [];
    if (!select) return;
    const freeName = String(query || "").trim();
    const freeNameLabel = freeName
      ? `Nessuna associazione — usa "${escapeHtml(freeName)}"`
      : "Nessuna associazione — scrivi un nome sopra";
    const customerOptions = customers.length
      ? customers.map((customer) => {
          const details = [customer.source_code ? `cod. ${customer.source_code}` : "", customer.city || ""]
            .filter(Boolean)
            .join(" · ");
          return `<option value="${escapeHtml(customer.id)}">${escapeHtml(customer.display || "Cliente")}${
            details ? ` — ${escapeHtml(details)}` : ""
          }</option>`;
        }).join("")
      : `<option value="" disabled>Nessun cliente trovato</option>`;
    select.innerHTML = `<option value="" selected>${freeNameLabel}</option>${customerOptions}`;
  }

  async function openNewOrderModal() {
    const form = $("#newOrderForm");
    if (form) form.reset();
    window.clearTimeout(newOrderCustomerSearchTimer);
    newOrderCustomerRequest += 1;
    setNewOrderError();
    const customerSelect = $("#newOrderCustomerSelect");
    if (customerSelect) customerSelect.innerHTML = `<option value="" disabled>Caricamento clienti...</option>`;

    const modalEl = $("#newOrderModal");
    if (modalEl && window.bootstrap) window.bootstrap.Modal.getOrCreateInstance(modalEl).show();
    try {
      await Promise.all([loadNewOrderDestinations(), loadNewOrderCustomers()]);
      const search = $("#newOrderCustomerSearch");
      if (search) search.focus();
    } catch (err) {
      setNewOrderError(`Caricamento non riuscito: ${String(err.message || err)}`);
    }
  }

  async function saveNewOrder(ev) {
    ev.preventDefault();
    const destination = $("#newOrderDestination");
    const selectedOption = destination && destination.selectedOptions ? destination.selectedOptions[0] : null;
    const registryId = $("#newOrderCustomerSelect") ? $("#newOrderCustomerSelect").value : "";
    const customerName = $("#newOrderCustomerSearch") ? $("#newOrderCustomerSearch").value.trim() : "";
    const note = $("#newOrderNote") ? $("#newOrderNote").value.trim() : "";
    const deliveryDate = $("#newOrderDeliveryDate") ? $("#newOrderDeliveryDate").value : "";
    if (!selectedOption) return setNewOrderError("Seleziona diretto oppure un giro.");
    if (!registryId && !customerName) return setNewOrderError("Seleziona un cliente oppure scrivi un nome.");
    if (!note) return setNewOrderError("Inserisci il testo dell'ordine.");
    if (!deliveryDate) return setNewOrderError("Inserisci la data di consegna.");

    const form = new FormData();
    if (registryId) form.append("registry_id", registryId);
    form.append("customer_name", customerName);
    form.append("order_note", note);
    form.append("planned_delivery_at", deliveryDate);
    const listDone = $("#newOrderListDone");
    form.append("list_done", listDone && listDone.checked ? "1" : "0");
    if (selectedOption.dataset.routeId) form.append("route_id", selectedOption.dataset.routeId);
    const files = $("#newOrderFiles");
    Array.from(files && files.files ? files.files : []).forEach((file) => form.append("files", file));

    const saveButton = $("#newOrderSave");
    if (saveButton) {
      saveButton.disabled = true;
      saveButton.innerHTML = `<span class="spinner-border spinner-border-sm me-1" aria-hidden="true"></span> Invio...`;
    }
    setNewOrderError();
    try {
      const res = await fetch(API_MANUAL_ORDERS, {
        method: "POST",
        credentials: "same-origin",
        body: form,
        cache: "no-store",
      });
      const json = await res.json().catch(() => ({}));
      if (!res.ok || !json.ok) throw new Error(json.error || `HTTP ${res.status}`);
      const modalEl = $("#newOrderModal");
      if (modalEl && window.bootstrap) window.bootstrap.Modal.getOrCreateInstance(modalEl).hide();
      await loadAndRender();
    } catch (err) {
      setNewOrderError(`Inserimento non riuscito: ${String(err.message || err)}`);
    } finally {
      if (saveButton) {
        saveButton.disabled = false;
        saveButton.innerHTML = `<i class="fa-solid fa-paper-plane me-1" aria-hidden="true"></i> Inserisci ordine`;
      }
    }
  }

  async function openOrderCustomerModal(orders) {
    const list = Array.isArray(orders) ? orders.filter(Boolean) : [];
    if (!list.length) return;

    const primary = list[0];
    $("#orderCustomerOrderIds").value = list.map((order) => order.id).join(",");
    $("#orderCustomerPreview").textContent = list.length > 1
      ? `${list.length} ordini raggruppati come “${primary.customer_display || "Cliente non riconosciuto"}”`
      : (primary.raw_text || primary.preview || primary.customer_display || `Ordine #${primary.id}`);
    $("#orderCustomerHelp").textContent = list.length > 1
      ? "Il cliente scelto verrà associato a tutti gli ordini del gruppo. Il testo originale di Slack non sarà modificato."
      : "Il nome originale ricevuto da Slack rimarrà nel testo dell'ordine.";
    $("#orderCustomerSearch").value = primary.customer_display || "";
    setOrderCustomerError();

    const modalEl = $("#orderCustomerModal");
    if (modalEl && window.bootstrap) window.bootstrap.Modal.getOrCreateInstance(modalEl).show();

    try {
      await loadOrderCustomers(primary.customer_display || "");
      $("#orderCustomerSearch").focus();
    } catch (err) {
      setOrderCustomerError(`Ricerca clienti non disponibile: ${String(err.message || err)}`);
    }
  }

  async function saveOrderCustomer(ev) {
    ev.preventDefault();
    const ids = ($("#orderCustomerOrderIds").value || "")
      .split(",")
      .map((id) => id.trim())
      .filter(Boolean);
    const registryId = $("#orderCustomerSelect").value;
    if (!ids.length || !registryId) {
      setOrderCustomerError("Seleziona il cliente da associare.");
      return;
    }

    const saveButton = $("#orderCustomerSave");
    saveButton.disabled = true;
    saveButton.textContent = "Associazione...";
    setOrderCustomerError();
    try {
      for (const id of ids) {
        const res = await fetch(API_ORDER_CUSTOMER(id), {
          method: "POST",
          credentials: "same-origin",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ registry_id: registryId }),
          cache: "no-store",
        });
        const json = await res.json().catch(() => ({}));
        if (!res.ok || !json.ok) throw new Error(json.error || `HTTP ${res.status}`);
      }
      const modalEl = $("#orderCustomerModal");
      if (modalEl && window.bootstrap) window.bootstrap.Modal.getOrCreateInstance(modalEl).hide();
      await loadAndRender();
    } catch (err) {
      setOrderCustomerError(`Associazione non riuscita: ${String(err.message || err)}`);
    } finally {
      saveButton.disabled = false;
      saveButton.textContent = "Associa a cliente";
    }
  }

  function toDateInputValue(value) {
    if (!value) return "";
    const d = new Date(value);
    if (Number.isNaN(d.getTime())) return "";
    const pad = (n) => String(n).padStart(2, "0");
    return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
  }

  function toTimeInputValue(value) {
    if (!value) return "";
    const d = new Date(value);
    if (Number.isNaN(d.getTime())) return "";
    const pad = (n) => String(n).padStart(2, "0");
    return `${pad(d.getHours())}:${pad(d.getMinutes())}`;
  }

  function openOrderDeliveryModal(order) {
    const modalEl = $("#orderDeliveryModal");
    const title = $("#orderDeliveryModalTitle");
    const idInput = $("#orderDeliveryOrderId");
    const dateInput = $("#orderDeliveryDate");
    const timeInput = $("#orderDeliveryTime");

    if (title) title.textContent = `Sposta consegna - ${order.customer_display || `#${order.id}`}`;
    if (idInput) idInput.value = String(order.id);
    if (dateInput) dateInput.value = toDateInputValue(order.planned_delivery_at);
    if (timeInput) timeInput.value = toTimeInputValue(order.planned_delivery_at);

    if (modalEl && window.bootstrap) {
      window.bootstrap.Modal.getOrCreateInstance(modalEl).show();
    }
  }

  async function saveOrderDelivery(ev) {
    ev.preventDefault();
    const orderId = $("#orderDeliveryOrderId") ? $("#orderDeliveryOrderId").value : "";
    if (!orderId) return;

    const payload = {
      date: $("#orderDeliveryDate").value,
      time: $("#orderDeliveryTime").value,
    };

    const res = await fetch(API_ORDER_DELIVERY(orderId), {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
      cache: "no-store",
    });
    const json = await res.json().catch(() => ({}));
    if (!res.ok || !json.ok) {
      alert(`Errore salvataggio consegna: ${json.error || `HTTP ${res.status}`}`);
      return;
    }

    const modalEl = $("#orderDeliveryModal");
    if (modalEl && window.bootstrap) {
      window.bootstrap.Modal.getOrCreateInstance(modalEl).hide();
    }
    await loadAndRender();
  }

  function openGroupModal(vm) {
    orderModalRequest++;
    historyIds=[...new Set(vm.orders.map(order=>order.id))];if($('#customerHistoryOpen'))$('#customerHistoryOpen').hidden=false;
    const body = $("#orderModalBody");
    const title = $("#orderModalTitle");

    if (body) body.innerHTML = `<div class="text-muted">Caricamento...</div>`;

    const modalEl = $("#orderModal");
    if (modalEl && window.bootstrap) {
      const modal = window.bootstrap.Modal.getOrCreateInstance(modalEl);
      modal.show();
    }

    const primary = vm.primary;
    const cust = primary.customer_display || "Gruppo";

    if (title) title.textContent = `${cust} — ${vm.route_name || ""} (${vm.status || ""})`;

    const seqTotal = vm.seq_total || 1;
    const seqOn = new Set(vm.orders.map((o) => o.group_seq || 1));
    const seqIndicator = buildSeqIndicator(seqTotal, seqOn);

    const list = [...vm.orders]
      .sort((a, b) => (a.group_seq ?? 1) - (b.group_seq ?? 1))
      .map((o) => {
        const seq = o.group_seq || 1;
        const delivery = o.delivery_label || "";
        const notes = o.notes_count || 0;
        const issues = o.issues_count ? 1 : 0;
        const prev = o.preview || "";

        return `
          <div class="kiosk-group-item" style="margin-bottom:10px;">
            <div class="fw-bold">Ordine #${seq}/${seqTotal} ${delivery ? `· ${escapeHtml(delivery)}` : ``}</div>
            ${prev ? `<div class="text-muted">Preview: ${escapeHtml(prev)}</div>` : ``}
            <div class="small">Note: ${notes} · Issues: ${issues} · ID: ${o.id}</div>
            <button class="btn btn-sm btn-info mt-1" data-open-order="${o.id}">Apri</button>
          </div>
        `;
      })
      .join("");

    const safeRoute = escapeHtml(vm.route_name || "");
    const safeStatus = escapeHtml(vm.status || "");
    const safeCust = escapeHtml(cust);

    const html = `
      <div class="row g-2">
        <div class="col-12"><div class="fw-bold">Cliente</div><div>${safeCust} (grouped)</div></div>
        <div class="col-12"><div class="fw-bold">Giro</div><div>${safeRoute}</div></div>
        <div class="col-12"><div class="fw-bold">Stato</div><div>${safeStatus}</div></div>
        <div class="col-12"><div class="fw-bold">Ordini</div><div>${vm.orders.length}</div></div>
        <div class="col-12"><div class="fw-bold">Sequenza</div>${seqIndicator}</div></div>
        <hr/>
        <div class="col-12"><div class="fw-bold">Dettagli</div>${list}</div>
      </div>
    `;

    if (body) body.innerHTML = html;

    if (body) {
      body.querySelectorAll("[data-open-order]").forEach((btn) => {
        btn.addEventListener("click", (ev) => {
          const id = ev.currentTarget.getAttribute("data-open-order");
          if (id) openOrderModal(id);
        });
      });
    }
  }

  function applyFilterAndRender({ force = false } = {}) {
    const filter = kioskState.currentRouteFilter || "__all__";
    const cards = Array.isArray(kioskState.lastCards) ? kioskState.lastCards : [];
    const filtered = filter === "__all__" ? cards : cards.filter((c) => String(c.route_id) === String(filter));
    const signature = JSON.stringify(filtered);
    if (!force && signature === lastRenderedCardsSignature) return false;
    if (activeCardDropdown) {
      pendingCardRender = true;
      return false;
    }
    lastRenderedCardsSignature = signature;
    pendingCardRender = false;

    document.querySelectorAll(".kiosk-col").forEach((col) => {
      const body = col.querySelector(".kiosk-col__body");
      if (body) body.innerHTML = "";
      const badge = col.querySelector("[data-count]");
      if (badge) badge.textContent = "0";
    });

    const counts = {};
    for (const vm of filtered) {
      const body = document.querySelector(`.kiosk-col[data-status="${vm.status}"] .kiosk-col__body`);
      if (!body) continue;
      body.appendChild(buildCard(vm));
      counts[vm.status] = (counts[vm.status] || 0) + 1;
    }

    document.querySelectorAll(".kiosk-col").forEach((col) => {
      const status = col.dataset.status;
      const body = col.querySelector(".kiosk-col__body");
      const badge = col.querySelector("[data-count]");

      if (body && body.children.length === 0) body.innerHTML = `<div class="kiosk-empty">Nessun ordine</div>`;
      if (badge) badge.textContent = String(counts[status] || 0);
    });

    const pillTotal = document.getElementById("pill-total");
    if (pillTotal) pillTotal.textContent = String(filtered.length);
    syncMobileStatusTabs();
    applyMobileStatusFilter();
    window.KioskBoardTools?.syncSelection(kioskState.lastCards);
    return true;
  }

  function hookFilters() {
    const container = $("#routeFilters");
    if (!container) return;

    container.addEventListener("click", (ev) => {
      const btn = ev.target.closest(".route-pill");
      if (!btn) return;
      const route = btn.getAttribute("data-filter-route");
      kioskState.currentRouteFilter = route || "__all__";
      $all(".route-pill").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      applyFilterAndRender();
    });
  }

  function flattenBoardsToOrders(json) {
    const boards = Array.isArray(json.boards) ? json.boards : [];
    const out = [];

    for (const b of boards) {
      const route = b.route || {};
      const routeId = route.id;
      const routeName = route.name || "";
      const routeColor = route.color || "#f1f3f5";
      const groups = b.groups || {};

      for (const st of Object.keys(groups)) {
        const arr = Array.isArray(groups[st]) ? groups[st] : [];
        for (const o of arr) {
          out.push({
            id: o.id,
            status: o.status || st,
            route_id: routeId,
            route_name: routeName,
            route_color: routeColor,
            customer_display: o.customer || "",
            customer_key: o.customer_key || "",
            preview: (o.raw_text || "").trim().split("\n")[0].slice(0, 140),
            notes_count: o.note_count || 0,
            issues_count: o.has_issues ? 1 : 0,
            attachment_count: o.attachment_count || 0,
            delivery_from_message: Boolean(o.delivery_from_message),
            planned_delivery_at: o.planned_delivery_at || null,
            group_key: o.group_key || "",
            group_seq: o.group_seq || 1,
            group_size: o.group_size || 1,
            delivery_label: o.delivery_label || "",
            raw_text: o.raw_text || "",
          });
        }
      }
    }

    out.sort((a, b) => {
      const ra = (a.route_name || "").toLowerCase();
      const rb = (b.route_name || "").toLowerCase();
      if (ra !== rb) return ra.localeCompare(rb);

      const sa = kioskState.statusRank[a.status] ?? 99;
      const sb = kioskState.statusRank[b.status] ?? 99;
      if (sa !== sb) return sa - sb;

      const ca = (a.customer_display || "").toLowerCase();
      const cb = (b.customer_display || "").toLowerCase();
      if (ca !== cb) return ca.localeCompare(cb);

      const ga = a.group_seq ?? 1;
      const gb = b.group_seq ?? 1;
      if (ga !== gb) return ga - gb;

      return (a.id ?? 0) - (b.id ?? 0);
    });

    return out;
  }

  function buildCardViewModels(flatOrders) {
    const byGroup = new Map();
    for (const o of flatOrders) {
      const gk = o.group_key || "";
      if (!byGroup.has(gk)) byGroup.set(gk, { seqTotal: o.group_size || 1, orders: [] });
      const g = byGroup.get(gk);
      g.orders.push(o);
      g.seqTotal = Math.max(g.seqTotal, o.group_size || 1);
    }

    const cards = [];
    for (const [gk, g] of byGroup.entries()) {
      const byStatus = new Map();
      for (const o of g.orders) {
        const st = o.status || "";
        if (!byStatus.has(st)) byStatus.set(st, []);
        byStatus.get(st).push(o);
      }

      for (const [st, arr] of byStatus.entries()) {
        const ordersSorted = [...arr].sort((a, b) => (a.group_seq ?? 1) - (b.group_seq ?? 1));
        const primary = pickPrimaryOrder(ordersSorted);
        const isGroup = ordersSorted.length > 1;

        cards.push({
          type: isGroup ? "group" : "single",
          status: st,
          group_key: gk,
          seq_total: g.seqTotal,
          orders: ordersSorted,
          primary,
          route_id: primary.route_id,
          route_name: primary.route_name,
          route_color: primary.route_color,
          customer_display: primary.customer_display,
        });
      }
    }

    cards.sort((a, b) => {
      const ra = (a.route_name || "").toLowerCase();
      const rb = (b.route_name || "").toLowerCase();
      if (ra !== rb) return ra.localeCompare(rb);

      const sa = kioskState.statusRank[a.status] ?? 99;
      const sb = kioskState.statusRank[b.status] ?? 99;
      if (sa !== sb) return sa - sb;

      const ca = (a.customer_display || "").toLowerCase();
      const cb = (b.customer_display || "").toLowerCase();
      if (ca !== cb) return ca.localeCompare(cb);

      const ga = a.primary.group_seq ?? 1;
      const gb = b.primary.group_seq ?? 1;
      return ga - gb;
    });

    return cards;
  }

  function updatePillsFromBoards(json) {
    const boards = Array.isArray(json.boards) ? json.boards : [];
    const totalsByRoute = new Map();
    let total = 0;

    for (const b of boards) {
      const route = b.route || {};
      const routeId = route.id;
      let count = 0;
      const groups = b.groups || {};
      for (const st of Object.keys(groups)) {
        const arr = Array.isArray(groups[st]) ? groups[st] : [];
        count += arr.length;
      }
      totalsByRoute.set(String(routeId), count);
      total += count;
    }

    const pillTotal = $("#pill-total");
    if (pillTotal) pillTotal.textContent = String(total);

    totalsByRoute.forEach((count, routeId) => {
      const pill = document.getElementById(`pill-route-${routeId}`);
      if (pill) pill.textContent = String(count);
    });
  }

  async function loadAndRender() {
    setNowText();

    try {
      const res = await fetch(API_ALL, { cache: "no-store" });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const json = await res.json();

      updatePillsFromBoards(json);
      const flat = flattenBoardsToOrders(json);
      kioskState.lastCards = buildCardViewModels(flat);
      applyFilterAndRender();
      window.KioskBoardTools?.syncSelection(kioskState.lastCards);
      recountColumnsFromDOM();
    } catch (err) {
      console.error("[kiosk_overview] load error", err);
      if (!document.querySelector(".kiosk-col__body .order-card")) {
        document.querySelectorAll(".kiosk-col__body").forEach((body) => {
          body.innerHTML = `<div class="kiosk-empty">Aggiornamento non disponibile</div>`;
        });
      }
    }
  }

  async function reparseDeliveries(options = {}) {
    const applyDefaults = Boolean(options.applyDefaults);
    const silent = Boolean(options.silent);
    const btn = $("#btn-reparse-deliveries");
    const oldText = btn ? btn.textContent : "";
    if (btn && !silent) {
      btn.disabled = true;
      btn.textContent = "Riprogrammo...";
    }

    try {
      const url = `${API_REPARSE_DELIVERIES}${applyDefaults ? "?apply_defaults=1" : ""}`;
      const res = await fetch(url, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        cache: "no-store",
      });
      const json = await res.json().catch(() => ({}));
      if (!res.ok || !json.ok) {
        throw new Error(json.error || `HTTP ${res.status}`);
      }

      await loadAndRender();
      const changed = Number(json.changed || 0);
      if (btn && !silent) {
        btn.textContent = changed ? `Riprogrammate: ${changed}` : "Nessuna modifica";
        window.setTimeout(() => {
          if (btn) btn.textContent = oldText || "Riprogramma";
        }, 2500);
      }
      return json;
    } catch (err) {
      console.error("[kiosk_overview] reparseDeliveries error", err);
      if (!silent) alert(`Errore riprogrammazione: ${String(err.message || err)}`);
      if (btn && !silent) btn.textContent = oldText || "Riprogramma";
      throw err;
    } finally {
      if (btn && !silent) btn.disabled = false;
    }
  }

  function setScheduleModeVisibility() {
    const mode = $("#scheduleMode") ? $("#scheduleMode").value : "once";
    const frequency = $("#scheduleFrequency") ? $("#scheduleFrequency").value : "weekly";
    document.querySelectorAll(".schedule-field").forEach((el) => {
      el.style.display = "none";
    });
    document.querySelectorAll(".schedule-field-frequency").forEach((el) => {
      el.style.display = mode === "period" || mode === "definitive" ? "" : "none";
    });
    document.querySelectorAll(".schedule-field-weekday").forEach((el) => {
      el.style.display = mode === "period" || mode === "definitive" ? "" : "none";
    });
    document.querySelectorAll(".schedule-field-second").forEach((el) => {
      el.style.display =
        (mode === "period" || mode === "definitive") && frequency === "twice_weekly" ? "" : "none";
    });
    document.querySelectorAll(".schedule-field-anchor").forEach((el) => {
      el.style.display = mode === "definitive" && frequency === "biweekly" ? "" : "none";
    });
    document.querySelectorAll(".schedule-field-once").forEach((el) => {
      el.style.display = mode === "once" ? "" : "none";
    });
    document.querySelectorAll(".schedule-field-period").forEach((el) => {
      el.style.display = mode === "period" ? "" : "none";
    });
  }

  function setRouteFormVisibility() {
    const frequency = $("#deliveryRouteFrequency") ? $("#deliveryRouteFrequency").value : "weekly";
    document.querySelectorAll(".route-second-field").forEach((el) => {
      el.style.display = frequency === "twice_weekly" ? "" : "none";
    });
    document.querySelectorAll(".route-anchor-field").forEach((el) => {
      el.style.display = frequency === "biweekly" ? "" : "none";
    });
  }

  function applySelectedRouteDefaults({ force = false } = {}) {
    const routeId = $("#scheduleRoute") ? Number($("#scheduleRoute").value) : null;
    const route = deliveryScheduleState.routes.find((r) => Number(r.id) === routeId);
    if (!route) return;

    const timeInput = $("#scheduleTargetTime");
    if (timeInput && (force || !timeInput.value)) timeInput.value = route.default_time || "";

    const weekdaySelect = $("#scheduleTargetWeekday");
    if (weekdaySelect && (force || weekdaySelect.value === "")) {
      const weekday = Number(route.default_weekday || 1);
      weekdaySelect.value = String(weekday >= 1 && weekday <= 7 ? weekday : 1);
    }

    const frequencySelect = $("#scheduleFrequency");
    if (frequencySelect && (force || !frequencySelect.value)) frequencySelect.value = route.frequency || "weekly";

    const secondWeekdaySelect = $("#scheduleSecondWeekday");
    if (secondWeekdaySelect && route.second_weekday && (force || !secondWeekdaySelect.value)) {
      secondWeekdaySelect.value = String(route.second_weekday);
    }

    const secondTimeInput = $("#scheduleSecondTime");
    if (secondTimeInput && route.second_time && (force || !secondTimeInput.value)) secondTimeInput.value = route.second_time;

    const anchorInput = $("#scheduleFrequencyAnchorDate");
    if (anchorInput && route.frequency_anchor_date && (force || !anchorInput.value)) anchorInput.value = route.frequency_anchor_date;

    setScheduleModeVisibility();
  }

  function formatScheduledDelivery(value) {
    if (!value) return "Non disponibile";
    const parsed = new Date(value);
    if (Number.isNaN(parsed.getTime())) return value;
    return parsed.toLocaleString("it-IT", {
      weekday: "short",
      day: "2-digit",
      month: "2-digit",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  }

  function showDeliveryRoutesOverview() {
    const overview = $("#deliveryRoutesOverview");
    const routeEditor = $("#deliveryRouteEditor");
    const variationEditor = $("#deliveryVariationEditor");
    if (overview) overview.hidden = false;
    if (routeEditor) routeEditor.hidden = true;
    if (variationEditor) variationEditor.hidden = true;
  }

  function showDeliveryRouteEditor(title) {
    const overview = $("#deliveryRoutesOverview");
    const routeEditor = $("#deliveryRouteEditor");
    const variationEditor = $("#deliveryVariationEditor");
    if (overview) overview.hidden = true;
    if (routeEditor) routeEditor.hidden = false;
    if (variationEditor) variationEditor.hidden = true;
    const titleEl = $("#deliveryRouteEditorTitle");
    if (titleEl) titleEl.textContent = title;
  }

  function renderDeliveryRulesForRoute(routeId) {
    const rulesBody = document.querySelector("#deliveryRulesTable tbody");
    if (!rulesBody) return;
    const routeRules = deliveryScheduleState.rules.filter((rule) => Number(rule.route_id) === Number(routeId));
    rulesBody.innerHTML = routeRules.length
      ? routeRules.map((r) => {
          const typeLabel = r.scope === "once" ? "Una volta" : "Periodo";
          const period = r.scope === "once"
            ? `${escapeHtml(r.source_date || "")} → ${escapeHtml(r.target_date || "")}`
            : `${escapeHtml(r.start_date || "")} → ${escapeHtml(r.end_date || "")}`;
          const delivery = r.scope === "once"
            ? `${escapeHtml(r.target_date || "")} ${escapeHtml(r.target_time || "")}`
            : `${escapeHtml(r.target_weekday_label || "")} ${escapeHtml(r.target_time || "")}`;
          const frequency = r.scope === "once"
            ? "Singola"
            : `${escapeHtml(r.frequency_label || "")}${r.frequency === "twice_weekly"
                ? ` · ${escapeHtml(r.second_weekday_label || "")} ${escapeHtml(r.second_time || "")}`
                : ""}`;
          return `<tr>
            <td data-label="Tipo">${typeLabel}</td>
            <td data-label="Periodo / data">${period}</td>
            <td data-label="Frequenza">${frequency}</td>
            <td data-label="Nuova consegna">${delivery}</td>
            <td data-label="Nota">${escapeHtml(r.note || "")}</td>
            <td class="text-end" data-label="Azioni"><button class="btn btn-sm btn-outline-danger" type="button" data-delete-rule="${r.id}">Elimina</button></td>
          </tr>`;
        }).join("")
      : `<tr><td colspan="6" class="text-muted">Nessuna variazione attiva per questo giro</td></tr>`;

    rulesBody.querySelectorAll("[data-delete-rule]").forEach((btn) => {
      btn.addEventListener("click", async () => deleteDeliveryScheduleRule(btn.getAttribute("data-delete-rule")));
    });
  }

  function openDeliveryVariationEditor(routeId) {
    const route = deliveryScheduleState.routes.find((item) => String(item.id) === String(routeId));
    if (!route) return;
    const form = $("#deliveryScheduleForm");
    if (form) form.reset();
    $("#scheduleRoute").value = String(route.id);
    $("#scheduleMode").value = "once";
    applySelectedRouteDefaults({ force: true });
    const sourceDate = (route.next_delivery_at || "").slice(0, 10);
    $("#scheduleSourceDate").value = sourceDate;
    $("#scheduleTargetDate").value = sourceDate;
    $("#deliveryVariationRouteName").textContent = route.name || "";
    renderDeliveryRulesForRoute(route.id);
    $("#deliveryRoutesOverview").hidden = true;
    $("#deliveryRouteEditor").hidden = true;
    $("#deliveryVariationEditor").hidden = false;
  }

  function renderDeliverySchedule(data) {
    deliveryScheduleState = {
      routes: Array.isArray(data.routes) ? data.routes : [],
      rules: Array.isArray(data.rules) ? data.rules : [],
      weekdays: Array.isArray(data.weekdays) ? data.weekdays : [],
      frequencies: Array.isArray(data.frequencies) ? data.frequencies : [],
    };

    const optionsFor = (items) => items.map((item) => `<option value="${item.value}">${escapeHtml(item.label)}</option>`).join("");
    const routeSelect = $("#scheduleRoute");
    if (routeSelect) routeSelect.innerHTML = deliveryScheduleState.routes.map((r) => `<option value="${r.id}">${escapeHtml(r.name)}</option>`).join("");
    ["scheduleTargetWeekday", "scheduleSecondWeekday", "deliveryRouteWeekday", "deliveryRouteSecondWeekday"].forEach((id) => {
      const select = document.getElementById(id);
      if (select) select.innerHTML = optionsFor(deliveryScheduleState.weekdays);
    });
    ["scheduleFrequency", "deliveryRouteFrequency"].forEach((id) => {
      const select = document.getElementById(id);
      if (select) select.innerHTML = optionsFor(deliveryScheduleState.frequencies);
    });

    const routeBody = document.querySelector("#deliveryRoutesTable tbody");
    if (routeBody) {
      routeBody.innerHTML = deliveryScheduleState.routes.length
        ? deliveryScheduleState.routes.map((r) => `<tr>
            <td data-label="Giro"><strong>${escapeHtml(r.name)}</strong></td>
            <td data-label="Frequenza">${escapeHtml(r.frequency_summary || r.frequency_label || "")}</td>
            <td data-label="Prossima consegna"><span class="delivery-next-date">${escapeHtml(formatScheduledDelivery(r.next_delivery_at))}</span></td>
            <td class="text-end" data-label="Azioni"><div class="delivery-route-actions">
              <button class="btn btn-sm btn-outline-info" type="button" data-edit-route="${r.id}">Ridefinisci</button>
              <button class="btn btn-sm btn-outline-secondary" type="button" data-vary-route="${r.id}">Varia</button>
              <a class="btn btn-sm btn-outline-primary" href="/registry/customer-routes?route_id=${encodeURIComponent(r.id)}">
                Gestisci clienti
              </a>
              <button class="btn btn-sm btn-outline-danger" type="button" data-delete-route="${r.id}">Elimina</button>
            </div></td>
          </tr>`).join("")
        : `<tr><td colspan="4" class="text-muted">Nessun giro configurato</td></tr>`;
      routeBody.querySelectorAll("[data-edit-route]").forEach((btn) => btn.addEventListener("click", () => editDeliveryRoute(btn.dataset.editRoute)));
      routeBody.querySelectorAll("[data-vary-route]").forEach((btn) => btn.addEventListener("click", () => openDeliveryVariationEditor(btn.dataset.varyRoute)));
      routeBody.querySelectorAll("[data-delete-route]").forEach((btn) => btn.addEventListener("click", () => deleteDeliveryRoute(btn.dataset.deleteRoute)));
    }

    setScheduleModeVisibility();
    setRouteFormVisibility();
  }

  async function loadDeliverySchedule() {
    const res = await fetch(API_DELIVERY_SCHEDULE, { cache: "no-store" });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    renderDeliverySchedule(data);
  }

  async function openDeliveryScheduleModal() {
    const modalEl = $("#deliveryScheduleModal");
    if (modalEl && window.bootstrap) {
      window.bootstrap.Modal.getOrCreateInstance(modalEl).show();
    }
    showDeliveryRoutesOverview();
    await loadDeliverySchedule();
  }

  async function saveDeliverySchedule(ev) {
    ev.preventDefault();

    const mode = $("#scheduleMode").value;
    const payload = {
      mode,
      route_id: Number($("#scheduleRoute").value),
      target_time: $("#scheduleTargetTime").value,
      frequency: $("#scheduleFrequency") ? $("#scheduleFrequency").value : "weekly",
      note: $("#scheduleNote").value,
    };

    if (mode === "once") {
      payload.source_date = $("#scheduleSourceDate").value;
      payload.target_date = $("#scheduleTargetDate").value;
    }
    if (mode === "period" || mode === "definitive") {
      payload.target_weekday = Number($("#scheduleTargetWeekday").value);
      if (payload.frequency === "twice_weekly") {
        payload.second_weekday = Number($("#scheduleSecondWeekday").value);
        payload.second_time = $("#scheduleSecondTime").value;
      }
      if (mode === "definitive" && payload.frequency === "biweekly") {
        payload.frequency_anchor_date = $("#scheduleFrequencyAnchorDate").value;
      }
    }
    if (mode === "period") {
      payload.start_date = $("#scheduleStartDate").value;
      payload.end_date = $("#scheduleEndDate").value;
    }

    const res = await fetch(API_DELIVERY_SCHEDULE, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
      cache: "no-store",
    });
    const json = await res.json().catch(() => ({}));
    if (!res.ok || !json.ok) {
      alert(`Errore salvataggio giro: ${escapeHtml(json.error || `HTTP ${res.status}`)}`);
      return;
    }

    ev.currentTarget.reset();
    await loadDeliverySchedule();
    await loadAndRender();
    showDeliveryRoutesOverview();
  }

  function resetDeliveryRouteForm() {
    const form = $("#deliveryRouteForm");
    if (form) form.reset();
    const idInput = $("#deliveryRouteId");
    if (idInput) idInput.value = "";
    const active = $("#deliveryRouteActive");
    if (active) active.checked = true;
    setRouteFormVisibility();
  }

  function editDeliveryRoute(routeId) {
    const route = deliveryScheduleState.routes.find((r) => String(r.id) === String(routeId));
    if (!route) return;
    $("#deliveryRouteId").value = String(route.id);
    $("#deliveryRouteName").value = route.name || "";
    $("#deliveryRouteSlack").value = route.slack_channel_id || "";
    $("#deliveryRouteWeekday").value = String(route.default_weekday || 1);
    $("#deliveryRouteTime").value = route.default_time || "";
    $("#deliveryRouteFrequency").value = route.frequency || "weekly";
    $("#deliveryRouteSecondWeekday").value = String(route.second_weekday || 1);
    $("#deliveryRouteSecondTime").value = route.second_time || "";
    $("#deliveryRouteAnchorDate").value = route.frequency_anchor_date || "";
    $("#deliveryRouteActive").checked = Boolean(route.is_active);
    setRouteFormVisibility();
    showDeliveryRouteEditor(`Ridefinisci giro: ${route.name || ""}`);
  }

  async function saveDeliveryRoute(ev) {
    ev.preventDefault();
    const routeId = $("#deliveryRouteId").value;
    const frequency = $("#deliveryRouteFrequency").value || "weekly";
    const payload = {
      name: $("#deliveryRouteName").value,
      slack_channel_id: $("#deliveryRouteSlack").value,
      default_weekday: Number($("#deliveryRouteWeekday").value),
      default_time: $("#deliveryRouteTime").value,
      frequency,
      is_active: $("#deliveryRouteActive").checked,
    };
    if (frequency === "twice_weekly") {
      payload.second_weekday = Number($("#deliveryRouteSecondWeekday").value);
      payload.second_time = $("#deliveryRouteSecondTime").value;
    }
    if (frequency === "biweekly") {
      payload.frequency_anchor_date = $("#deliveryRouteAnchorDate").value;
    }

    const url = routeId ? `${API_DELIVERY_ROUTES}/${routeId}` : API_DELIVERY_ROUTES;
    const res = await fetch(url, {
      method: routeId ? "PUT" : "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
      cache: "no-store",
    });
    const json = await res.json().catch(() => ({}));
    if (!res.ok || !json.ok) {
      alert(`Errore salvataggio giro: ${json.error || `HTTP ${res.status}`}`);
      return;
    }
    resetDeliveryRouteForm();
    await loadDeliverySchedule();
    await loadAndRender();
    showDeliveryRoutesOverview();
  }

  async function deleteDeliveryRoute(routeId) {
    if (!routeId) return;
    const route = deliveryScheduleState.routes.find((item) => String(item.id) === String(routeId));
    if (!window.confirm(`Eliminare il giro “${route ? route.name : "selezionato"}”?`)) return;
    const res = await fetch(`${API_DELIVERY_ROUTES}/${routeId}`, {
      method: "DELETE",
      cache: "no-store",
    });
    const json = await res.json().catch(() => ({}));
    if (!res.ok || !json.ok) {
      alert(`Errore eliminazione giro: ${json.error || `HTTP ${res.status}`}`);
      return;
    }
    resetDeliveryRouteForm();
    await loadDeliverySchedule();
    await reparseDeliveries({ applyDefaults: true, silent: true });
  }

  async function deleteDeliveryScheduleRule(ruleId) {
    const routeId = Number($("#scheduleRoute") ? $("#scheduleRoute").value : 0);
    if (!window.confirm("Eliminare questa variazione?")) return;
    const res = await fetch(`${API_DELIVERY_SCHEDULE}/${ruleId}`, {
      method: "DELETE",
      cache: "no-store",
    });
    const json = await res.json().catch(() => ({}));
    if (!res.ok || !json.ok) {
      alert(`Errore eliminazione variazione: ${escapeHtml(json.error || `HTTP ${res.status}`)}`);
      return;
    }
    await loadDeliverySchedule();
    await reparseDeliveries({ applyDefaults: true, silent: true });
    if (routeId) openDeliveryVariationEditor(routeId);
  }

  async function start() {
    hookFilters();

    const btn = $("#btn-refresh");
    if (btn) btn.addEventListener("click", loadAndRender);

    const newOrderButton = $("#btn-new-order");
    if (newOrderButton) newOrderButton.addEventListener("click", openNewOrderModal);

    const pageParams = new URLSearchParams(window.location.search);
    if (pageParams.get("new_order") === "1") {
      pageParams.delete("new_order");
      const cleanQuery = pageParams.toString();
      window.history.replaceState({}, "", `${window.location.pathname}${cleanQuery ? `?${cleanQuery}` : ""}${window.location.hash}`);
      // Usa la stessa funzione del pulsante "+" senza attendere il caricamento
      // della bacheca, che puo richiedere diversi secondi o fallire separatamente.
      void openNewOrderModal();
    }

    const newOrderDestination = $("#newOrderDestination");
    if (newOrderDestination) newOrderDestination.addEventListener("change", applyNewOrderDestinationDefault);

    const newOrderForm = $("#newOrderForm");

    const newOrderCustomerSearch = $("#newOrderCustomerSearch");
    if (newOrderCustomerSearch) {
      newOrderCustomerSearch.addEventListener("input", (ev) => {
        window.clearTimeout(newOrderCustomerSearchTimer);
        newOrderCustomerSearchTimer = window.setTimeout(() => {
          loadNewOrderCustomers(ev.target.value).catch((err) => {
            setNewOrderError(`Ricerca clienti non disponibile: ${String(err.message || err)}`);
          });
        }, 250);
      });
    }

    const newOrderModal = $("#newOrderModal");
    if (newOrderModal) {
      if (newOrderModal.parentElement !== document.body) document.body.appendChild(newOrderModal);
      const resetNewOrderSave = () => {
        const button = $("#newOrderSave");
        if (!button) return;
        button.disabled = false;
        button.innerHTML = '<i class="fa-solid fa-paper-plane me-1" aria-hidden="true"></i> Inserisci ordine';
      };
      newOrderModal.addEventListener("shown.bs.modal", () => {
        resetNewOrderSave();
        if (newOrderForm) newOrderForm.onsubmit = saveNewOrder;
      });
      newOrderModal.addEventListener("hidden.bs.modal", () => {
        if (newOrderForm) newOrderForm.onsubmit = null;
        resetNewOrderSave();
        window.clearTimeout(newOrderCustomerSearchTimer);
        newOrderCustomerRequest += 1;
        setNewOrderError();
      });
    }

    const reparseBtn = $("#btn-reparse-deliveries");
    if (reparseBtn) reparseBtn.addEventListener("click", reparseDeliveries);

    const scheduleBtn = $("#btn-delivery-schedule");
    if (scheduleBtn) scheduleBtn.addEventListener("click", openDeliveryScheduleModal);

    const scheduleMode = $("#scheduleMode");
    if (scheduleMode) scheduleMode.addEventListener("change", setScheduleModeVisibility);

    const scheduleFrequency = $("#scheduleFrequency");
    if (scheduleFrequency) scheduleFrequency.addEventListener("change", setScheduleModeVisibility);

    const routeFrequency = $("#deliveryRouteFrequency");
    if (routeFrequency) routeFrequency.addEventListener("change", setRouteFormVisibility);

    const routeForm = $("#deliveryRouteForm");
    if (routeForm) routeForm.addEventListener("submit", saveDeliveryRoute);

    const newRouteButton = $("#btnNewDeliveryRoute");
    if (newRouteButton) {
      newRouteButton.addEventListener("click", () => {
        resetDeliveryRouteForm();
        showDeliveryRouteEditor("Nuovo giro");
      });
    }

    document.querySelectorAll("[data-close-delivery-panel]").forEach((button) => {
      button.addEventListener("click", showDeliveryRoutesOverview);
    });

    const scheduleForm = $("#deliveryScheduleForm");
    if (scheduleForm) scheduleForm.addEventListener("submit", saveDeliverySchedule);

    const orderDeliveryForm = $("#orderDeliveryForm");
    if (orderDeliveryForm) orderDeliveryForm.addEventListener("submit", saveOrderDelivery);

    const orderCustomerForm = $("#orderCustomerForm");
    if (orderCustomerForm) orderCustomerForm.addEventListener("submit", saveOrderCustomer);

    const orderCustomerModal = $("#orderCustomerModal");
    if (orderCustomerModal) {
      orderCustomerModal.addEventListener("shown.bs.modal", () => {
        const saveButton = $("#orderCustomerSave");
        if (saveButton) {
          saveButton.disabled = false;
          saveButton.textContent = "Associa a cliente";
        }
      });
      orderCustomerModal.addEventListener("hidden.bs.modal", () => {
        window.clearTimeout(customerSearchTimer);
        customerSearchRequest += 1;
        if (orderCustomerForm) orderCustomerForm.reset();
        setOrderCustomerError();
      });
    }

    const orderCustomerSearch = $("#orderCustomerSearch");
    if (orderCustomerSearch) {
      orderCustomerSearch.addEventListener("input", (ev) => {
        window.clearTimeout(customerSearchTimer);
        customerSearchTimer = window.setTimeout(() => {
          loadOrderCustomers(ev.target.value).catch((err) => {
            setOrderCustomerError(`Ricerca clienti non disponibile: ${String(err.message || err)}`);
          });
        }, 250);
      });
    }

    window.KioskBoardTools?.init({reloadStatuses: loadStatuses, reloadOrders: loadAndRender, setStatus: setOrderStatus});
    await loadStatuses();
    await loadAndRender();

    if (refreshTimer) clearInterval(refreshTimer);
    refreshTimer = setInterval(async () => { await loadStatuses(); await loadAndRender(); }, 10000);
  }

  document.addEventListener("DOMContentLoaded", () => {
    setupCardHistory();
    start();
  });
})();
