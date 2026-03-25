/**
 * VeriScribe Theme Toggle
 *
 * Toggles the data-theme attribute between "light" and "dark",
 * persisting the user's choice to localStorage.
 */
(function () {
    "use strict";

    var STORAGE_KEY = "veriscribe-theme";
    var html = document.documentElement;
    var toggleBtn = document.getElementById("theme-toggle");

    // Restore saved theme
    var saved = localStorage.getItem(STORAGE_KEY);
    if (saved === "dark" || saved === "light") {
        html.setAttribute("data-theme", saved);
    }

    function updateLabel() {
        if (!toggleBtn) return;
        var current = html.getAttribute("data-theme") || "light";
        toggleBtn.textContent = current === "dark" ? "\u2600\uFE0F" : "\uD83C\uDF19";
        toggleBtn.setAttribute(
            "aria-label",
            current === "dark" ? "Switch to light theme" : "Switch to dark theme"
        );
    }

    if (toggleBtn) {
        updateLabel();

        toggleBtn.addEventListener("click", function () {
            var current = html.getAttribute("data-theme") || "light";
            var next = current === "dark" ? "light" : "dark";
            html.setAttribute("data-theme", next);
            localStorage.setItem(STORAGE_KEY, next);
            updateLabel();
        });
    }
})();
