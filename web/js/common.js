/**
 * Shared navigation and UI utilities for Customer Product Review Search.
 * Strictly frontend-only: handles mobile nav toggle and URL query helpers.
 */
(function () {
  "use strict";

  function initMobileNav() {
    var toggleBtn = document.getElementById("nav-toggle-btn");
    var navList = document.getElementById("primary-nav-list");
    if (!toggleBtn || !navList) {
      return;
    }

    toggleBtn.addEventListener("click", function () {
      var isOpen = navList.classList.toggle("is-open");
      toggleBtn.setAttribute("aria-expanded", String(isOpen));
    });
  }

  document.addEventListener("DOMContentLoaded", initMobileNav);
})();
