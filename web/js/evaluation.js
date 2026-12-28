
(function () {
  "use strict";

  document.addEventListener("DOMContentLoaded", function () {

    const querySelect = document.getElementById(
      "eval-query-select"
    );

    const activeQuery = document.getElementById(
      "eval-active-query"
    );

    const relevantDocs = document.getElementById(
      "eval-relevant-docs"
    );

    const contextBar = document.getElementById(
      "eval-query-context"
    );

    const comparisonCard = document.getElementById(
      "eval-comparison-card"
    );

    const baselineDocs = document.getElementById(
      "eval-baseline-docs"
    );

    const reformulatedDocs = document.getElementById(
      "eval-reformulated-docs"
    );

    const metricFields = [
      {
        key: "precision_at_5",
        label: "Precision@5",
        value: document.getElementById(
          "precision-at-5-value"
        ),
        baseline: document.getElementById(
          "precision-at-5-baseline"
        )
      },
      {
        key: "recall_at_5_pool",
        label: "Recall@5 (pool)",
        value: document.getElementById(
          "recall-at-5-value"
        ),
        baseline: document.getElementById(
          "recall-at-5-baseline"
        )
      },
      {
        key: "f1_at_5",
        label: "F1@5",
        value: document.getElementById(
          "f1-at-5-value"
        ),
        baseline: document.getElementById(
          "f1-at-5-baseline"
        )
      }
    ];

    let requestId = 0;


    // Remove prototype placeholders
    document.querySelectorAll(".placeholder-banner")
      .forEach(function (element) {
        element.remove();
      });

    document.querySelectorAll(".site-footer span")
      .forEach(function (element) {
        element.textContent =
          element.textContent.replace(
            " (Frontend Prototype)", ""
          );
      });

    querySelect.replaceChildren();
    baselineDocs.replaceChildren();
    reformulatedDocs.replaceChildren();

    activeQuery.textContent = "--";
    relevantDocs.textContent = "--";


    // Update metric labels
    metricFields.forEach(function (metric) {

      const card = metric.value.closest(".kpi-card");

      const heading = card.querySelector(".kpi-label");

      heading.textContent = metric.label;

    });


    // Create status message
    const statusNote = document.createElement("p");

    statusNote.className = "evaluation-status";

    statusNote.setAttribute("aria-live", "polite");

    contextBar.after(statusNote);


    // Create query information card
    const queryInfo = document.createElement("section");

    queryInfo.className = "card evaluation-query-info";

    queryInfo.innerHTML = `
      <h2 class="card-title">Query comparison</h2>

      <p id="eval-information-need"
         class="card-caption"></p>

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


    // Create overall evaluation section
    const summaryCard = document.createElement("section");

    summaryCard.className = "card evaluation-summary-card";

    summaryCard.innerHTML = `
      <h2 class="card-title">
        Overall evaluation
      </h2>

      <p id="eval-summary-caption"
         class="card-caption"></p>

      <div class="evaluation-chart-legend">
        <span>
          <i class="evaluation-legend-original"></i>
          Original
        </span>

        <span>
          <i class="evaluation-legend-reformulated"></i>
          Reformulated
        </span>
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

      <p id="eval-summary-conclusion"
         class="evaluation-conclusion"></p>
    `;

    comparisonCard.after(summaryCard);


    // Create methodology section
    const methodologyCard =
      document.createElement("section");

    methodologyCard.className =
      "card evaluation-methodology";

    methodologyCard.innerHTML = `
      <h2 class="card-title">
        Evaluation methodology
      </h2>

      <div class="evaluation-formulas">

        <div>
          <strong>Precision@5</strong>
          <p>Relevant retrieved documents / 5</p>
        </div>

        <div>
          <strong>Recall@5 (pool)</strong>
          <p>
            Relevant retrieved documents /
            Total judged relevant documents
          </p>
        </div>

        <div>
          <strong>F1@5</strong>
          <p>
            2 × Precision × Recall /
            (Precision + Recall)
          </p>
        </div>

      </div>

      <p class="card-caption">
        Both runs use the same corpus, TF-IDF ranker,
        cosine similarity, relevance judgments,
        and retrieval cutoff of five documents.
      </p>

      <p class="card-caption">
        Recall is pool-based and does not measure
        all potentially relevant documents in the corpus.
        Unjudged documents are not counted as known relevant.
      </p>

      <p class="card-caption">
        Source: comparison_metrics.csv,
        comparison_results.csv and
        step1_judgments_reviewed.csv.
        Results represent the team's saved evaluation runs.
      </p>
    `;

    summaryCard.after(methodologyCard);


    // Add visible comparison heading
    const comparisonHeading = document.getElementById(
      "eval-table-heading"
    );

    comparisonHeading.classList.remove("sr-only");

    comparisonHeading.classList.add("card-title");

    comparisonHeading.textContent =
      "Top five retrieved documents";


    // Update relevance legend
    const legend = comparisonCard.querySelector(
      ".legend-row"
    );

    legend.replaceChildren();

    [
      ["is-relevant", "Relevant"],
      ["is-non-relevant", "Non-relevant"],
      ["is-unjudged", "Unjudged"]
    ].forEach(function ([className, label]) {

      const item = document.createElement("span");

      item.className = "legend-item";

      const swatch = document.createElement("span");

      swatch.className =
        "legend-swatch " + className;

      const text = document.createElement("span");

      text.textContent = label;

      item.appendChild(swatch);
      item.appendChild(text);

      legend.appendChild(item);

    });


    // Format metrics
    function formatMetric(value) {

      return Number(value).toFixed(4);

    }


    function formatChange(value) {

      const number = Number(value);

      return (
        number > 0 ? "+" : ""
      ) + number.toFixed(4);

    }


    function changeClass(value) {

      if (value > 0) return "evaluation-positive";

      if (value < 0) return "evaluation-negative";

      return "evaluation-neutral";

    }


    // Request evaluation data
    async function fetchData(url) {

      const response = await fetch(url, {
        cache: "no-store"
      });

      if (!response.ok) {

        throw new Error(
          "Server error: " + response.status
        );

      }

      const data = await response.json();

      if (data.status !== "ok") {

        throw new Error(
          data.message || "Evaluation unavailable."
        );

      }

      return data;
    }


    // Render query-specific metrics
    function renderMetrics(data) {

      metricFields.forEach(function (metric) {

        const original =
          data.original.metrics[metric.key];

        const reformulated =
          data.reformulated.metrics[metric.key];

        const change =
          data.changes[metric.key];

        metric.value.textContent =
          formatMetric(reformulated);

        metric.baseline.replaceChildren();

        const baselineText =
          document.createElement("span");

        baselineText.textContent =
          "Original: " + formatMetric(original);

        const revisedText =
          document.createElement("span");

        revisedText.textContent =
          "Reformulated score shown above";

        const changeText =
          document.createElement("strong");

        changeText.className =
          changeClass(change);

        changeText.textContent =
          "Change: " + formatChange(change);

        metric.baseline.appendChild(baselineText);

        metric.baseline.appendChild(
          document.createElement("br")
        );

        metric.baseline.appendChild(revisedText);

        metric.baseline.appendChild(
          document.createElement("br")
        );

        metric.baseline.appendChild(changeText);

      });

    }


    // Render retrieved documents and relevance
    function renderDocuments(container, documents) {

      container.replaceChildren();

      if (!documents.length) {

        container.textContent =
          "No retrieved documents.";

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

        rank.textContent =
          "Rank " + documentData.rank;

        const link = document.createElement("a");

        link.className = "evaluation-doc-link";

        link.href =
          "text-index.html?doc_id=" +
          encodeURIComponent(documentData.doc_id);

        link.textContent = documentData.doc_id;

        const title = document.createElement("p");

        title.className = "evaluation-doc-title";

        title.textContent = documentData.title;

        const score = document.createElement("span");

        score.className = "evaluation-doc-score";

        score.textContent =
          "Similarity: " +
          (
            documentData.similarity_score * 100
          ).toFixed(2) + "%";

        const relevance = document.createElement("span");

        relevance.className =
          "evaluation-relevance-label " +
          relevanceClass;

        relevance.textContent = relevanceLabel;

        card.appendChild(rank);
        card.appendChild(link);
        card.appendChild(title);
        card.appendChild(score);
        card.appendChild(relevance);

        container.appendChild(card);

      });

    }


    // Render selected query
    function renderQuery(data) {

      activeQuery.textContent =
        data.query_id + ": " + data.original_query;

      relevantDocs.textContent =
        data.relevant_doc_ids.join(", ");

      document.getElementById(
        "eval-information-need"
      ).textContent =
        "Information need: " + data.information_need;

      document.getElementById(
        "eval-original-query"
      ).textContent = data.original_query;

      document.getElementById(
        "eval-reformulated-query"
      ).textContent = data.reformulated_query;

      document.getElementById(
        "eval-original-count"
      ).textContent =
        data.original.relevant_retrieved_count +
        " relevant / " +
        data.original.retrieved_count +
        " retrieved";

      document.getElementById(
        "eval-reformulated-count"
      ).textContent =
        data.reformulated.relevant_retrieved_count +
        " relevant / " +
        data.reformulated.retrieved_count +
        " retrieved";

      renderMetrics(data);

      renderDocuments(
        baselineDocs,
        data.original.documents
      );

      renderDocuments(
        reformulatedDocs,
        data.reformulated.documents
      );

      const originalF1 =
        data.original.metrics.f1_at_5;

      const reformulatedF1 =
        data.reformulated.metrics.f1_at_5;

      let conclusion;

      if (reformulatedF1 > originalF1) {

        conclusion =
          "Reformulation improved F1@5.";

      } else if (reformulatedF1 < originalF1) {

        conclusion =
          "Reformulation reduced F1@5.";

      } else {

        conclusion =
          "F1@5 remained unchanged.";

      }

      statusNote.textContent =
        conclusion +
        " Judged documents: " +
        data.total_judged_documents +
        " | Known relevant: " +
        data.total_judged_relevant;

      statusNote.className =
        "evaluation-status " +
        changeClass(reformulatedF1 - originalF1);

    }


    // Clear query-specific values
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


    // Load query-specific evaluation
    async function loadQuery(queryId) {

      const currentRequest = ++requestId;

      clearQuery();

      statusNote.className = "evaluation-status";

      statusNote.textContent =
        "Loading evaluation results...";

      try {

        const data = await fetchData(
          "/api/evaluation/query/" +
          encodeURIComponent(queryId)
        );

        if (currentRequest !== requestId) return;

        renderQuery(data);

      } catch (error) {

        if (currentRequest !== requestId) return;

        statusNote.className =
          "evaluation-status evaluation-negative";

        statusNote.textContent = error.message;

      }

    }


    // Create a metric comparison bar
    function createBar(value, className) {

      const row = document.createElement("div");

      row.className = "evaluation-chart-row";

      const track = document.createElement("div");

      track.className = "evaluation-chart-track";

      const fill = document.createElement("div");

      fill.className =
        "evaluation-chart-fill " + className;

      fill.style.width =
        Math.max(
          0,
          Math.min(100, value * 100)
        ) + "%";

      track.appendChild(fill);

      const number = document.createElement("strong");

      number.textContent =
        (value * 100).toFixed(2) + "%";

      row.appendChild(track);
      row.appendChild(number);

      return row;

    }


    // Render overall evaluation
    function renderSummary(data) {

      document.getElementById(
        "eval-summary-caption"
      ).textContent =
        "Mean metrics across " +
        data.query_count +
        " evaluated queries, with k = " +
        data.top_k + ".";

      const chart = document.getElementById(
        "eval-summary-chart"
      );

      const tableBody = document.getElementById(
        "eval-summary-body"
      );

      chart.replaceChildren();

      tableBody.replaceChildren();

      metricFields.forEach(function (metric) {

        const original = data.original[metric.key];

        const reformulated =
          data.reformulated[metric.key];

        const change = data.changes[metric.key];

        const group = document.createElement("div");

        group.className = "evaluation-chart-group";

        const heading = document.createElement("strong");

        heading.textContent = metric.label;

        group.appendChild(heading);

        group.appendChild(
          createBar(original, "is-original")
        );

        group.appendChild(
          createBar(reformulated, "is-reformulated")
        );

        chart.appendChild(group);

        const row = document.createElement("tr");

        [
          metric.label,
          formatMetric(original),
          formatMetric(reformulated),
          formatChange(change)
        ].forEach(function (value, index) {

          const cell = document.createElement("td");

          cell.textContent = value;

          if (index === 3) {

            cell.className = changeClass(change);

          }

          row.appendChild(cell);

        });

        tableBody.appendChild(row);

      });

      const difference = data.changes.f1_at_5;

      const conclusion = document.getElementById(
        "eval-summary-conclusion"
      );

      if (difference < 0) {

        conclusion.textContent =
          "The original queries achieved higher mean " +
          "F1@5. The tested reformulations did not " +
          "improve overall retrieval effectiveness.";

      } else if (difference > 0) {

        conclusion.textContent =
          "The tested reformulations improved " +
          "mean F1@5.";

      } else {

        conclusion.textContent =
          "Mean F1@5 remained unchanged.";

      }

    }


    // Load available evaluation queries
    async function initialize() {

      querySelect.disabled = true;

      clearQuery();

      statusNote.textContent =
        "Loading evaluation queries...";

      try {

        const data = await fetchData(
          "/api/evaluation/queries"
        );

        querySelect.replaceChildren();

        data.queries.forEach(function (query) {

          const option =
            document.createElement("option");

          option.value = query.query_id;

          option.textContent =
            query.query_id + ": " +
            query.original_query;

          querySelect.appendChild(option);

        });

        if (!data.queries.length) {

          throw new Error(
            "No evaluation queries available."
          );

        }

        querySelect.disabled = false;

        await loadQuery(querySelect.value);

      } catch (error) {

        statusNote.className =
          "evaluation-status evaluation-negative";

        statusNote.textContent = error.message;

      }

      try {

        const summary = await fetchData(
          "/api/evaluation/summary"
        );

        renderSummary(summary);

      } catch (error) {

        document.getElementById(
          "eval-summary-caption"
        ).textContent = error.message;

      }

    }


    querySelect.addEventListener(
      "change",
      function () {

        loadQuery(querySelect.value);

      }
    );


    initialize();

  });

})();
