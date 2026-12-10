(function () {
  const root = document.documentElement;
  const toggle = document.getElementById("themeToggle");

  function syncIcon() {
    if (!toggle) return;
    const dark = root.getAttribute("data-bs-theme") === "dark";
    const icon = toggle.querySelector("i");
    if (icon) icon.className = dark ? "bi bi-sun" : "bi bi-moon-stars";
    toggle.setAttribute("aria-label", dark ? "切换到浅色模式" : "切换到深色模式");
  }

  if (toggle) {
    toggle.addEventListener("click", function () {
      const next = root.getAttribute("data-bs-theme") === "dark" ? "light" : "dark";
      root.setAttribute("data-bs-theme", next);
      localStorage.setItem("theme", next);
      syncIcon();
    });
  }

  document.addEventListener("keydown", function (event) {
    if (event.key === "/" && !/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)) {
      const input = document.querySelector("[data-search-input]");
      if (input) {
        event.preventDefault();
        input.focus();
      }
    }
  });

  // 预览环境常以 iframe 打开页面，此时新标签可能被沙箱拦截，改为当前标签跳转
  document.addEventListener("click", function (event) {
    const link = event.target.closest('a[data-visit-link][target="_blank"]');
    if (link && window.self !== window.top) {
      event.preventDefault();
      window.location.href = link.href;
    }
  });

  // 复制站点原始地址，作为无法跳转时的兜底
  function fallbackCopy(text, done) {
    const textarea = document.createElement("textarea");
    textarea.value = text;
    textarea.style.position = "fixed";
    textarea.style.opacity = "0";
    document.body.appendChild(textarea);
    textarea.select();
    try {
      document.execCommand("copy");
      done();
    } finally {
      document.body.removeChild(textarea);
    }
  }

  document.querySelectorAll("[data-copy-url]").forEach(function (button) {
    button.addEventListener("click", function () {
      const url = button.getAttribute("data-copy-url");
      const original = button.innerHTML;
      const done = function () {
        button.innerHTML = '<i class="bi bi-check2"></i> 已复制';
        setTimeout(function () {
          button.innerHTML = original;
        }, 1500);
      };
      if (navigator.clipboard && window.isSecureContext) {
        navigator.clipboard.writeText(url).then(done).catch(function () {
          fallbackCopy(url, done);
        });
      } else {
        fallbackCopy(url, done);
      }
    });
  });

  syncIcon();
})();
