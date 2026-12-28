(function () {
  "use strict";

  document.addEventListener("DOMContentLoaded", function () {
    const form = document.getElementById("reformulation-form");
    const presetSelect = document.getElementById("query-preset-select");
    const originalInput = document.getElementById("original-query-input");
    const reformulatedInput = document.getElementById("reformulated-query-input");
    const informationNeed = document.getElementById("information-need");
    const baseText = document.getElementById("reformulated-base-text");
    const addedTerms = document.getElementById("reformulated-added-terms");
    const removedTerms = document.getElementById("reformulated-removed-terms");
    const sourceBadge = document.getElementById("reformulation-source-badge");
    const rulesBox = document.getElementById("expansion-rules-box");
    const autoExpandBtn = document.getElementById("auto-expand-btn");
    const statusText = document.getElementById("reformulation-status");
    const compareButton = document.getElementById("compare-results-btn");
    const originalList = document.getElementById("original-results-list");
    const reformulatedList = document.getElementById("reformulated-results-list");
    const originalMeta = document.getElementById("original-results-meta");
    const reformulatedMeta = document.getElementById("reformulated-results-meta");
    const overview = document.getElementById("comparison-overview");
    const comparisonSection = document.getElementById("comparison-section");
    const errorMessage = document.getElementById("reformulation-error-message");
    const statePanels = {
      initial: document.getElementById("reformulation-initial-state"),
      loading: document.getElementById("reformulation-loading-state"),
      empty: document.getElementById("reformulation-empty-state"),
      error: document.getElementById("reformulation-error-state")
    };

    let presets = [];
    let requestId = 0;

    function setComparisonState(state) {
      Object.keys(statePanels).forEach(function (key) {
        if (statePanels[key]) {
          statePanels[key].classList.toggle("is-hidden", key !== state);
        }
      });
      const showResults = state === "results";
      if (overview) overview.classList.toggle("is-hidden", !showResults);
      if (comparisonSection) comparisonSection.classList.toggle("is-hidden", !showResults);
    }

    function getWords(text) {
      return text.toLowerCase().trim().split(/\s+/).filter(Boolean);
    }

    function findDifference(source, target) {
      const remaining = [...source];
      const difference = [];
      target.forEach(function (word) {
        const index = remaining.indexOf(word);
        if (index >= 0) {
          remaining.splice(index, 1);
        } else {
          difference.push(word);
        }
      });
      return difference;
    }

    function setSourceMode(label, isAuto) {
      if (!sourceBadge) return;
      sourceBadge.textContent = label;
      sourceBadge.classList.toggle("is-verified", Boolean(isAuto));
    }

    function renderRules(expansion) {
      if (!rulesBox) return;
      rulesBox.replaceChildren();
      if (!expansion) {
        rulesBox.classList.add("is-hidden");
        return;
      }

      rulesBox.classList.remove("is-hidden");
      const msg = document.createElement("p");
      msg.className = "card-caption";
      msg.style.margin = "0";
      msg.textContent = expansion.message || "";
      rulesBox.appendChild(msg);

      if (Array.isArray(expansion.applied_rules) && expansion.applied_rules.length) {
        const ul = document.createElement("ul");
        ul.className = "expansion-rules-list";
        expansion.applied_rules.forEach(function (rule) {
          const li = document.createElement("li");
          const code = document.createElement("code");
          code.textContent = rule.trigger;
          li.appendChild(code);
          li.appendChild(document.createTextNode(" → " + rule.explanation));
          ul.appendChild(li);
        });
        rulesBox.appendChild(ul);
      }
    }

    function showPreview(original, revised, added, removed) {
      baseText.textContent = revised || "Enter a reformulated query";
      addedTerms.textContent = "+ " + added.join(" ");
      addedTerms.hidden = added.length === 0;
      removedTerms.textContent = "Removed: " + removed.join(" ");
      removedTerms.hidden = removed.length === 0;
    }

    function updatePreview() {
      const original = originalInput.value.trim();
      const revised = reformulatedInput.value.trim();
      const originalWords = getWords(original);
      const revisedWords = getWords(revised);
      const added = findDifference(originalWords, revisedWords);
      const removed = findDifference(revisedWords, originalWords);
      showPreview(original, revised, added, removed);
    }

    const AUTO_EXPAND_LABEL = autoExpandBtn ? autoExpandBtn.textContent.trim() : "Auto-expand query";
    const COMPARE_LABEL = compareButton ? compareButton.textContent.trim() : "Compare results";

    function setButtonLoading(button, isLoading, loadingText, defaultText) {
      if (!button) return;
      button.disabled = isLoading;
      button.classList.toggle("is-loading", isLoading);
      button.setAttribute("aria-busy", String(isLoading));
      button.replaceChildren();
      if (isLoading) {
        const spinner = document.createElement("span");
        spinner.className = "btn-spinner";
        spinner.setAttribute("aria-hidden", "true");
        button.appendChild(spinner);
        button.appendChild(document.createTextNode(loadingText));
      } else {
        button.textContent = defaultText;
      }
    }

    function setStatus(message, tone) {
      statusText.textContent = message;
      statusText.classList.remove("reformulation-error", "reformulation-success");
      if (tone === "error") {
        statusText.classList.add("reformulation-error");
      } else if (tone === "success") {
        statusText.classList.add("reformulation-success");
      }
    }

    function scrollToOverview() {
      if (!overview || overview.classList.contains("is-hidden")) return;
      const prefersReduced =
        window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      overview.scrollIntoView({
        behavior: prefersReduced ? "auto" : "smooth",
        block: "start"
      });
    }

    function clearComparison() {
      requestId++;
      originalList.replaceChildren();
      reformulatedList.replaceChildren();
      setComparisonState("initial");
      originalMeta.textContent = "Top 5 results before reformulation.";
      reformulatedMeta.textContent = "Top 5 results after reformulation.";
      setStatus("Click Compare results to run both queries.", "neutral");
      setButtonLoading(compareButton, false, "Comparing results...", COMPARE_LABEL);
    }

    async function runAutoExpand() {
      const original = originalInput.value.trim();
      if (!original) {
        setStatus("Enter an original query before auto-expanding.", "error");
        originalInput.focus();
        return;
      }

      setButtonLoading(autoExpandBtn, true, "Expanding query...", AUTO_EXPAND_LABEL);
      setStatus("Expanding query using controlled synonym rules...", "neutral");

      try {
        const response = await fetch(
          "/api/reformulation/expand?q=" + encodeURIComponent(original)
        );
        if (!response.ok) {
          throw new Error("Server error: " + response.status);
        }
        const data = await response.json();
        if (data.status !== "ok") {
          throw new Error(data.message || "Could not expand query.");
        }

        reformulatedInput.value = data.revised_query;
        setSourceMode("Automatic Synonym Expansion", true);
        renderRules(data);
        updatePreview();
        clearComparison();
        setStatus(data.message, data.expanded ? "success" : "neutral");
      } catch (error) {
        setStatus(error.message, "error");
      } finally {
        setButtonLoading(autoExpandBtn, false, "Expanding query...", AUTO_EXPAND_LABEL);
      }
    }

    function selectPreset() {
      const selected = presets.find(function (item) {
        return item.query_id === presetSelect.value;
      });

      clearComparison();

      if (!selected) {
        originalInput.value = "";
        reformulatedInput.value = "";
        informationNeed.textContent = "Enter your own original query and click Auto-expand or edit manually.";
        setSourceMode("Custom query", false);
        renderRules(null);
        updatePreview();
        return;
      }

      originalInput.value = selected.original_query;
      reformulatedInput.value = selected.reformulated_query;
      informationNeed.textContent =
        "Information need: " + (selected.information_need || "Evaluation query.");
      setSourceMode("Automatic Synonym Expansion", true);
      renderRules(selected.auto_expansion);
      updatePreview();
    }

    async function loadPresets() {
      try {
        const response = await fetch("/api/reformulation/queries");
        if (!response.ok) {
          throw new Error("Could not load evaluation queries.");
        }
        const data = await response.json();
        if (data.status !== "ok") {
          throw new Error(data.message || "Could not load queries.");
        }

        presets = data.queries;
        presets.forEach(function (item) {
          const option = document.createElement("option");
          option.value = item.query_id;
          option.textContent = item.query_id + " — " + item.original_query;
          presetSelect.appendChild(option);
        });

        if (presets.length > 0 && !originalInput.value && !reformulatedInput.value) {
          presetSelect.value = presets[0].query_id;
          selectPreset();
        }
      } catch (error) {
        statusText.textContent = error.message;
        statusText.classList.add("reformulation-error");
      }
    }

    function createRankBadge(result, isReformulated) {
      const badge = document.createElement("span");
      badge.className = "rank-change-badge";

      if (!isReformulated) {
        if (result.in_reformulated_top5) {
          badge.textContent = "Retained in Top 5";
          badge.classList.add("rank-unchanged");
        } else {
          badge.textContent = "Dropped from Top 5";
          badge.classList.add("rank-down");
        }
        return badge;
      }

      if (result.previous_rank === null) {
        badge.textContent = "New in Top 5";
        badge.classList.add("rank-new");
      } else if (result.rank_change > 0) {
        badge.textContent = "↑ " + result.rank_change + " positions";
        badge.classList.add("rank-up");
      } else if (result.rank_change < 0) {
        badge.textContent = "↓ " + Math.abs(result.rank_change) + " positions";
        badge.classList.add("rank-down");
      } else {
        badge.textContent = "Unchanged";
        badge.classList.add("rank-unchanged");
      }

      return badge;
    }

    function createResultItem(result, isReformulated) {
      const item = document.createElement("li");
      item.className = "comparison-item";

      const rank = document.createElement("span");
      rank.className = "comparison-rank";
      rank.textContent = "#" + result.rank;

      const main = document.createElement("div");
      main.className = "comparison-item-main";

      const title = document.createElement("p");
      title.className = "comparison-item-title";
      title.textContent = result.title || "Untitled review";

      const score = document.createElement("p");
      score.className = "comparison-item-meta";
      score.textContent = "Cosine similarity: " + (Number(result.score) * 100).toFixed(1) + "%";

      const snippet = document.createElement("p");
      snippet.className = "comparison-snippet";
      snippet.textContent = String(result.snippet || "").replace(/<br\s*\/?>/gi, " ");

      const badge = createRankBadge(result, isReformulated);

      const docId = document.createElement("span");
      docId.className = "result-doc-id";
      docId.textContent = result.doc_id;

      main.appendChild(title);
      main.appendChild(score);
      main.appendChild(snippet);
      main.appendChild(badge);

      item.appendChild(rank);
      item.appendChild(main);
      item.appendChild(docId);

      return item;
    }

    function renderResults(container, results, revised) {
      container.replaceChildren();
      if (!results.length) {
        const empty = document.createElement("li");
        empty.className = "card-caption";
        empty.textContent = "No matching reviews.";
        container.appendChild(empty);
        return;
      }
      results.forEach(function (result) {
        container.appendChild(createResultItem(result, revised));
      });
    }

    async function compareQueries(event) {
      event.preventDefault();
      const original = originalInput.value.trim();
      const revised = reformulatedInput.value.trim();

      if (!original || !revised) {
        setStatus("Please enter both queries.", "error");
        if (errorMessage) errorMessage.textContent = "Both original and reformulated queries are required.";
        setComparisonState("error");
        return;
      }

      clearComparison();
      const id = ++requestId;
      setButtonLoading(compareButton, true, "Comparing results...", COMPARE_LABEL);
      setComparisonState("loading");
      setStatus("Comparing search results...", "neutral");

      try {
        const response = await fetch("/api/reformulation/compare", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            original_query: original,
            reformulated_query: revised
          })
        });

        if (!response.ok) {
          throw new Error("Server error: " + response.status);
        }

        const data = await response.json();
        if (id !== requestId) return;

        if (data.status !== "ok") {
          throw new Error(data.message || "Comparison failed.");
        }

        showPreview(
          data.original_query,
          data.reformulated_query,
          data.added_terms,
          data.removed_terms
        );

        if (data.matches_auto_expansion) {
          setSourceMode("Automatic Synonym Expansion", true);
          renderRules(data.auto_expansion);
        } else {
          setSourceMode("Manual Query Reformulation", false);
        }

        if (
          data.original.total_results === 0 &&
          data.reformulated.total_results === 0
        ) {
          setComparisonState("empty");
          statusText.textContent = "Neither query matched any reviews.";
          return;
        }

        renderResults(originalList, data.original.results, false);
        renderResults(reformulatedList, data.reformulated.results, true);

        originalMeta.textContent =
          'Top ' + data.original.results.length + ' results for "' + data.original_query + '"';
        reformulatedMeta.textContent =
          'Top ' + data.reformulated.results.length + ' results for "' + data.reformulated_query + '"';

        document.getElementById("original-match-count").textContent =
          data.original.total_results.toLocaleString();
        document.getElementById("reformulated-match-count").textContent =
          data.reformulated.total_results.toLocaleString();
        document.getElementById("shared-documents-count").textContent =
          data.shared_documents_count + " / 5";

        setComparisonState("results");
        setStatus("Comparison completed successfully.", "success");
        scrollToOverview();
      } catch (error) {
        if (id !== requestId) return;
        setStatus(error.message, "error");
        if (errorMessage) errorMessage.textContent = error.message;
        setComparisonState("error");
      } finally {
        if (id === requestId) {
          setButtonLoading(compareButton, false, "Comparing results...", COMPARE_LABEL);
        }
      }
    }

    presetSelect.addEventListener("change", selectPreset);

    if (autoExpandBtn) {
      autoExpandBtn.addEventListener("click", runAutoExpand);
    }

    originalInput.addEventListener("input", function () {
      presetSelect.value = "";
      informationNeed.textContent = "Custom query comparison.";
      setSourceMode("Manual Query Reformulation", false);
      renderRules(null);
      clearComparison();
      updatePreview();
    });

    reformulatedInput.addEventListener("input", function () {
      setSourceMode("Manual Query Reformulation", false);
      renderRules(null);
      clearComparison();
      updatePreview();
    });

    form.addEventListener("submit", compareQueries);

    updatePreview();
    loadPresets();
  });
})();
