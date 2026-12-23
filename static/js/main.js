// ResumeIQ — Lightweight, dependency-free interactivity helpers

document.addEventListener("DOMContentLoaded", () => {
  if (window.lucide) {
    lucide.createIcons();
  }

  // Mobile sidebar toggle
  const sidebar = document.querySelector(".sidebar");
  const backdrop = document.querySelector(".sidebar-backdrop");
  const menuBtn = document.querySelector("[data-sidebar-toggle]");
  if (menuBtn && sidebar && backdrop) {
    const toggle = () => {
      sidebar.classList.toggle("open");
      backdrop.classList.toggle("open");
    };
    menuBtn.addEventListener("click", toggle);
    backdrop.addEventListener("click", toggle);
  }

  // Dismiss flash messages
  document.querySelectorAll("[data-dismiss]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const box = btn.closest(".flash");
      if (box) box.remove();
    });
  });

  // Copy-to-clipboard buttons (tracking links, SHA-256 hashes, etc.)
  document.querySelectorAll("[data-copy]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const value = btn.getAttribute("data-copy");
      if (!value) return;
      try {
        await navigator.clipboard.writeText(value);
      } catch {
        const ta = document.createElement("textarea");
        ta.value = value;
        document.body.appendChild(ta);
        ta.select();
        document.execCommand("copy");
        ta.remove();
      }
      const orig = btn.innerHTML;
      btn.textContent = "Copied!";
      setTimeout(() => {
        btn.innerHTML = orig;
        if (window.lucide) lucide.createIcons();
      }, 1800);
    });
  });

  // Password visibility toggle
  document.querySelectorAll("[data-pw-toggle]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const input = document.getElementById(btn.getAttribute("data-pw-toggle"));
      if (!input) return;
      input.type = input.type === "password" ? "text" : "password";
    });
  });

  // Tab switcher
  document.querySelectorAll("[data-tabs]").forEach((container) => {
    const buttons = container.querySelectorAll("[data-tab]");
    const panels = container.querySelectorAll("[data-tab-panel]");
    buttons.forEach((btn) => {
      btn.addEventListener("click", () => {
        const target = btn.getAttribute("data-tab");
        buttons.forEach((b) => b.classList.toggle("active", b === btn));
        panels.forEach((p) => p.classList.toggle("active", p.getAttribute("data-tab-panel") === target));
      });
    });
  });

  // Resume Builder: Insert section templates & word counter
  const editor = document.getElementById("content");
  const wordCounter = document.getElementById("word-counter");
  if (editor) {
    const updateCount = () => {
      if (!wordCounter) return;
      const words = editor.value.trim() ? editor.value.trim().split(/\s+/).length : 0;
      wordCounter.textContent = `${words} words · ${editor.value.length} chars`;
    };
    editor.addEventListener("input", updateCount);
    updateCount();

    document.querySelectorAll("[data-insert-section]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const section = btn.getAttribute("data-insert-section");
        const snippet = `\n\n# ${section}\n- `;
        const start = editor.selectionStart || editor.value.length;
        const before = editor.value.slice(0, start);
        const after = editor.value.slice(start);
        editor.value = before + snippet + after;
        editor.focus();
        editor.selectionStart = editor.selectionEnd = start + snippet.length;
        updateCount();
      });
    });
  }

  // Resume Builder: Evidence filter pills
  document.querySelectorAll("[data-evidence-filter]").forEach((pill) => {
    pill.addEventListener("click", () => {
      const filter = pill.getAttribute("data-evidence-filter");
      document.querySelectorAll("[data-evidence-filter]").forEach((p) => p.classList.toggle("active", p === pill));
      document.querySelectorAll("[data-evidence-label]").forEach((item) => {
        const label = item.getAttribute("data-evidence-label");
        item.style.display = filter === "all" || label === filter ? "flex" : "none";
      });
    });
  });

  // GitHub: Live repo search & select all / clear
  const repoSearch = document.getElementById("repo-search");
  if (repoSearch) {
    repoSearch.addEventListener("input", () => {
      const q = repoSearch.value.trim().toLowerCase();
      document.querySelectorAll("[data-repo-card]").forEach((card) => {
        const hay = card.getAttribute("data-repo-search") || "";
        card.style.display = !q || hay.includes(q) ? "" : "none";
      });
    });
  }
  const selectAllBtn = document.getElementById("select-all-repos");
  const clearAllBtn = document.getElementById("clear-all-repos");
  if (selectAllBtn) {
    selectAllBtn.addEventListener("click", () => {
      document.querySelectorAll("[data-repo-checkbox]").forEach((cb) => {
        if (cb.closest("[data-repo-card]").style.display !== "none") cb.checked = true;
      });
    });
  }
  if (clearAllBtn) {
    clearAllBtn.addEventListener("click", () => {
      document.querySelectorAll("[data-repo-checkbox]").forEach((cb) => { cb.checked = false; });
    });
  }

  // GitHub sync loading state
  document.querySelectorAll("form[data-sync-form]").forEach((form) => {
    form.addEventListener("submit", () => {
      const btn = form.querySelector("button[type='submit']");
      if (btn && form.checkValidity()) {
        btn.disabled = true;
        btn.textContent = "Syncing repositories...";
      }
    });
  });
});
