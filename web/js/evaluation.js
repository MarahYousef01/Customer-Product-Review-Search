(function () {
  "use strict";

  document.addEventListener("DOMContentLoaded", function () {
    const querySelect = document.getElementById("eval-query-select");
    const activeQuery = document.getElementById("eval-active-query");
    const relevantDocs = document.getElementById("eval-relevant-docs");
    const contextBar = document.getElementById("eval-query-context");
    const comparisonCard = document.getElementById("eval-comparison-card");
    const baselineDocs = document.getElementById("eval-baseline-docs");
    const reformulatedDocs = document.getElementById("eval-reformulated-docs");
    const experimentButtons = document.querySelectorAll("[data-eval-experiment]");

    const metricFields = [
      {
        key: "precision_at_5",
        label: "Precision@5",
        value: document.getElementById("precision-at-5-value"),
        baseline: document.getElementById("precision-at-5-baseline")
      },
      {
        key: "recall_at_5_pool",
        label: "Recall@5 (pool)",
        value: document.getElementById("recall-at-5-value"),
        baseline: document.getElementById("recall-at-5-baseline")
      },
      {
        key: "f1_at_5",
        label: "F1@5",
        value: document.getElementById("f1-at-5-value"),
        baseline: document.getElementById("f1-at-5-baseline")
      }
    ];

    // Strict experiment isolation & stale-response guards
    let activeExperiment = "team";
    let experimentEpoch = 0;
    let queryRequestId = 0;

    querySelect.replaceChildren();
    baselineDocs.replaceChildren();
    reformulatedDocs.replaceChildren();
    activeQuery.textContent = "--";
    relevantDocs.textContent = "--";

    metricFields.forEach(function (metric) {
      const card = metric.value.closest(".kpi-card");
      const heading = card.querySelector(".kpi-label");
      heading.textContent = metric.label;
    });

    // Status banner
    const statusNote = document.createElement("p");
    statusNote.className = "evaluation-status";
    statusNote.setAttribute("aria-live", "polite");
    contextBar.after(statusNote);

    // Query information card
    const queryInfo = document.createElement("section");
    queryInfo.className = "card evaluation-query-info";
    queryInfo.innerHTML = `
      <h2 class="card-title">Query comparison</h2>
      <p id="eval-information-need" class="card-caption"></p>
      <div class="evaluation-query-grid">
        <div class="evaluation-query-box">
          <span>Original query</span>
          <strong id="eval-original-query"></strong>
          <small id="eval-original-count"></small>
        </div>
        <div class="evaluation-query-box">
          <span>Reformulated query</span>
          <strong id="eval-reformulated-query"></strong>
          <small id="eval-reformulated-count"></small>
        </div>
      </div>
    `;
    statusNote.after(queryInfo);

    // Overall evaluation summary card
    const summaryCard = document.createElement("section");
    summaryCard.className = "card evaluation-summary-card";
    summaryCard.innerHTML = `
      <h2 class="card-title" id="eval-summary-title">Overall evaluation</h2>
      <p id="eval-summary-caption" class="card-caption"></p>
      <div class="evaluation-chart-legend">
        <span><i class="evaluation-legend-original"></i>Original</span>
        <span><i class="evaluation-legend-reformulated"></i>Reformulated</span>
      </div>
      <div id="eval-summary-chart"></div>
      <div class="data-table-wrap">
        <table class="data-table evaluation-summary-table">
          <thead>
            <tr>
              <th>Metric</th>
              <th>Original</th>
              <th>Reformulated</th>
              <th>Change</th>
            </tr>
          </thead>
          <tbody id="eval-summary-body"></tbody>
        </table>
      </div>
      <p id="eval-summary-conclusion" class="evaluation-conclusion"></p>
    `;
    comparisonCard.after(summaryCard);

    // Methodology card
    const methodologyCard = document.createElement("section");
    methodologyCard.className = "card evaluation-methodology";
    methodologyCard.innerHTML = `
      <h2 class="card-title">Evaluation methodology</h2>
      <div class="evaluation-formulas">
        <div>
          <strong>Precision@5</strong>
          <p>Relevant retrieved documents / 5</p>
        </div>
        <div>
          <strong>Recall@5 (pool)</strong>
          <p>Relevant retrieved documents / Total judged relevant documents</p>
        </div>
        <div>
          <strong>F1@5</strong>
          <p>2 &times; Precision &times; Recall / (Precision + Recall)</p>
        </div>
      </div>
      <p class="card-caption">
        Both runs in each experiment use the same corpus, TF-IDF ranker, cosine similarity,
        relevance judgment pool, and retrieval cutoff of five documents.
      </p>
      <p class="card-caption">
        Recall is pool-based and does not measure all potentially relevant documents in the corpus.
        Unjudged documents are never classified as non-relevant or counted as known relevant.
      </p>
      <p id="eval-methodology-source" class="card-caption"></p>
    `;
    summaryCard.after(methodologyCard);

    const comparisonHeading = document.getElementById("eval-table-heading");
    comparisonHeading.classList.remove("sr-only");
    comparisonHeading.classList.add("card-title");
    comparisonHeading.textContent = "Top five retrieved documents";

    function syncExperimentButtons() {
      experimentButtons.forEach(function (btn) {
        const isActive = btn.dataset.evalExperiment === activeExperiment;
        btn.classList.toggle("active", isActive);
        btn.setAttribute("aria-pressed", String(isActive));
      });
    }

    function formatMetric(value) {
      return Number(value).toFixed(4);
    }

    function formatChange(value) {
      const number = Number(value);
      return (number > 0 ? "+" : "") + number.toFixed(4);
    }

    function changeClass(value) {
      if (value > 0) return "evaluation-positive";
      if (value < 0) return "evaluation-negative";
      return "evaluation-neutral";
    }

    async function fetchData(url) {
      const response = await fetch(url, { cache: "no-store" });
      if (!response.ok) {
        throw new Error("Server error: " + response.status);
      }
      const data = await response.json();
      if (data.status !== "ok") {
        throw new Error(data.message || "Evaluation unavailable.");
      }
      return data;
    }

    function renderMetrics(data) {
      metricFields.forEach(function (metric) {
        const original = data.original.metrics[metric.key];
        const reformulated = data.reformulated.metrics[metric.key];
        const change = data.changes[metric.key];

        metric.value.textContent = formatMetric(reformulated);
        metric.baseline.replaceChildren();

        const baselineText = document.createElement("span");
        baselineText.textContent = "Original: " + formatMetric(original);

        const revisedText = document.createElement("span");
        revisedText.textContent = "Reformulated score shown above";

        const changeText = document.createElement("strong");
        changeText.className = changeClass(change);
        changeText.textContent = "Change: " + formatChange(change);

        metric.baseline.appendChild(baselineText);
        metric.baseline.appendChild(document.createElement("br"));
        metric.baseline.appendChild(revisedText);
        metric.baseline.appendChild(document.createElement("br"));
        metric.baseline.appendChild(changeText);
      });
    }

    function renderDocuments(container, documents) {
      container.replaceChildren();
      if (!documents.length) {
        container.textContent = "No retrieved documents.";
        return;
      }

      documents.forEach(function (documentData) {
        const card = document.createElement("div");
        card.className = "evaluation-document";

        let relevanceLabel;
        let relevanceClass;
        if (!documentData.is_judged) {
          relevanceLabel = "Unjudged";
          relevanceClass = "is-unjudged";
        } else if (documentData.is_relevant) {
          relevanceLabel = "Relevant";
          relevanceClass = "is-relevant";
        } else {
          relevanceLabel = "Non-relevant";
          relevanceClass = "is-non-relevant";
        }
        card.classList.add(relevanceClass);

        const rank = document.createElement("small");
        rank.textContent = "Rank " + documentData.rank;

        const link = document.createElement("a");
        link.className = "evaluation-doc-link";
        link.href = "text-index.html?doc_id=" + encodeURIComponent(documentData.doc_id);
        link.textContent = documentData.doc_id;

        const title = document.createElement("p");
        title.className = "evaluation-doc-title";
        title.textContent = documentData.title;

        const score = document.createElement("span");
        score.className = "evaluation-doc-score";
        score.textContent =
          "Similarity: " + (documentData.similarity_score * 100).toFixed(2) + "%";

        const relevance = document.createElement("span");
        relevance.className = "evaluation-relevance-label " + relevanceClass;
        relevance.textContent = relevanceLabel;

        card.appendChild(rank);
        card.appendChild(link);
        card.appendChild(title);
        card.appendChild(score);
        card.appendChild(relevance);
        container.appendChild(card);
      });
    }

    function renderQuery(data) {
      activeQuery.textContent = data.query_id + ": " + data.original_query;
      relevantDocs.textContent = data.relevant_doc_ids.join(", ");

      document.getElementById("eval-information-need").textContent =
        "[" + data.experiment_label + "] Information need: " + data.information_need +
        (data.added_terms && data.added_terms.length
          ? " · Added terms: +" + data.added_terms.join(", +")
          : "") +
        (data.applied_rules ? " · Rules: " + data.applied_rules : "");

      document.getElementById("eval-original-query").textContent = data.original_query;
      document.getElementById("eval-reformulated-query").textContent = data.reformulated_query;

      document.getElementById("eval-original-count").textContent =
        data.original.relevant_retrieved_count + " relevant / " +
        data.original.retrieved_count + " retrieved" +
        (data.original.unjudged_count ? " (" + data.original.unjudged_count + " unjudged)" : "");

      document.getElementById("eval-reformulated-count").textContent =
        data.reformulated.relevant_retrieved_count + " relevant / " +
        data.reformulated.retrieved_count + " retrieved" +
        (data.reformulated.unjudged_count ? " (" + data.reformulated.unjudged_count + " unjudged)" : "");

      renderMetrics(data);
      renderDocuments(baselineDocs, data.original.documents);
      renderDocuments(reformulatedDocs, data.reformulated.documents);

      const originalF1 = data.original.metrics.f1_at_5;
      const reformulatedF1 = data.reformulated.metrics.f1_at_5;
      let conclusion;
      if (reformulatedF1 > originalF1) {
        conclusion = "Reformulation improved F1@5.";
      } else if (reformulatedF1 < originalF1) {
        conclusion = "Reformulation reduced F1@5 (query drift).";
      } else {
        conclusion = "F1@5 remained unchanged.";
      }

      statusNote.textContent =
        conclusion +
        " Judged documents: " + data.total_judged_documents +
        " | Known relevant: " + data.total_judged_relevant;
      statusNote.className =
        "evaluation-status " + changeClass(reformulatedF1 - originalF1);
    }

    function clearQuery() {
      activeQuery.textContent = "--";
      relevantDocs.textContent = "--";
      baselineDocs.replaceChildren();
      reformulatedDocs.replaceChildren();
      metricFields.forEach(function (metric) {
        metric.value.textContent = "--";
        metric.baseline.textContent = "Original: --";
      });
      [
        "eval-information-need",
        "eval-original-query",
        "eval-reformulated-query",
        "eval-original-count",
        "eval-reformulated-count"
      ].forEach(function (id) {
        document.getElementById(id).textContent = "";
      });
    }

    function clearSummary() {
      document.getElementById("eval-summary-caption").textContent = "Loading overall evaluation...";
      document.getElementById("eval-summary-chart").replaceChildren();
      document.getElementById("eval-summary-body").replaceChildren();
      document.getElementById("eval-summary-conclusion").textContent = "";
    }

    async function loadQuery(queryId, expectedEpoch, expectedExp) {
      const currentQueryReq = ++queryRequestId;
      clearQuery();
      statusNote.className = "evaluation-status";
      statusNote.textContent = "Loading evaluation results...";

      try {
        const data = await fetchData(
          "/api/evaluation/query/" + encodeURIComponent(queryId) +
          "?experiment=" + encodeURIComponent(expectedExp)
        );
        // Reject stale responses from previous experiment or previous query selection
        if (
          expectedEpoch !== experimentEpoch ||
          expectedExp !== activeExperiment ||
          currentQueryReq !== queryRequestId
        ) {
          return;
        }
        renderQuery(data);
      } catch (error) {
        if (
          expectedEpoch !== experimentEpoch ||
          expectedExp !== activeExperiment ||
          currentQueryReq !== queryRequestId
        ) {
          return;
        }
        statusNote.className = "evaluation-status evaluation-negative";
        statusNote.textContent = error.message;
      }
    }

    function createBar(value, className) {
      const row = document.createElement("div");
      row.className = "evaluation-chart-row";

      const track = document.createElement("div");
      track.className = "evaluation-chart-track";

      const fill = document.createElement("div");
      fill.className = "evaluation-chart-fill " + className;
      fill.style.width = Math.max(0, Math.min(100, value * 100)) + "%";
      track.appendChild(fill);

      const number = document.createElement("strong");
      number.textContent = (value * 100).toFixed(2) + "%";

      row.appendChild(track);
      row.appendChild(number);
      return row;
    }

    function renderSummary(data) {
      document.getElementById("eval-summary-title").textContent =
        "Overall evaluation — " + data.experiment_label;

      document.getElementById("eval-summary-caption").textContent =
        "Mean metrics across " + data.query_count +
        " evaluated queries (k = " + data.top_k + "). " +
        (data.judgments_note || "");

      const chart = document.getElementById("eval-summary-chart");
      const tableBody = document.getElementById("eval-summary-body");
      chart.replaceChildren();
      tableBody.replaceChildren();

      metricFields.forEach(function (metric) {
        const original = data.original[metric.key];
        const reformulated = data.reformulated[metric.key];
        const change = data.changes[metric.key];

        const group = document.createElement("div");
        group.className = "evaluation-chart-group";
        const heading = document.createElement("strong");
        heading.textContent = metric.label;
        group.appendChild(heading);
        group.appendChild(createBar(original, "is-original"));
        group.appendChild(createBar(reformulated, "is-reformulated"));
        chart.appendChild(group);

        const row = document.createElement("tr");
        [
          metric.label,
          formatMetric(original),
          formatMetric(reformulated),
          formatChange(change)
        ].forEach(function (val, idx) {
          const cell = document.createElement("td");
          cell.textContent = val;
          if (idx === 3) {
            cell.className = changeClass(change);
          }
          row.appendChild(cell);
        });
        tableBody.appendChild(row);
      });

      const difference = data.changes.f1_at_5;
      const conclusion = document.getElementById("eval-summary-conclusion");
      const unjudgedTotal = data.unjudged_reformulated_total || 0;

      let summaryMsg;
      if (difference > 0) {
        summaryMsg =
          "[" + data.experiment_label + "] Reformulated queries achieved higher mean F1@5 (" +
          formatMetric(data.reformulated.f1_at_5) + " vs. " + formatMetric(data.original.f1_at_5) +
          ", " + formatChange(difference) + ").";
      } else if (difference < 0) {
        summaryMsg =
          "[" + data.experiment_label + "] Original queries achieved higher mean F1@5 (" +
          formatMetric(data.original.f1_at_5) + " vs. " + formatMetric(data.reformulated.f1_at_5) +
          ", " + formatChange(difference) + ").";
      } else {
        summaryMsg =
          "[" + data.experiment_label + "] Mean F1@5 remained unchanged (" +
          formatMetric(data.original.f1_at_5) + ").";
      }

      if (unjudgedTotal > 0) {
        summaryMsg +=
          " Note: " + unjudgedTotal +
          " top-5 reformulated document(s) remain unjudged and are not counted as known relevant.";
      } else if (data.experiment === "synonym") {
        summaryMsg +=
          " Controlled synonym expansion improved effectiveness on vocabulary-mismatch queries while introducing query drift on broader terms. All top-5 documents across both runs were evaluated under the extended relevance pool (which includes AI-assisted relevance annotations for newly retrieved documents).";
      } else {
        summaryMsg +=
          " All top-5 documents were evaluated against the reviewed relevance pool, illustrating how manual query changes can shift TF-IDF term weights and introduce query drift.";
      }

      conclusion.textContent = summaryMsg;

      const sourceEl = document.getElementById("eval-methodology-source");
      if (sourceEl) {
        sourceEl.textContent =
          "Dataset: Amazon Reviews 2023 (Electronics). Active evaluation method: " +
          data.experiment_label + ". " + (data.judgments_note || "");
      }
    }

    async function loadExperiment(experimentKey) {
      activeExperiment = experimentKey;
      const currentEpoch = ++experimentEpoch;
      const preservedQueryId = querySelect.value;

      syncExperimentButtons();
      querySelect.disabled = true;
      clearQuery();
      clearSummary();
      statusNote.className = "evaluation-status";
      statusNote.textContent = "Loading evaluation queries...";

      // Load queries list and overall summary in parallel under the same epoch guard
      const queriesPromise = fetchData(
        "/api/evaluation/queries?experiment=" + encodeURIComponent(experimentKey)
      );
      const summaryPromise = fetchData(
        "/api/evaluation/summary?experiment=" + encodeURIComponent(experimentKey)
      );

      try {
        const data = await queriesPromise;
        if (currentEpoch !== experimentEpoch || experimentKey !== activeExperiment) {
          return;
        }

        querySelect.replaceChildren();
        data.queries.forEach(function (query) {
          const option = document.createElement("option");
          option.value = query.query_id;
          option.textContent = query.query_id + ": " + query.original_query;
          querySelect.appendChild(option);
        });

        if (!data.queries.length) {
          throw new Error("No evaluation queries available.");
        }

        // Keep the same query_id selected when switching experiments if available
        const hasPreserved = data.queries.some(function (q) {
          return q.query_id === preservedQueryId;
        });
        if (hasPreserved) {
          querySelect.value = preservedQueryId;
        }

        querySelect.disabled = false;
        await loadQuery(querySelect.value, currentEpoch, experimentKey);
      } catch (error) {
        if (currentEpoch !== experimentEpoch || experimentKey !== activeExperiment) {
          return;
        }
        statusNote.className = "evaluation-status evaluation-negative";
        statusNote.textContent = error.message;
      }

      try {
        const summary = await summaryPromise;
        if (currentEpoch !== experimentEpoch || experimentKey !== activeExperiment) {
          return;
        }
        renderSummary(summary);
      } catch (error) {
        if (currentEpoch !== experimentEpoch || experimentKey !== activeExperiment) {
          return;
        }
        document.getElementById("eval-summary-caption").textContent = error.message;
      }
    }

    experimentButtons.forEach(function (btn) {
      btn.addEventListener("click", function () {
        const nextExp = btn.dataset.evalExperiment;
        if (!nextExp || nextExp === activeExperiment) return;
        loadExperiment(nextExp);
      });
    });

    querySelect.addEventListener("change", function () {
      loadQuery(querySelect.value, experimentEpoch, activeExperiment);
    });

    // Always start on Team Saved Evaluation (Primary)
    loadExperiment("team");
  });
})();
