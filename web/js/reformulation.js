
(function () {
  "use strict";

  document.addEventListener("DOMContentLoaded", function () {

    const form = document.getElementById(
      "reformulation-form"
    );

    const presetSelect = document.getElementById(
      "query-preset-select"
    );

    const originalInput = document.getElementById(
      "original-query-input"
    );

    const reformulatedInput = document.getElementById(
      "reformulated-query-input"
    );

    const informationNeed = document.getElementById(
      "information-need"
    );

    const baseText = document.getElementById(
      "reformulated-base-text"
    );

    const addedTerms = document.getElementById(
      "reformulated-added-terms"
    );

    const removedTerms = document.getElementById(
      "reformulated-removed-terms"
    );

    const statusText = document.getElementById(
      "reformulation-status"
    );

    const compareButton = document.getElementById(
      "compare-results-btn"
    );

    const originalList = document.getElementById(
      "original-results-list"
    );

    const reformulatedList = document.getElementById(
      "reformulated-results-list"
    );

    const originalMeta = document.getElementById(
      "original-results-meta"
    );

    const reformulatedMeta = document.getElementById(
      "reformulated-results-meta"
    );

    const overview = document.getElementById(
      "comparison-overview"
    );

    let presets = [];

    let requestId = 0;


    // Normalize words for the query preview
    function getWords(text) {

      return text.toLowerCase()
        .trim()
        .split(/\s+/)
        .filter(Boolean);
    }


    // Find added words, including repeated terms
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


    // Display query changes
    function showPreview(original, revised, added, removed) {

      baseText.textContent =
        revised || "Enter a reformulated query";

      addedTerms.textContent = "+ " + added.join(" ");

      addedTerms.hidden = added.length === 0;

      removedTerms.textContent =
        "Removed: " + removed.join(" ");

      removedTerms.hidden = removed.length === 0;
    }


    // Update the preview while typing
    function updatePreview() {

      const original = originalInput.value.trim();

      const revised = reformulatedInput.value.trim();

      const originalWords = getWords(original);

      const revisedWords = getWords(revised);

      const added = findDifference(
        originalWords,
        revisedWords
      );

      const removed = findDifference(
        revisedWords,
        originalWords
      );

      showPreview(
        original,
        revised,
        added,
        removed
      );
    }


    // Clear results when the query changes
    function clearComparison() {

      requestId++;

      originalList.replaceChildren();

      reformulatedList.replaceChildren();

      overview.classList.add("is-hidden");

      originalMeta.textContent =
        "Top 5 results before reformulation.";

      reformulatedMeta.textContent =
        "Top 5 results after reformulation.";

      statusText.textContent =
        "Click Compare results to run both queries.";

      statusText.classList.remove("reformulation-error");

      compareButton.disabled = false;
    }


    // Select a predefined query pair
    function selectPreset() {

      const selected = presets.find(function (item) {

        return item.query_id === presetSelect.value;

      });

      clearComparison();

      if (!selected) {

        originalInput.value = "";

        reformulatedInput.value = "";

        informationNeed.textContent =
          "Enter your own original and reformulated queries.";

        updatePreview();

        return;
      }

      originalInput.value =
        selected.original_query;

      reformulatedInput.value =
        selected.reformulated_query;

      informationNeed.textContent =
        selected.information_need
        || "Predefined evaluation query.";

      updatePreview();
    }


    // Load real query pairs from the backend
    async function loadPresets() {

      try {

        const response = await fetch(
          "/api/reformulation/queries"
        );

        if (!response.ok) {

          throw new Error(
            "Could not load evaluation queries."
          );

        }

        const data = await response.json();

        if (data.status !== "ok") {

          throw new Error(
            data.message || "Could not load queries."
          );

        }

        presets = data.queries;

        presets.forEach(function (item) {

          const option = document.createElement("option");

          option.value = item.query_id;

          option.textContent =
            item.query_id + " — " + item.original_query;

          presetSelect.appendChild(option);

        });

        if (presets.length > 0 &&
            !originalInput.value &&
            !reformulatedInput.value) {

          presetSelect.value = presets[0].query_id;

          selectPreset();

        }

      } catch (error) {

        statusText.textContent = error.message;

        statusText.classList.add(
          "reformulation-error"
        );

      }
    }


    // Create a rank-change label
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

        badge.textContent =
          "↑ " + result.rank_change + " positions";

        badge.classList.add("rank-up");

      } else if (result.rank_change < 0) {

        badge.textContent =
          "↓ " + Math.abs(result.rank_change)
          + " positions";

        badge.classList.add("rank-down");

      } else {

        badge.textContent = "Unchanged";

        badge.classList.add("rank-unchanged");

      }

      return badge;
    }


    // Create a comparison result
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

      title.textContent =
        result.title || "Untitled review";

      const score = document.createElement("p");

      score.className = "comparison-item-meta";

      score.textContent =
        "Cosine similarity: " +
        (Number(result.score) * 100).toFixed(1) +
        "%";

      const snippet = document.createElement("p");

      snippet.className = "comparison-snippet";

      snippet.textContent = String(
        result.snippet || ""
      ).replace(/<br\s*\/?>/gi, " ");

      const badge = createRankBadge(
        result,
        isReformulated
      );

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


    // Render one result list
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

        container.appendChild(
          createResultItem(result, revised)
        );

      });
    }


    // Compare both queries using the real search engine
    async function compareQueries(event) {

      event.preventDefault();

      const original = originalInput.value.trim();

      const revised = reformulatedInput.value.trim();

      if (!original || !revised) {

        statusText.textContent =
          "Please enter both queries.";

        return;
      }

      clearComparison();

      const id = ++requestId;

      compareButton.disabled = true;

      statusText.textContent =
        "Comparing search results...";

      try {

        const response = await fetch(
          "/api/reformulation/compare",
          {
            method: "POST",

            headers: {
              "Content-Type": "application/json"
            },

            body: JSON.stringify({
              original_query: original,
              reformulated_query: revised
            })
          }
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
            data.message || "Comparison failed."
          );

        }

        showPreview(
          data.original_query,
          data.reformulated_query,
          data.added_terms,
          data.removed_terms
        );

        renderResults(
          originalList,
          data.original.results,
          false
        );

        renderResults(
          reformulatedList,
          data.reformulated.results,
          true
        );

        originalMeta.textContent =
          'Top ' + data.original.results.length +
          ' results for "' +
          data.original_query + '"';

        reformulatedMeta.textContent =
          'Top ' + data.reformulated.results.length +
          ' results for "' +
          data.reformulated_query + '"';

        document.getElementById(
          "original-match-count"
        ).textContent =
          data.original.total_results.toLocaleString();

        document.getElementById(
          "reformulated-match-count"
        ).textContent =
          data.reformulated.total_results.toLocaleString();

        document.getElementById(
          "shared-documents-count"
        ).textContent =
          data.shared_documents_count + " / 5";

        overview.classList.remove("is-hidden");

        statusText.textContent =
          "Comparison completed successfully.";

      } catch (error) {

        if (id !== requestId) return;

        statusText.textContent = error.message;

        statusText.classList.add(
          "reformulation-error"
        );

      } finally {

        if (id === requestId) {

          compareButton.disabled = false;

        }

      }
    }


    // User interactions
    presetSelect.addEventListener(
      "change",
      selectPreset
    );

    [originalInput, reformulatedInput]
      .forEach(function (input) {

        input.addEventListener("input", function () {

          presetSelect.value = "";

          informationNeed.textContent =
            "Custom query comparison.";

          clearComparison();

          updatePreview();

        });

      });

    form.addEventListener(
      "submit",
      compareQueries
    );

    updatePreview();

    loadPresets();

  });

})();
