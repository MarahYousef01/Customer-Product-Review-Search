(function () {
  "use strict";

  const MODE_CONFIG = {
    ranked: {
      placeholder: 'Try "wireless headphones battery life"',
      hint: "Ranked search uses TF-IDF and Cosine Similarity. Top-K and synonym expansion apply to ranked mode."
    },
    boolean: {
      placeholder: "Try battery AND life",
      hint: "Boolean search uses AND, OR, and NOT operators over processed review terms."
    },
    phrase: {
      placeholder: 'Try "battery life"',
      hint: "Exact phrase search uses the positional index to verify consecutive tokens in order."
    },
    proximity: {
      placeholder: "Try battery NEAR/3 life",
      hint: "Proximity search matches two terms within k token positions (either order)."
    }
  };

  document.addEventListener("DOMContentLoaded", function () {
    const form = document.getElementById("search-form");
    const input = document.getElementById("search-query-input");
    const submitBtn = document.getElementById("search-submit-btn");
    const modeButtons = document.querySelectorAll("[data-search-mode]");
    const modeHint = document.getElementById("search-mode-hint");
    const topKSelect = document.getElementById("search-top-k");
    const reformulateToggle = document.getElementById("search-reformulate-toggle");
    const reformulateLabel = document.getElementById("reformulate-toggle-label");
    const rankedOptionsGroup = document.getElementById("ranked-options-group");

    const reformBanner = document.getElementById("search-reformulation-banner");
    const reformBadge = document.getElementById("search-reformulation-badge");
    const reformDetail = document.getElementById("search-reformulation-detail");
    const origEcho = document.getElementById("search-original-query-echo");
    const addedWrap = document.getElementById("search-added-terms-wrap");
    const addedChip = document.getElementById("search-added-terms-chip");
    const revEcho = document.getElementById("search-revised-query-echo");

    const summary = document.getElementById("results-summary");
    const resultsList = document.getElementById("search-results-list");
    const pagination = document.getElementById("search-pagination");
    const errorMessage = document.getElementById("search-error-message");

    const panels = {
      results: document.getElementById("search-results-container"),
      loading: document.getElementById("search-loading-state"),
      empty: document.getElementById("search-empty-state"),
      error: document.getElementById("search-error-state")
    };

    let activeMode = "ranked";
    let submittedMode = "ranked";
    let currentQuery = "";
    let currentPage = 1;
    let totalPages = 0;
    let requestId = 0;

    const PAGE_SIZE = 5;

    function syncRankedControls() {
      const isRanked = activeMode === "ranked";
      if (topKSelect) {
        topKSelect.disabled = !isRanked;
      }
      if (reformulateToggle) {
        reformulateToggle.disabled = !isRanked;
      }
      if (rankedOptionsGroup) {
        rankedOptionsGroup.classList.toggle("is-disabled-group", !isRanked);
      }
      if (reformulateLabel) {
        reformulateLabel.title = isRanked
          ? "Apply Controlled Synonym Expansion to ranked search"
          : "Synonym expansion applies to Ranked mode only";
      }
    }

    function setMode(mode) {
      if (!MODE_CONFIG[mode]) return;
      activeMode = mode;

      modeButtons.forEach(function (btn) {
        const selected = btn.dataset.searchMode === mode;
        btn.classList.toggle("active", selected);
        btn.setAttribute("aria-pressed", String(selected));
      });

      input.placeholder = MODE_CONFIG[mode].placeholder;
      modeHint.textContent = MODE_CONFIG[mode].hint;
      syncRankedControls();
    }

    function setState(state) {
      Object.keys(panels).forEach(function (key) {
        panels[key].classList.toggle("is-hidden", key !== state);
      });
    }

    function renderReformulationBanner(info) {
      if (!reformBanner) return;
      if (!info || !info.applied) {
        reformBanner.classList.add("is-hidden");
        return;
      }

      reformBanner.classList.remove("is-hidden");
      origEcho.textContent = info.original_query || "";
      revEcho.textContent = info.revised_query || "";

      if (info.expanded && Array.isArray(info.added_terms) && info.added_terms.length) {
        reformBadge.textContent = "Automatic synonym expansion applied";
        reformBadge.classList.add("is-verified");
        addedWrap.classList.remove("is-hidden");
        addedChip.textContent = "+ " + info.added_terms.join(", ");
        const ruleNotes = (info.applied_rules || [])
          .map(function (r) { return r.explanation; })
          .join(" ");
        reformDetail.textContent = ruleNotes || info.message || "";
      } else {
        reformBadge.textContent = "Original query retained";
        reformBadge.classList.remove("is-verified");
        addedWrap.classList.add("is-hidden");
        reformDetail.textContent = info.message || "No synonym rule matched this query.";
      }
    }

    function escapeRegex(str) {
      return str.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    }

    function highlightText(element, text, terms, phrases) {
      text = String(text || "");
      element.textContent = "";

      if (Array.isArray(phrases) && phrases.length) {
        const cleanPhrases = phrases
          .map(function (p) { return String(p || "").trim(); })
          .filter(Boolean);
        if (cleanPhrases.length) {
          const phrasePattern = cleanPhrases
            .map(function (p) {
              return p.split(/\s+/).map(escapeRegex).join("\\W+");
            })
            .join("|");
          const phraseRegex = new RegExp("\\b(" + phrasePattern + ")\\b", "gi");
          let lastIdx = 0;
          let matchedAny = false;
          for (const match of text.matchAll(phraseRegex)) {
            matchedAny = true;
            element.appendChild(document.createTextNode(text.slice(lastIdx, match.index)));
            const span = document.createElement("span");
            span.className = "highlight-term";
            span.textContent = match[0];
            element.appendChild(span);
            lastIdx = match.index + match[0].length;
          }
          if (matchedAny) {
            element.appendChild(document.createTextNode(text.slice(lastIdx)));
            return;
          }
        }
      }

      if (!Array.isArray(terms) || !terms.length) {
        element.textContent = text;
        return;
      }

      const safeTerms = terms.filter(function (term) {
        return /^[a-zA-Z0-9]+$/.test(term);
      });
      if (!safeTerms.length) {
        element.textContent = text;
        return;
      }

      const regex = new RegExp("\\b(" + safeTerms.join("|") + ")\\b", "gi");
      let lastIndex = 0;
      for (const match of text.matchAll(regex)) {
        element.appendChild(document.createTextNode(text.slice(lastIndex, match.index)));
        const span = document.createElement("span");
        span.className = "highlight-term";
        span.textContent = match[0];
        element.appendChild(span);
        lastIndex = match.index + match[0].length;
      }
      element.appendChild(document.createTextNode(text.slice(lastIndex)));
    }

    function createResultCard(result) {
      const card = document.createElement("article");
      card.className = "result-card";

      card.innerHTML = `
        <div class="score-ring">
          <svg viewBox="0 0 60 60" aria-hidden="true">
            <circle class="score-ring-track" cx="30" cy="30" r="24" />
            <circle class="score-ring-fill" cx="30" cy="30" r="24" stroke-dasharray="150.8" />
          </svg>
          <span class="score-ring-value"></span>
        </div>
        <div class="result-body">
          <h3 class="result-title"></h3>
          <p class="result-snippet"></p>
        </div>
        <span class="result-doc-id"></span>
      `;

      const titleEl = card.querySelector(".result-title");
      const snippetEl = card.querySelector(".result-snippet");

      highlightText(titleEl, result.title || "Untitled review", result.highlight_terms, result.highlight_phrases);
      highlightText(snippetEl, result.snippet || "", result.highlight_terms, result.highlight_phrases);

      if (result.match_location === "title" || result.match_location === "title_body_boundary") {
        const note = document.createElement("span");
        note.className = "match-location-badge";
        note.textContent = result.match_location === "title"
          ? "Matched in review title"
          : "Matched across title & review boundary";
        titleEl.after(note);
      }

      card.querySelector(".result-doc-id").textContent = result.doc_id;

      const ring = card.querySelector(".score-ring");
      const scoreValue = card.querySelector(".score-ring-value");
      const scoreFill = card.querySelector(".score-ring-fill");

      if (typeof result.score === "number" && Number.isFinite(result.score)) {
        const score = Math.max(0, Math.min(1, result.score));
        const percentage = (score * 100).toFixed(1);
        scoreValue.textContent = percentage + "%";
        scoreFill.setAttribute("stroke-dashoffset", String(150.8 * (1 - score)));

        if (score >= 0.8) {
          ring.classList.add("is-high");
        } else if (score >= 0.4) {
          ring.classList.add("is-medium");
        } else {
          ring.classList.add("is-low");
        }
        ring.setAttribute("aria-label", "Cosine similarity: " + percentage + "%");
      } else {
        scoreValue.textContent = "Match";
        ring.classList.add("is-match");
        scoreFill.setAttribute("stroke-dashoffset", "0");
        ring.setAttribute("aria-label", "Matching document (unranked exact mode)");
      }

      if (result.full_review) {
        const details = document.createElement("details");
        details.className = "full-review-details";

        const toggle = document.createElement("summary");
        toggle.textContent = "Read Full Review";

        const fullText = document.createElement("p");
        fullText.className = "full-review-text";
        highlightText(fullText, result.full_review, result.highlight_terms, result.highlight_phrases);

        details.appendChild(toggle);
        details.appendChild(fullText);

        details.addEventListener("toggle", function () {
          toggle.textContent = details.open ? "Hide Full Review" : "Read Full Review";
        });

        card.querySelector(".result-body").appendChild(details);
      }

      return card;
    }

    function renderResults(results) {
      resultsList.replaceChildren();
      results.forEach(function (result) {
        resultsList.appendChild(createResultCard(result));
      });
    }

    function createPageButton(label, page, disabled, active) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "page-btn";
      button.textContent = label;
      button.disabled = disabled;

      if (active) {
        button.classList.add("active");
        button.setAttribute("aria-current", "page");
      }

      button.addEventListener("click", function () {
        executeSearch(page);
      });

      return button;
    }

    function updatePagination() {
      pagination.replaceChildren();
      if (totalPages <= 1) return;

      pagination.appendChild(createPageButton("Previous", currentPage - 1, currentPage === 1, false));

      const start = Math.max(1, Math.min(currentPage - 2, totalPages - 4));
      const end = Math.min(totalPages, start + 4);

      for (let page = start; page <= end; page++) {
        pagination.appendChild(createPageButton(String(page), page, false, page === currentPage));
      }

      pagination.appendChild(createPageButton("Next", currentPage + 1, currentPage >= totalPages, false));
    }

    async function executeSearch(page = 1) {
      const id = ++requestId;

      if (!currentQuery) {
        resultsList.replaceChildren();
        pagination.replaceChildren();
        renderReformulationBanner(null);
        setState("idle");
        summary.textContent = "Enter a query to search product reviews.";
        submitBtn.disabled = false;
        return;
      }

      const selectedTopK = topKSelect ? Number(topKSelect.value) || 10 : 10;
      const useReformulation = submittedMode === "ranked" && reformulateToggle && reformulateToggle.checked;

      const url = new URL(window.location.href);
      url.searchParams.set("q", currentQuery);
      url.searchParams.set("mode", submittedMode);
      if (submittedMode === "ranked") {
        url.searchParams.set("top_k", String(selectedTopK));
        url.searchParams.set("reformulate", String(useReformulation));
      } else {
        url.searchParams.delete("top_k");
        url.searchParams.delete("reformulate");
      }
      window.history.replaceState(null, "", url);

      currentPage = page;
      setState("loading");
      submitBtn.disabled = true;
      summary.textContent = "Searching product reviews...";

      try {
        const params = new URLSearchParams({
          q: currentQuery,
          mode: submittedMode === "ranked" ? "keyword" : submittedMode,
          top_k: String(selectedTopK),
          page: String(page),
          page_size: String(PAGE_SIZE),
          reformulate: String(useReformulation)
        });

        const response = await fetch("/api/search?" + params.toString());
        if (!response.ok) {
          throw new Error("Server error: " + response.status);
        }

        const data = await response.json();
        if (id !== requestId) return;

        renderReformulationBanner(data.reformulation);

        if (data.status !== "ok") {
          throw new Error(data.message || "Invalid search query.");
        }

        totalPages = data.total_pages;
        currentPage = data.page;

        const displayQuery = String(data.query || "").replace(/^"|"$/g, "");

        if (data.selected_results === 0) {
          resultsList.replaceChildren();
          pagination.replaceChildren();
          setState("empty");
          summary.textContent = '0 matching reviews for "' + displayQuery + '".';
          return;
        }

        renderResults(data.results);
        updatePagination();

        const first = (currentPage - 1) * data.page_size + 1;
        const last = first + data.results.length - 1;

        if (data.mode === "keyword") {
          summary.textContent =
            data.total_results.toLocaleString() +
            ' total matching reviews · Top-' + data.top_k + ' cutoff selected ' +
            data.selected_results + ' · Showing ' + first + "–" + last +
            " (Page " + currentPage + " of " + totalPages + ")";
        } else {
          summary.textContent =
            data.total_results.toLocaleString() +
            ' matching reviews for "' + displayQuery + '" — Showing ' +
            first + "–" + last + " (Page " + currentPage + " of " + totalPages + ")";
        }

        setState("results");
      } catch (error) {
        if (id !== requestId) return;
        errorMessage.textContent = error.message;
        summary.textContent = "Search could not be completed.";
        setState("error");
      } finally {
        if (id === requestId) {
          submitBtn.disabled = false;
        }
      }
    }

    modeButtons.forEach(function (btn) {
      btn.addEventListener("click", function () {
        setMode(btn.dataset.searchMode);
      });
    });

    if (topKSelect) {
      topKSelect.addEventListener("change", function () {
        if (currentQuery && submittedMode === "ranked") {
          executeSearch(1);
        }
      });
    }

    if (reformulateToggle) {
      reformulateToggle.addEventListener("change", function () {
        if (currentQuery && submittedMode === "ranked") {
          executeSearch(1);
        }
      });
    }

    document.querySelectorAll("[data-example-query]").forEach(function (chip) {
      chip.addEventListener("click", function () {
        setMode(chip.dataset.exampleMode);
        input.value = chip.dataset.exampleQuery;
        input.focus();
      });
    });

    form.addEventListener("submit", function (event) {
      event.preventDefault();
      currentQuery = input.value.trim();
      submittedMode = activeMode;
      executeSearch(1);
    });

    // Initial state & URL restoration
    setMode("ranked");
    setState("idle");
    resultsList.replaceChildren();
    pagination.replaceChildren();

    const params = new URLSearchParams(window.location.search);
    const initialQuery = params.get("q");
    const initialMode = params.get("mode");
    const initialTopK = params.get("top_k");
    const initialReform = params.get("reformulate");

    if (initialMode && MODE_CONFIG[initialMode]) {
      setMode(initialMode);
    }
    if (initialTopK && topKSelect && ["5", "10", "20", "50"].includes(initialTopK)) {
      topKSelect.value = initialTopK;
    }
    if (initialReform === "true" && reformulateToggle) {
      reformulateToggle.checked = true;
    }

    if (initialQuery && initialQuery.trim()) {
      input.value = initialQuery;
      currentQuery = initialQuery.trim();
      submittedMode = activeMode;
      executeSearch(1);
    }
  });
})();
