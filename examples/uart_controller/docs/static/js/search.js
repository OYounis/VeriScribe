/**
 * VeriScribe Client-Side Search
 *
 * Loads search_index.json, builds an in-memory index, and provides
 * search-as-you-type with result rendering.
 */
(function () {
    "use strict";

    var searchData = null;
    var sidebarInput = document.getElementById("search-input");
    var pageInput = document.getElementById("search-page-input");
    var resultsContainer = document.getElementById("search-results");

    function loadIndex() {
        var xhr = new XMLHttpRequest();
        xhr.open("GET", "search_index.json", true);
        xhr.onreadystatechange = function () {
            if (xhr.readyState === 4 && xhr.status === 200) {
                searchData = JSON.parse(xhr.responseText);
            }
        };
        xhr.send();
    }

    function search(query) {
        if (!searchData || !query || query.length < 2) {
            if (resultsContainer) {
                resultsContainer.innerHTML =
                    '<p class="search-hint">Type at least 2 characters to search.</p>';
            }
            return;
        }

        var q = query.toLowerCase();
        var results = [];

        for (var i = 0; i < searchData.documents.length; i++) {
            var doc = searchData.documents[i];
            var score = 0;

            if (doc.name.toLowerCase().indexOf(q) !== -1) {
                score += 10;
                if (doc.name.toLowerCase() === q) {
                    score += 20;
                }
            }
            if (doc.brief.toLowerCase().indexOf(q) !== -1) {
                score += 5;
            }
            if (doc.description.toLowerCase().indexOf(q) !== -1) {
                score += 1;
            }

            if (score > 0) {
                results.push({ doc: doc, score: score });
            }
        }

        results.sort(function (a, b) {
            return b.score - a.score;
        });

        renderResults(results.slice(0, 20));
    }

    function renderResults(results) {
        if (!resultsContainer) return;

        if (results.length === 0) {
            resultsContainer.innerHTML = '<p class="search-hint">No results found.</p>';
            return;
        }

        var html = "";
        for (var i = 0; i < results.length; i++) {
            var doc = results[i].doc;
            html +=
                '<div class="search-result-item">' +
                '<a href="' + doc.url + '">' + escapeHtml(doc.name) + '</a>' +
                '<span class="result-kind kind-badge ' + doc.kind + '">' + doc.kind + '</span>' +
                '<span class="result-brief">' + escapeHtml(doc.brief) + '</span>' +
                '</div>';
        }
        resultsContainer.innerHTML = html;
    }

    function escapeHtml(text) {
        var div = document.createElement("div");
        div.appendChild(document.createTextNode(text));
        return div.innerHTML;
    }

    // Bind events
    if (sidebarInput) {
        sidebarInput.addEventListener("input", function () {
            search(this.value);
        });
    }

    if (pageInput) {
        pageInput.addEventListener("input", function () {
            search(this.value);
        });
    }

    // Expose for external use
    window.VeriScribeSearch = { search: search };

    // Load index on page ready
    loadIndex();
})();
