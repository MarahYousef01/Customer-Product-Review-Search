
(function () {
  "use strict";

  document.addEventListener("DOMContentLoaded", function () {

    const docForm = document.getElementById("doc-inspect-form");
    const docInput = document.getElementById("doc-id-input");
    const docButton = document.getElementById("doc-inspect-btn");
    const docStatus = document.getElementById("doc-inspect-status");

    const originalText = document.getElementById("original-text-content");
    const processedText = document.getElementById("preprocessed-text-content");
    const tokenList = document.getElementById("token-list");
    const indexBody = document.getElementById("positional-index-body");

    const phraseForm = document.getElementById("phrase-verify-form");
    const phraseInput = document.getElementById("phrase-query-input");
    const phraseButton = document.getElementById("phrase-verify-btn");
    const phraseHeading = document.getElementById("phrase-test-label");

    const beforeReload = document.getElementById("phrase-before-reload");
    const afterReload = document.getElementById("phrase-after-reload");
    const reloadStatus = document.getElementById("phrase-reload-status");

    // Create document statistics
    const stats = document.createElement("div");

    stats.className = "index-statistics";

    originalText.before(stats);

    // Create statistics cards
    function renderStatistics(data) {

      stats.replaceChildren();

      const values = [
        ["Original tokens", data.original_token_count],
        ["Processed tokens", data.processed_token_count],
        ["Unique terms", data.unique_term_count]
      ];

      values.forEach(function ([label, value]) {

        const card = document.createElement("div");

        card.className = "index-stat";

        const caption = document.createElement("span");

        caption.textContent = label;

        const number = document.createElement("strong");

        number.textContent = value;

        card.appendChild(caption);
        card.appendChild(number);

        stats.appendChild(card);

      });
    }

    // Clear previous document information
    function clearDocument() {

      originalText.textContent = "Select a document to inspect.";

      processedText.textContent = "";

      tokenList.replaceChildren();

      indexBody.replaceChildren();

      stats.replaceChildren();

    }

    // Render original normalized tokens
    function renderTokens(tokens) {

      tokenList.replaceChildren();

      tokens.forEach(function (token) {

        const pill = document.createElement("span");

        pill.className = "token-pill";

        pill.appendChild(
          document.createTextNode(token.term + " ")
        );

        const position = document.createElement("span");

        position.className = "token-pos";

        position.textContent = token.position;

        pill.appendChild(position);

        tokenList.appendChild(pill);

      });
    }

    // Render actual positional index postings
    function renderPostings(postings) {

      indexBody.replaceChildren();

      postings.forEach(function (posting) {

        const row = document.createElement("tr");

        const termCell = document.createElement("td");

        const termBadge = document.createElement("span");

        termBadge.className = "term-badge";

        termBadge.textContent = posting.term;

        termCell.appendChild(termBadge);

        const positionsCell = document.createElement("td");

        positionsCell.className = "mono-text";

        positionsCell.textContent =
          posting.doc_id +
          ": [" +
          posting.positions.join(", ") +
          "]";

        row.appendChild(termCell);
        row.appendChild(positionsCell);

        indexBody.appendChild(row);

      });
    }

    // Inspect a document through FastAPI
    async function inspectDocument(event) {

      if (event) event.preventDefault();

      const docId = docInput.value.trim().toUpperCase();

      clearDocument();

      docStatus.classList.remove("index-error");

      if (!docId) {

        docStatus.textContent = "Please enter a document ID.";

        return;
      }

      docInput.value = docId;

      docButton.disabled = true;

      docStatus.textContent = "Loading document...";

      try {

        const response = await fetch(
          "/api/text-index/document/" +
          encodeURIComponent(docId)
        );

        if (!response.ok) {

          throw new Error(
            "Server error: " + response.status
          );

        }

        const data = await response.json();

        if (data.status !== "ok") {

          throw new Error(
            data.message || "Document inspection failed."
          );

        }

        originalText.textContent = data.original_text;

        processedText.textContent = data.processed_text;

        renderStatistics(data);

        renderTokens(data.tokens);

        renderPostings(data.postings);

        docStatus.textContent =
          "Document " +
          data.doc_id +
          " loaded successfully.";

      } catch (error) {

        clearDocument();

        docStatus.textContent = error.message;

        docStatus.classList.add("index-error");

      } finally {

        docButton.disabled = false;

      }
    }

    // Render document IDs from phrase search
    function renderDocumentIds(container, ids) {

      container.replaceChildren();

      const count = document.createElement("p");

      count.className = "phrase-result-count";

      count.textContent =
        ids.length.toLocaleString() +
        " matching documents";

      container.appendChild(count);

      if (!ids.length) {

        const empty = document.createElement("span");

        empty.className = "card-caption";

        empty.textContent = "No matching documents.";

        container.appendChild(empty);

        return;
      }

      // Show the first 10 document IDs
      ids.slice(0, 10).forEach(function (id) {

        const badge = document.createElement("span");

        badge.className = "doc-badge";

        badge.textContent = id;

        container.appendChild(badge);

      });

      // Allow viewing the complete result list
      if (ids.length > 10) {

        const details = document.createElement("details");

        details.className = "phrase-all-results";

        const summary = document.createElement("summary");

        summary.textContent =
          "Show remaining " +
          (ids.length - 10) +
          " documents";

        const allIds = document.createElement("div");

        allIds.className = "doc-badge-row";

        ids.slice(10).forEach(function (id) {

          const badge = document.createElement("span");

          badge.className = "doc-badge";

          badge.textContent = id;

          allIds.appendChild(badge);

        });

        details.appendChild(summary);

        details.appendChild(allIds);

        container.appendChild(details);

      }
    }

    // Verify phrase search before and after index reload
    async function verifyPhrase(event) {

      if (event) event.preventDefault();

      const phrase = phraseInput.value
        .trim()
        .replace(/^"|"$/g, "")
        .trim();

      beforeReload.replaceChildren();

      afterReload.replaceChildren();

      reloadStatus.classList.remove(
        "is-verified",
        "is-failed"
      );

      if (!phrase) {

        reloadStatus.textContent =
          "Please enter a valid phrase.";

        reloadStatus.classList.add("is-failed");

        return;
      }

      phraseHeading.textContent =
        'Phrase verification: "' + phrase + '"';

      phraseButton.disabled = true;

      reloadStatus.textContent =
        "Reloading index and comparing results...";

      try {

        const response = await fetch(
          "/api/text-index/verify-phrase?q=" +
          encodeURIComponent(phrase)
        );

        if (!response.ok) {

          throw new Error(
            "Server error: " + response.status
          );

        }

        const data = await response.json();

        if (data.status !== "ok") {

          throw new Error(
            data.message || "Verification failed."
          );

        }

        renderDocumentIds(
          beforeReload,
          data.before_doc_ids
        );

        renderDocumentIds(
          afterReload,
          data.after_doc_ids
        );

        if (data.verified) {

          reloadStatus.classList.add("is-verified");

          reloadStatus.textContent =
            "Verified: identical results before and after reload.";

          if (data.before_count === 0) {

            reloadStatus.textContent +=
              " Both searches returned no matches.";

          }

        } else {

          reloadStatus.classList.add("is-failed");

          reloadStatus.textContent =
            "Verification failed: results differ.";

        }

      } catch (error) {

        reloadStatus.classList.add("is-failed");

        reloadStatus.textContent = error.message;

      } finally {

        phraseButton.disabled = false;

      }
    }

    // Remove all visual placeholders
    document.querySelectorAll(".placeholder-banner")
      .forEach(function (element) {

        element.remove();

      });

    clearDocument();

    beforeReload.replaceChildren();

    afterReload.replaceChildren();

    docInput.placeholder =
      "Enter Document ID (e.g., R05569)";

    docStatus.textContent =
      "Enter a document ID to inspect its text and index.";

    phraseHeading.textContent =
      "Phrase reload verification";

    reloadStatus.textContent =
      "Enter a phrase to verify index consistency.";

    const tokenCaption = tokenList.previousElementSibling;

    if (tokenCaption) {

      tokenCaption.textContent =
        "Normalized tokens with 0-based positions. Stopwords are preserved for exact phrase and proximity search.";

    }

    const processedLabel = processedText.previousElementSibling;

    if (processedLabel) {

      processedLabel.textContent =
        "Preprocessed text (Ranked and Boolean Search)";

    }

    document.querySelectorAll(".site-footer span")
      .forEach(function (element) {

        element.textContent = element.textContent.replace(
          " (Frontend Prototype)",
          ""
        );

      });

    // Register form events
    docForm.addEventListener(
      "submit",
      inspectDocument
    );

    phraseForm.addEventListener(
      "submit",
      verifyPhrase
    );

    // Load a real example document
    const params = new URLSearchParams(
      window.location.search
    );

    docInput.value =
      params.get("doc_id") || "R05569";

    phraseInput.value = "battery life";

    inspectDocument();

  });

})();
