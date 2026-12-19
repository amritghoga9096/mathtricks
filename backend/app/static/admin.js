/* Admin UI helpers — CSP-safe (D-167).
 *
 * `script-src 'self'` forbids inline handlers, so the old
 * `onsubmit="return confirm(...)"` attributes were silently doing nothing:
 * the browser blocked the handler and the form submitted unconfirmed.
 * Everything here listens from outside instead.
 */
(function () {
  "use strict";

  // Confirmation popups: any [data-confirm] element (form or button).
  document.addEventListener(
    "submit",
    function (event) {
      var form = event.target;
      var message = form.getAttribute && form.getAttribute("data-confirm");
      if (message && !window.confirm(message)) {
        event.preventDefault();
      }
    },
    true
  );

  document.addEventListener(
    "click",
    function (event) {
      var el = event.target.closest && event.target.closest("[data-confirm]");
      if (!el || el.tagName === "FORM") return; // forms confirm on submit
      var message = el.getAttribute("data-confirm");
      if (message && !window.confirm(message)) {
        event.preventDefault();
        event.stopPropagation();
      }
    },
    true
  );

  // Auto-submitting selects (org switcher).
  document.addEventListener("change", function (event) {
    var el = event.target;
    if (!el.hasAttribute) return;
    if (el.hasAttribute("data-submit-on-change") && el.form) {
      el.form.submit();
      return;
    }
    // Show/hide form sections driven by a select value.
    if (el.hasAttribute("data-show-map")) {
      var map;
      try {
        map = JSON.parse(el.getAttribute("data-show-map"));
      } catch (err) {
        map = null;
      }
      if (map) {
        Object.keys(map).forEach(function (when) {
          map[when].forEach(function (id) {
            var box = document.getElementById(id);
            if (box) box.style.display = el.value === when ? "block" : "none";
          });
        });
      }
      return;
    }
    // Reward type switch: retarget the form action before it submits.
    if (el.hasAttribute("data-action-else") && el.form) {
      var key = el.getAttribute("data-action-key");
      el.form.action =
        el.value === key
          ? el.getAttribute("data-action-match")
          : el.getAttribute("data-action-else");
    }
  });

  // Quick-fill buttons (reward condition presets).
  document.addEventListener("click", function (event) {
    var el = event.target.closest && event.target.closest("[data-set-target]");
    if (!el) return;
    var target = document.getElementById(el.getAttribute("data-set-target"));
    if (target) target.value = el.getAttribute("data-set-value");
  });

  // Mobile sidebar toggle (the sidebar is `hidden md:flex` by default).
  document.addEventListener("click", function (event) {
    var btn = event.target.closest && event.target.closest("[data-sidebar-toggle]");
    if (!btn) return;
    var sidebar = document.getElementById("admin-sidebar");
    if (!sidebar) return;
    var hidden = sidebar.classList.toggle("hidden");
    btn.setAttribute("aria-expanded", hidden ? "false" : "true");
  });
})();
