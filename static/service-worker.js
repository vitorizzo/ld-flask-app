const CACHE_NAME = "ldapp-cache-v37";
const MAX_PUSH_AGE_MS = 10 * 60 * 1000;

function supportedNotificationActions(actions) {
  if (!Array.isArray(actions)) return [];
  const maxActions =
    typeof Notification !== "undefined" && typeof Notification.maxActions === "number"
      ? Notification.maxActions
      : 2;
  if (maxActions <= 0) return [];
  return actions.slice(0, maxActions);
}

function notificationUrl(data) {
  return new URL((data && data.url) || "/", self.location.origin).href;
}

function openOrFocusUrl(targetUrl) {
  return clients.matchAll({ type: "window", includeUncontrolled: true }).then((clientList) => {
    for (const client of clientList) {
      if ("focus" in client) {
        client.navigate(targetUrl);
        return client.focus();
      }
    }
    if (clients.openWindow) return clients.openWindow(targetUrl);
    return undefined;
  });
}

function updateOrderStatus(orderId, status) {
  if (!orderId || !status) return Promise.reject(new Error("Azione ordine non valida"));
  return fetch(`/route-orders/api/orders/${orderId}/status`, {
    method: "POST",
    credentials: "same-origin",
    headers: { "Content-Type": "application/json", Accept: "application/json" },
    body: JSON.stringify({ status }),
  }).then((response) => {
    if (!response.ok) throw new Error(`Aggiornamento stato fallito: ${response.status}`);
    return response.json();
  });
}

async function handleShareTargetRequest(request) {
  try {
    const formData = await request.formData();
    const response = await fetch("/pwa/share", {
      method: "POST",
      credentials: "include",
      cache: "no-store",
      headers: {
        Accept: "application/json",
        "X-LDApp-Share-Worker": "1",
      },
      body: formData,
    });
    const payload = await response.json().catch(() => ({}));
    if (!response.ok || !payload.redirect_url) {
      const detail = payload.error || `Risposta server non valida (${response.status})`;
      return new Response(`LDApp non ha potuto importare il contatto.\n\n${detail}`, {
        status: response.ok ? 502 : response.status,
        headers: { "Content-Type": "text/plain; charset=utf-8", "Cache-Control": "no-store" },
      });
    }
    return Response.redirect(new URL(payload.redirect_url, self.location.origin).href, 303);
  } catch (error) {
    return new Response(`LDApp non ha potuto ricevere il contatto.\n\n${error && error.message ? error.message : "Errore Web Share Target"}`, {
      status: 502,
      headers: { "Content-Type": "text/plain; charset=utf-8", "Cache-Control": "no-store" },
    });
  }
}

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => {
      return cache.addAll([
        "/",
        "/static/css/style.css?v=20260628-mobile-home-10",
        "/static/css/context_tabs.css?v=20260628-mobile-home-10",
        "/static/css/task_status.css?v=20260628-mobile-home-10",
        "/static/js/menu.js?v=20260628-mobile-home-10",
        "/static/images/loghi_azienda/logo-ldenoteca-bianco.png",
        "/static/icons/icon-192.png",
        "/static/icons/icon-512.png",
      ]);
    })
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) =>
        Promise.all(keys.map((key) => (key !== CACHE_NAME ? caches.delete(key) : undefined)))
      )
      .then(() => self.clients.claim())
      .then(() => clients.matchAll({ type: "window", includeUncontrolled: true }))
      .then((clientList) => {
        clientList.forEach((client) => {
          client.postMessage({ type: "LDAPP_SW_ACTIVATED", cacheName: CACHE_NAME });
        });
      })
  );
});

self.addEventListener("message", (event) => {
  if (event.data && event.data.type === "SKIP_WAITING") {
    self.skipWaiting();
  }
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  const url = new URL(req.url);

  // Il Web Share Target apre l'app con una navigazione POST. Il worker
  // estrae il multipart, lo consegna al server e restituisce ad Android una
  // singola navigazione 303 verso la pagina GET ricevuta come JSON.
  if (req.method === "POST" && url.origin === self.location.origin && url.pathname === "/pwa/share") {
    event.respondWith(handleShareTargetRequest(req));
    return;
  }

  // Solo GET
  if (req.method !== "GET") return;

  // ✅ Non cache-are roba non HTTP(S) (chrome-extension, data, blob, ecc.)
  if (url.protocol !== "http:" && url.protocol !== "https:") return;

  // API interne e manifest: sempre rete, mai cache forzata
  if (url.pathname === '/developer/cocktails' || url.pathname.startsWith('/developer/cocktails/') || url.pathname === '/developer/etichette' || url.pathname.startsWith('/developer/etichette/')) {
    event.respondWith(fetch(req, { cache: 'no-store' }).catch(() => new Response(
      'Connessione necessaria per consultare questa funzione.',
      { status: 503, headers: { 'Content-Type': 'text/plain; charset=utf-8', 'Cache-Control': 'no-store' } }
    )));
    return;
  }
  if (url.pathname === '/developer/utility/articoli-non-gestionale' || url.pathname.startsWith('/developer/utility/articoli-non-gestionale/')) {
    event.respondWith(fetch(req, { cache: 'no-store' }).catch(() => new Response(
      'Connessione necessaria per verificare e gestire gli articoli.',
      { status: 503, headers: { 'Content-Type': 'text/plain; charset=utf-8', 'Cache-Control': 'no-store' } }
    )));
    return;
  }
  if (url.pathname === '/developer/prezzi-rapidi' || url.pathname.startsWith('/developer/prezzi-rapidi/') || url.pathname === '/search/prezzi-rapidi' || url.pathname.startsWith('/search/prezzi-rapidi/')) {
    event.respondWith(fetch(req, { cache: 'no-store' }).catch(() => new Response(
      'Connessione necessaria per consultare i prezzi aggiornati.',
      { status: 503, headers: { 'Content-Type': 'text/plain; charset=utf-8', 'Cache-Control': 'no-store' } }
    )));
    return;
  }
  if (['/settings/import_conflicts','/settings/next_conflict','/settings/resolve_conflict','/settings/deduplicate_conflicts'].includes(url.pathname) || url.pathname === '/supplier-orders' || url.pathname.startsWith('/supplier-orders/') || url.pathname === "/activities" || url.pathname.startsWith("/activities/") || url.pathname === '/kiosk/api/order-history' || /^\/holiday-orders\/api\/board\/cards\/\d+\/history$/.test(url.pathname)) {
    // Role-protected work and photos must never be served from another login's
    // offline cache, including when the network is unavailable.
    event.respondWith(fetch(req, { cache: "no-store" }).catch(() => new Response(
      "Connessione necessaria per consultare questa pagina.",
      { status: 503, headers: { "Content-Type": "text/plain; charset=utf-8", "Cache-Control": "no-store" } }
    )));
    return;
  }
  if (url.pathname.startsWith("/trello/") || url.pathname.startsWith("/pwa/") || url.pathname.endsWith("/manifest.json") || url.pathname.endsWith("/quick-prices-manifest.json") || url.pathname.endsWith("/app-version.json")) {
    event.respondWith(
      fetch(req, { cache: "no-store" }).catch(() => caches.match(req))
    );
    return;
  }

  // Network-first globale con fallback cache
  event.respondWith(
    fetch(req)
      .then((res) => {
        if (!res || res.status !== 200 || res.type === "opaque") return res;
        const copy = res.clone();
        caches.open(CACHE_NAME).then((cache) => cache.put(req, copy));
        return res;
      })
      .catch(() => caches.match(req))
  );
});

self.addEventListener("push", (event) => {
  let data = {};
  try {
    data = event.data ? event.data.json() : {};
  } catch (err) {
    data = { title: "LDApp", body: event.data ? event.data.text() : "" };
  }

  if (data.sent_at) {
    const sentAtMs = Date.parse(data.sent_at);
    if (Number.isFinite(sentAtMs) && Date.now() - sentAtMs > MAX_PUSH_AGE_MS) {
      return;
    }
  }

  const title = data.title || "LDApp";
  const options = {
    body: data.body || "",
    icon: data.icon || "/static/icons/icon-192.png",
    badge: data.badge || "/static/icons/icon-192.png",
    tag: data.tag || data.notification_id || undefined,
    renotify: Boolean(data.renotify),
    timestamp: data.sent_at ? Date.parse(data.sent_at) : Date.now(),
    actions: supportedNotificationActions(data.actions),
    data: {
      url: data.url || "/",
      notification_id: data.notification_id || null,
      sent_at: data.sent_at || null,
      category: data.category || null,
      order_id: data.order_id || null,
      order_status: data.order_status || null,
      action_urls: data.action_urls || null,
      badge: data.badge || null,
      icon: data.icon || null,
    },
  };

  event.waitUntil(
    self.registration.showNotification(title, options).catch(() => {
      const fallbackOptions = {
        body: data.body || "",
        icon: "/static/icons/icon-192.png",
        badge: "/static/icons/icon-192.png",
        tag: data.tag || data.notification_id || undefined,
        data: options.data,
      };
      return self.registration.showNotification(title, fallbackOptions);
    })
  );
});

self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  const data = event.notification.data || {};
  const targetUrl = notificationUrl(data);
  const action = event.action || "default";
  const actionUrl =
    data.action_urls && typeof data.action_urls === "object" && data.action_urls[action]
      ? new URL(data.action_urls[action], self.location.origin).href
      : targetUrl;

  if (action.startsWith("status:")) {
    const status = action.slice("status:".length);
    event.waitUntil(
      updateOrderStatus(data.order_id, status)
        .then(() => openOrFocusUrl(targetUrl))
        .catch(() => openOrFocusUrl(targetUrl))
    );
    return;
  }

  event.waitUntil(openOrFocusUrl(actionUrl));
});
