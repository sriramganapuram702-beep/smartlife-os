/* Authenticated App Shell: Sidebar, Global Search (Ctrl+K), Notification Center, Auth-Gated AI Chatbot */
(function () {
  document.addEventListener("DOMContentLoaded", function () {
    const shell = document.getElementById("sl-app-shell");
    const collapseBtn = document.getElementById("sl-sidebar-toggle");
    const mobileBtn = document.getElementById("sl-mobile-menu-btn");

    if (collapseBtn && shell) {
      if (localStorage.getItem("sl_sidebar_collapsed") === "1") {
        shell.classList.add("sidebar-collapsed");
      }
      collapseBtn.addEventListener("click", () => {
        shell.classList.toggle("sidebar-collapsed");
        localStorage.setItem("sl_sidebar_collapsed", shell.classList.contains("sidebar-collapsed") ? "1" : "0");
      });
    }

    if (mobileBtn && shell) {
      mobileBtn.addEventListener("click", () => {
        shell.classList.toggle("mobile-sidebar-open");
      });
    }

    // Global Search Modal + Ctrl+K
    const searchModalEl = document.getElementById("slGlobalSearchModal");
    const searchInput = document.getElementById("slGlobalSearchInput");
    const searchResults = document.getElementById("slGlobalSearchResults");
    if (searchModalEl && searchInput) {
      const searchModal = new bootstrap.Modal(searchModalEl);
      document.getElementById("slGlobalSearchBtn")?.addEventListener("click", () => {
        searchModal.show();
        setTimeout(() => searchInput.focus(), 200);
      });
      document.addEventListener("keydown", (e) => {
        if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
          e.preventDefault();
          searchModal.show();
          setTimeout(() => searchInput.focus(), 200);
        }
      });

      let timer = null;
      searchInput.addEventListener("input", () => {
        clearTimeout(timer);
        const q = searchInput.value.trim();
        if (q.length < 2) {
          searchResults.innerHTML = '<div class="text-muted small py-3 text-center">Type at least 2 characters to search across tasks, subjects, goals, habits, meals, journal, and reminders.</div>';
          return;
        }
        timer = setTimeout(async () => {
          const { ok, data } = await window.SmartLife.apiFetch(`/api/search?q=${encodeURIComponent(q)}`);
          if (!ok || !data.results || !data.results.length) {
            searchResults.innerHTML = '<div class="text-muted small py-3 text-center">No matching records found.</div>';
            return;
          }
          searchResults.innerHTML = data.results
            .map(
              (r) => `
              <a href="${r.url}" class="list-group-item list-group-item-action d-flex justify-content-between align-items-center">
                <div>
                  <span class="badge bg-primary-subtle text-primary me-2">${r.type}</span>
                  <strong>${r.title}</strong>
                </div>
                <span class="text-muted small">${r.meta || ""}</span>
              </a>`
            )
            .join("");
        }, 220);
      });
    }

    // Notification Center Loader
    const notifBtn = document.getElementById("slNotifBtn");
    const notifList = document.getElementById("slNotifList");
    const notifBadge = document.getElementById("slNotifBadge");
    async function refreshNotifications() {
      if (!notifList) return;
      const { ok, data } = await window.SmartLife.apiFetch("/api/notifications");
      if (!ok) return;
      if (notifBadge) {
        notifBadge.textContent = data.unread_count || 0;
        notifBadge.style.display = data.unread_count > 0 ? "inline-block" : "none";
      }
      if (!data.notifications || !data.notifications.length) {
        notifList.innerHTML = '<div class="p-3 text-center text-muted small">All caught up — no notifications yet.</div>';
        return;
      }
      notifList.innerHTML = data.notifications
        .map(
          (n) => `
        <a href="${n.link_url || "/reminders"}" class="dropdown-item py-2 border-bottom text-wrap">
          <div class="d-flex justify-content-between">
            <strong class="small">${n.title}</strong>
            <span class="text-muted" style="font-size:0.7rem;">${n.created_at}</span>
          </div>
          <div class="text-muted small">${n.message}</div>
        </a>`
        )
        .join("");
    }
    notifBtn?.addEventListener("click", refreshNotifications);
    document.getElementById("slMarkNotifsRead")?.addEventListener("click", async (e) => {
      e.preventDefault();
      await window.SmartLife.apiFetch("/api/notifications/mark-read", { method: "POST" });
      refreshNotifications();
    });

    // Auth-gated Floating AI Assistant Chatbot
    const aiFab = document.getElementById("slAiFab");
    const aiDrawer = document.getElementById("slAiDrawer");
    const aiClose = document.getElementById("slAiClose");
    const aiForm = document.getElementById("slAiForm");
    const aiInput = document.getElementById("slAiInput");
    const aiMessages = document.getElementById("slAiMessages");

    if (aiFab && aiDrawer) {
      aiFab.addEventListener("click", () => aiDrawer.classList.toggle("open"));
      aiClose?.addEventListener("click", () => aiDrawer.classList.remove("open"));

      async function sendAiPrompt(text) {
        const uDiv = document.createElement("div");
        uDiv.className = "sl-ai-msg user";
        uDiv.textContent = text;
        aiMessages.appendChild(uDiv);

        const bDiv = document.createElement("div");
        bDiv.className = "sl-ai-msg bot";
        bDiv.textContent = "Analyzing your schedule & live stats...";
        aiMessages.appendChild(bDiv);
        aiMessages.scrollTop = aiMessages.scrollHeight;

        const { ok, data } = await window.SmartLife.apiFetch("/ai/api/chat", {
          method: "POST",
          body: JSON.stringify({ message: text, date: window.SmartLife.getLocalDate() }),
        });
        bDiv.textContent = ok && data.reply ? data.reply : "Could not reach assistant right now.";
        aiMessages.scrollTop = aiMessages.scrollHeight;
      }

      aiForm?.addEventListener("submit", (e) => {
        e.preventDefault();
        const val = aiInput.value.trim();
        if (!val) return;
        aiInput.value = "";
        sendAiPrompt(val);
      });

      document.querySelectorAll(".sl-ai-quick").forEach((btn) => {
        btn.addEventListener("click", () => sendAiPrompt(btn.dataset.prompt));
      });
    }
  });
})();
