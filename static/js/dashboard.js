(function () {
  const body = document.body;
  const toggle = document.getElementById("sidebarToggle");
  const overlay = document.getElementById("sidebarOverlay");

  if (toggle) {
    toggle.addEventListener("click", function () {
      body.classList.toggle("sidebar-open");
    });
  }
  if (overlay) {
    overlay.addEventListener("click", function () {
      body.classList.remove("sidebar-open");
    });
  }

  document.querySelectorAll("form[data-confirm]").forEach(function (form) {
    form.addEventListener("submit", function (event) {
      const message = form.getAttribute("data-confirm") || "确认执行此操作？";
      if (!window.confirm(message)) {
        event.preventDefault();
      }
    });
  });

  const checkAll = document.getElementById("checkAll");
  if (checkAll) {
    checkAll.addEventListener("change", function () {
      document.querySelectorAll(".row-check").forEach(function (item) {
        item.checked = checkAll.checked;
      });
    });
  }
})();
