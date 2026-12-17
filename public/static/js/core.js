/* SmartLife OS Core Helpers: Local Dates, CSRF Fetch, Theme Toggle, Dual-Tier Persistence */
(function () {
  window.SmartLife = window.SmartLife || {};

  // Always compute YYYY-MM-DD in the user's LOCAL timezone (never UTC off-by-one)
  window.SmartLife.getLocalDate = function () {
    const now = new Date();
    const y = now.getFullYear();
    const m = String(now.getMonth() + 1).padStart(2, "0");
    const d = String(now.getDate()).padStart(2, "0");
    return `${y}-${m}-${d}`;
  };

  window.SmartLife.getCsrfToken = function () {
    const meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute("content") : "";
  };

  window.SmartLife.apiFetch = async function (url, options = {}) {
    const headers = Object.assign(
      {
        "Content-Type": "application/json",
        "X-Requested-With": "fetch",
        "X-Local-Date": window.SmartLife.getLocalDate(),
        "X-CSRFToken": window.SmartLife.getCsrfToken(),
      },
      options.headers || {}
    );
    const resp = await fetch(url, Object.assign({}, options, { headers, credentials: "same-origin" }));
    const data = await resp.json().catch(() => ({}));
    return { ok: resp.ok, status: resp.status, data };
  };

  window.SmartLife.showToast = function (message, type = "info") {
    let container = document.getElementById("sl-toast-container");
    if (!container) {
      container = document.createElement("div");
      container.id = "sl-toast-container";
      container.className = "position-fixed top-0 end-0 p-3";
      container.style.zIndex = "1080";
      document.body.appendChild(container);
    }
    const toastEl = document.createElement("div");
    toastEl.className = `alert alert-${type} shadow-sm mb-2 py-2 px-3 d-flex align-items-center justify-content-between gap-3`;
    toastEl.style.minWidth = "260px";
    toastEl.innerHTML = `<span>${message}</span><button type="button" class="btn-close btn-sm" aria-label="Close"></button>`;
    toastEl.querySelector(".btn-close").onclick = () => toastEl.remove();
    container.appendChild(toastEl);
    setTimeout(() => toastEl.remove(), 4500);
  };

  window.SmartLife.toggleTheme = async function () {
    const root = document.documentElement;
    const next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
    root.setAttribute("data-theme", next);
    localStorage.setItem("sl_theme", next);
    try {
      await window.SmartLife.apiFetch("/settings/api/theme", {
        method: "POST",
        body: JSON.stringify({ theme: next }),
      });
    } catch (_) {}
  };

  // Dual-Tier Persistence & Auto-Hydration keyed deterministically by userId
  window.SmartLife.hydrateSync = async function () {
    const userMeta = document.querySelector('meta[name="sl-user-id"]');
    if (!userMeta) return;
    const userId = userMeta.getAttribute("content");
    if (!userId) return;

    const storageKey = `sl_state_${userId}`;
    const res = await window.SmartLife.apiFetch("/api/sync/hydrate", { method: "GET" });
    if (res.ok && res.data && res.data.ok) {
      const merged = {
        user_id: userId,
        local_date: res.data.local_date,
        profile: res.data.profile,
        today: res.data.today,
        snapshot: res.data.snapshot || {},
        synced_at: new Date().toISOString(),
      };
      localStorage.setItem(storageKey, JSON.stringify(merged));
    }
  };

  window.SmartLife.patchSyncState = async function (patchObj) {
    const userMeta = document.querySelector('meta[name="sl-user-id"]');
    if (!userMeta) return;
    const userId = userMeta.getAttribute("content");
    const storageKey = `sl_state_${userId}`;
    try {
      const existing = JSON.parse(localStorage.getItem(storageKey) || "{}");
      existing.snapshot = Object.assign({}, existing.snapshot || {}, patchObj);
      localStorage.setItem(storageKey, JSON.stringify(existing));
    } catch (_) {}
    await window.SmartLife.apiFetch("/api/sync/state", {
      method: "POST",
      body: JSON.stringify({ patch: patchObj }),
    });
  };

  document.addEventListener("DOMContentLoaded", function () {
    // Register PWA Service Worker
    if ("serviceWorker" in navigator) {
      navigator.serviceWorker.register("/sw.js").catch(() => {});
    }
    // Auto-hydrate authenticated dual-tier state
    window.SmartLife.hydrateSync().catch(() => {});
  });
})();
