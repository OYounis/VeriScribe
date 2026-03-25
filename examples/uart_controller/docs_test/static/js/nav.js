/**
 * VeriScribe Sidebar Navigation
 *
 * Handles sidebar tree expand/collapse, active page highlighting,
 * and mobile sidebar toggle.
 */
(function () {
    "use strict";

    // Mobile sidebar toggle
    var toggleBtn = document.getElementById("sidebar-toggle");
    var sidebar = document.getElementById("sidebar");

    if (toggleBtn && sidebar) {
        toggleBtn.addEventListener("click", function () {
            sidebar.classList.toggle("open");
        });

        // Close sidebar when clicking outside on mobile
        document.addEventListener("click", function (e) {
            if (
                sidebar.classList.contains("open") &&
                !sidebar.contains(e.target) &&
                e.target !== toggleBtn
            ) {
                sidebar.classList.remove("open");
            }
        });
    }

    // Expand/collapse nav children
    var navLinks = document.querySelectorAll(".nav-link.has-children");
    for (var i = 0; i < navLinks.length; i++) {
        navLinks[i].addEventListener("click", function (e) {
            var li = this.parentElement;
            var children = li.querySelector(".nav-children");
            if (children) {
                e.preventDefault();
                children.classList.toggle("collapsed");
                this.classList.toggle("expanded");
            }
        });
    }

    // Highlight active page
    var currentPage = window.location.pathname.split("/").pop() || "index.html";
    var allNavLinks = document.querySelectorAll(".nav-link");
    for (var j = 0; j < allNavLinks.length; j++) {
        var href = allNavLinks[j].getAttribute("href");
        if (href === currentPage) {
            allNavLinks[j].classList.add("active");
            // Expand parent groups
            var parent = allNavLinks[j].closest(".nav-children");
            while (parent) {
                parent.classList.remove("collapsed");
                parent = parent.parentElement
                    ? parent.parentElement.closest(".nav-children")
                    : null;
            }
        }
    }
})();
