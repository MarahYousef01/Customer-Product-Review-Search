
(function () {
  "use strict";

  const MODE_CONFIG = {
    ranked: {
      placeholder: 'Try "wireless headphones battery life"',
      hint: "Ranked search uses TF-IDF and Cosine Similarity."
    },
    boolean: {
      placeholder: "Try battery AND life",
      hint: "Boolean search uses AND, OR, and NOT operators."
    },
    phrase: {
      placeholder: 'Try "battery life"',
      hint: "Exact phrase search uses the positional index."
    },
    proximity: {
      placeholder: "Try battery NEAR/3 life",
      hint: "Proximity search matches terms within k token positions."
    }
  };

  document.addEventListener("DOMContentLoaded", function () {

    const form = document.getElementById("search-form");
    const input = document.getElementById("search-query-input");
    const submitBtn = document.getElementById("search-submit-btn");
    const modeButtons = document.querySelectorAll("[data-search-mode]");
    const modeHint = document.getElementById("search-mode-hint");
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

    // Select search mode
    function setMode(mode) {
      if (!MODE_CONFIG[mode]) return;

      activeMode = mode;

      modeButtons.forEach(function (btn) {
        const selected = btn.dataset.searchMode === mode;

        btn.classList.toggle("active", selected);

        btn.setAttribute(
          "aria-pressed",
          String(selected)
        );
      });

      input.placeholder = MODE_CONFIG[mode].placeholder;
      modeHint.textContent = MODE_CONFIG[mode].hint;
    }

    // Display the appropriate search state
    function setState(state) {
      Object.keys(panels).forEach(function (key) {
        panels[key].classList.toggle(
          "is-hidden",
          key !== state
        );
      });
    }

    // Highlight words identified by backend preprocessing
    function highlightTerms(element, text, terms) {

      text = String(text || "");

      element.textContent = "";

      if (!Array.isArray(terms) || !terms.length) {
        element.textContent = text;
        return;
      }

      const safeTerms = terms.filter(
        term => /^[a-zA-Z0-9]+$/.test(term)
      );

      if (!safeTerms.length) {
        element.textContent = text;
        return;
      }

      const regex = new RegExp(
        "\\b(" + safeTerms.join("|") + ")\\b",
        "gi"
      );

      let lastIndex = 0;

      for (const match of text.matchAll(regex)) {

        element.appendChild(
          document.createTextNode(
            text.slice(lastIndex, match.index)
          )
        );

        const span = document.createElement("span");

        span.className = "highlight-term";
        span.textContent = match[0];

        element.appendChild(span);

        lastIndex = match.index + match[0].length;
      }

      element.appendChild(
        document.createTextNode(
          text.slice(lastIndex)
        )
      );
    }

    // Create a real result card
    function createResultCard(result) {

      const card = document.createElement("article");

      card.className = "result-card";

      card.innerHTML = `
        <div class="score-ring">
          <svg viewBox="0 0 60 60" aria-hidden="true">
            <circle class="score-ring-track"
                    cx="30" cy="30" r="24" />

            <circle class="score-ring-fill"
                    cx="30" cy="30" r="24"
                    stroke-dasharray="150.8" />
          </svg>

          <span class="score-ring-value"></span>
        </div>

        <div class="result-body">
          <h3 class="result-title"></h3>
          <p class="result-snippet"></p>
        </div>

        <span class="result-doc-id"></span>
      `;

      // Highlight matching words in the title
      highlightTerms(
        card.querySelector(".result-title"),
        result.title || "Untitled review",
        result.highlight_terms
      );

      // Highlight matching words in the snippet
      highlightTerms(
        card.querySelector(".result-snippet"),
        result.snippet || "",
        result.highlight_terms
      );

      card.querySelector(".result-doc-id").textContent =
        result.doc_id;

      const ring = card.querySelector(".score-ring");

      const scoreValue = card.querySelector(
        ".score-ring-value"
      );

      const scoreFill = card.querySelector(
        ".score-ring-fill"
      );

      // Ranked search similarity score
      if (
        typeof result.score === "number" &&
        Number.isFinite(result.score)
      ) {

        const score = Math.max(
          0,
          Math.min(1, result.score)
        );

        const percentage = (score * 100).toFixed(1);

        scoreValue.textContent = percentage + "%";

        scoreFill.setAttribute(
          "stroke-dashoffset",
          String(150.8 * (1 - score))
        );

        if (score >= 0.8) {

          ring.classList.add("is-high");

        } else if (score >= 0.4) {

          ring.classList.add("is-medium");

        } else {

          ring.classList.add("is-low");

        }

        ring.setAttribute(
          "aria-label",
          "Cosine similarity: " + percentage + "%"
        );

      } else {

        // Boolean, phrase and proximity matches
        scoreValue.textContent = "Match";

        ring.classList.add("is-match");

        scoreFill.setAttribute(
          "stroke-dashoffset",
          "0"
        );

        ring.setAttribute(
          "aria-label",
          "Matching document"
        );
      }

      // Expand the complete review
      if (result.full_review) {

        const details = document.createElement("details");

        details.className = "full-review-details";

        const toggle = document.createElement("summary");

        toggle.textContent = "Read Full Review";

        const fullText = document.createElement("p");

        fullText.className = "full-review-text";

        // Highlight matching words in the full review
        highlightTerms(
          fullText,
          result.full_review,
          result.highlight_terms
        );

        details.appendChild(toggle);
        details.appendChild(fullText);

        details.addEventListener("toggle", function () {

          toggle.textContent = details.open
            ? "Hide Full Review"
            : "Read Full Review";

        });

        card.querySelector(".result-body")
          .appendChild(details);
      }

      return card;
    }

    // Display results
    function renderResults(results) {

      resultsList.replaceChildren();

      results.forEach(function (result) {

        resultsList.appendChild(
          createResultCard(result)
        );

      });
    }

    // Create pagination buttons
    function createPageButton(
      label,
      page,
      disabled,
      active
    ) {

      const button = document.createElement("button");

      button.type = "button";
      button.className = "page-btn";
      button.textContent = label;
      button.disabled = disabled;

      if (active) {

        button.classList.add("active");

        button.setAttribute(
          "aria-current",
          "page"
        );
      }

      button.addEventListener("click", function () {

        executeSearch(page);

      });

      return button;
    }

    // Generate pagination from real result count
    function updatePagination() {

      pagination.replaceChildren();

      if (totalPages <= 1) return;

      pagination.appendChild(
        createPageButton(
          "Previous",
          currentPage - 1,
          currentPage === 1,
          false
        )
      );

      const start = Math.max(
        1,
        Math.min(currentPage - 2, totalPages - 4)
      );

      const end = Math.min(
        totalPages,
        start + 4
      );

      for (let page = start; page <= end; page++) {

        pagination.appendChild(
          createPageButton(
            String(page),
            page,
            false,
            page === currentPage
          )
        );

      }

      pagination.appendChild(
        createPageButton(
          "Next",
          currentPage + 1,
          currentPage >= totalPages,
          false
        )
      );
    }

    // Connect frontend to FastAPI
    async function executeSearch(page = 1) {

      const id = ++requestId;

      if (!currentQuery) {

        resultsList.replaceChildren();
        pagination.replaceChildren();

        setState("idle");

        summary.textContent =
          "Enter a query to search product reviews.";

        submitBtn.disabled = false;

        return;
      }

      // Preserve search query and mode on refresh
      const url = new URL(window.location.href);

      url.searchParams.set("q", currentQuery);
      url.searchParams.set("mode", submittedMode);

      window.history.replaceState(
        null,
        "",
        url
      );

      currentPage = page;

      setState("loading");

      submitBtn.disabled = true;

      summary.textContent =
        "Searching product reviews...";

      try {

        const params = new URLSearchParams({

          q: currentQuery,

          mode: submittedMode === "ranked"
            ? "keyword"
            : submittedMode,

          top_k: String(PAGE_SIZE),

          page: String(page)

        });

        const response = await fetch(
          "/api/search?" + params.toString()
        );

        if (!response.ok) {

          throw new Error(
            "Server error: " + response.status
          );
        }

        const data = await response.json();

        if (id !== requestId) return;

        if (data.status !== "ok") {

          throw new Error(
            data.message || "Invalid search query."
          );
        }

        totalPages = data.total_pages;

        currentPage = data.page;

        // No matching documents
        if (data.total_results === 0) {

          resultsList.replaceChildren();
          pagination.replaceChildren();

          setState("empty");

          summary.textContent =
            "0 matching reviews.";

          return;
        }

        // Render real search results
        renderResults(data.results);

        updatePagination();

        const first =
          (currentPage - 1) * PAGE_SIZE + 1;

        const last =
          first + data.results.length - 1;

        summary.textContent =
          data.total_results.toLocaleString() +
          ' matching reviews for "' +
          currentQuery +
          '" — Showing ' +
          first +
          "–" +
          last +
          " | Page " +
          currentPage +
          " of " +
          totalPages;

        setState("results");

      } catch (error) {

        if (id !== requestId) return;

        errorMessage.textContent = error.message;

        summary.textContent =
          "Search could not be completed.";

        setState("error");

      } finally {

        if (id === requestId) {

          submitBtn.disabled = false;

        }
      }
    }

    // Search mode buttons
    modeButtons.forEach(function (btn) {

      btn.addEventListener("click", function () {

        setMode(btn.dataset.searchMode);

      });
    });

    // Query examples
    document.querySelectorAll("[data-example-query]")
      .forEach(function (chip) {

        chip.addEventListener("click", function () {

          setMode(chip.dataset.exampleMode);

          input.value = chip.dataset.exampleQuery;

          input.focus();

        });
      });

    // Submit search
    form.addEventListener("submit", function (event) {

      event.preventDefault();

      currentQuery = input.value.trim();

      submittedMode = activeMode;

      executeSearch(1);

    });

    // Initial page state
    setMode("ranked");

    setState("idle");

    resultsList.replaceChildren();

    pagination.replaceChildren();

    summary.textContent =
      "Enter a query to search product reviews.";

    // Restore search query and mode from URL
    const params = new URLSearchParams(
      window.location.search
    );

    const initialQuery = params.get("q");

    const initialMode = params.get("mode");

    if (initialMode && MODE_CONFIG[initialMode]) {

      setMode(initialMode);

    }

    // Automatically search when navigating from Home
    // or refreshing the search page
    if (initialQuery && initialQuery.trim()) {

      input.value = initialQuery;

      currentQuery = initialQuery.trim();

      submittedMode = activeMode;

      executeSearch(1);

    }

  });

})();
