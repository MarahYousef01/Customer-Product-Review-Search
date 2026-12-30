(function () {
  "use strict";

  document.addEventListener("DOMContentLoaded", function () {
    // 1. Document inspection elements
    const docForm = document.getElementById("doc-inspect-form");
    const docInput = document.getElementById("doc-id-input");
    const docButton = document.getElementById("doc-inspect-btn");
    const docStatus = document.getElementById("doc-inspect-status");
    const originalText = document.getElementById("original-text-content");
    const processedText = document.getElementById("preprocessed-text-content");
    const tokenList = document.getElementById("token-list");
    const indexBody = document.getElementById("positional-index-body");

    // 2. Controlled preprocessing comparison elements
    const compareForm = document.getElementById("preprocessing-compare-form");
    const compareDocInput = document.getElementById("compare-doc-id-input");
    const compareQueryInput = document.getElementById("compare-query-input");
    const compareBtn = document.getElementById("preprocessing-compare-btn");
    const compareStatus = document.getElementById("preprocessing-compare-status");
    const compareResults = document.getElementById("preprocessing-compare-results");

    // 3. Multi-document term postings elements
    const termForm = document.getElementById("term-postings-form");
    const termInput = document.getElementById("term-postings-input");
    const termBtn = document.getElementById("term-postings-btn");
    const termStatus = document.getElementById("term-postings-status");
    const termResults = document.getElementById("term-postings-results");
    const termBody = document.getElementById("term-postings-body");
    const termPagination = document.getElementById("term-postings-pagination");

    // 4. Phrase search trace elements
    const traceForm = document.getElementById("phrase-trace-form");
    const traceInput = document.getElementById("phrase-trace-input");
    const traceBtn = document.getElementById("phrase-trace-btn");
    const traceStatus = document.getElementById("phrase-trace-status");
    const traceResults = document.getElementById("phrase-trace-results");

    // 5. Phrase reload verification elements
    const phraseForm = document.getElementById("phrase-verify-form");
    const phraseInput = document.getElementById("phrase-query-input");
    const phraseButton = document.getElementById("phrase-verify-btn");
    const phraseHeading = document.getElementById("phrase-test-label");
    const beforeReload = document.getElementById("phrase-before-reload");
    const afterReload = document.getElementById("phrase-after-reload");
    const reloadStatus = document.getElementById("phrase-reload-status");

    // Create document statistics strip
    const stats = document.createElement("div");
    stats.className = "index-statistics";
    originalText.before(stats);

    function renderStatistics(data) {
      stats.replaceChildren();
      [
        ["Original tokens", data.original_token_count],
        ["Processed tokens", data.processed_token_count],
        ["Unique terms", data.unique_term_count]
      ].forEach(function ([label, value]) {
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

    function clearDocument() {
      originalText.textContent = "Select a document to inspect.";
      processedText.textContent = "";
      tokenList.replaceChildren();
      indexBody.replaceChildren();
      stats.replaceChildren();
    }

    function renderTokens(tokens) {
      tokenList.replaceChildren();
      tokens.forEach(function (token) {
        const pill = document.createElement("span");
        pill.className = "token-pill";
        pill.appendChild(document.createTextNode(token.term + " "));
        const position = document.createElement("span");
        position.className = "token-pos";
        position.textContent = token.position;
        pill.appendChild(position);
        tokenList.appendChild(pill);
      });
    }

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
          posting.doc_id + ": [" + posting.positions.join(", ") + "]";

        row.appendChild(termCell);
        row.appendChild(positionsCell);
        indexBody.appendChild(row);
      });
    }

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
          "/api/text-index/document/" + encodeURIComponent(docId)
        );
        if (!response.ok) throw new Error("Server error: " + response.status);
        const data = await response.json();
        if (data.status !== "ok") {
          throw new Error(data.message || "Document inspection failed.");
        }

        originalText.textContent = data.original_text;
        processedText.textContent = data.processed_text;
        renderStatistics(data);
        renderTokens(data.tokens);
        renderPostings(data.postings);
        docStatus.textContent = "Document " + data.doc_id + " loaded successfully.";
      } catch (error) {
        clearDocument();
        docStatus.textContent = error.message;
        docStatus.classList.add("index-error");
      } finally {
        docButton.disabled = false;
      }
    }

    // Helper for simple token pills
    function renderSimplePills(container, items, badgeClass) {
      container.replaceChildren();
      if (!items.length) {
        const empty = document.createElement("span");
        empty.className = "card-caption";
        empty.textContent = "None";
        container.appendChild(empty);
        return;
      }
      items.forEach(function (item) {
        const span = document.createElement("span");
        span.className = badgeClass || "token-pill";
        span.textContent = item;
        container.appendChild(span);
      });
    }

    // 2. Controlled preprocessing comparison
    async function runPreprocessingCompare(event) {
      if (event) event.preventDefault();
      const docId = compareDocInput.value.trim().toUpperCase();
      const query = compareQueryInput.value.trim();

      compareStatus.classList.remove("index-error");
      if (!docId || !query) {
        compareStatus.textContent = "Please enter both a Document ID and a query.";
        compareStatus.classList.add("index-error");
        return;
      }

      compareBtn.disabled = true;
      compareStatus.textContent = "Running controlled preprocessing comparison...";

      try {
        const params = new URLSearchParams({ doc_id: docId, q: query });
        const response = await fetch("/api/text-index/preprocessing-compare?" + params.toString());
        if (!response.ok) throw new Error("Server error: " + response.status);
        const data = await response.json();
        if (data.status !== "ok") throw new Error(data.message || "Comparison failed.");

        document.getElementById("retained-counts").textContent =
          "Doc tokens: " + data.retained.document_token_count +
          " · Query tokens: " + data.retained.query_token_count +
          " · All query terms present: " + (data.retained.all_query_terms_present ? "Yes" : "No");

        document.getElementById("removed-counts").textContent =
          "Doc tokens: " + data.removed.document_token_count +
          " · Query tokens: " + data.removed.query_token_count +
          " · All query terms present: " + (data.removed.all_query_terms_present ? "Yes" : "No");

        renderSimplePills(document.getElementById("retained-query-tokens"), data.retained.query_tokens, "token-pill");
        renderSimplePills(document.getElementById("retained-matches"), data.retained.matching_terms, "term-badge");
        renderSimplePills(document.getElementById("retained-doc-tokens"), data.retained.document_tokens, "token-pill");
        document.getElementById("retained-doc-summary").textContent =
          "View document tokens (" + data.retained.document_token_count + ")";

        renderSimplePills(document.getElementById("removed-query-tokens"), data.removed.query_tokens, "token-pill");
        renderSimplePills(document.getElementById("removed-matches"), data.removed.matching_terms, "term-badge");
        renderSimplePills(document.getElementById("removed-doc-tokens"), data.removed.document_tokens, "token-pill");
        document.getElementById("removed-doc-summary").textContent =
          "View document tokens (" + data.removed.document_token_count + ")";

        const removedInfo = data.removed_query_stopwords.length
          ? " Removed query stopwords: " + data.removed_query_stopwords.join(", ") + "."
          : " No stopwords removed from query.";
        const negInfo = data.preserved_negations_query.length
          ? " Preserved query negations: " + data.preserved_negations_query.join(", ") + "."
          : "";

        document.getElementById("preprocessing-compare-explanation").textContent =
          data.explanation + removedInfo + negInfo;

        compareResults.classList.remove("is-hidden");
        compareStatus.textContent = "Comparison complete for " + data.doc_id + ".";
      } catch (error) {
        compareResults.classList.add("is-hidden");
        compareStatus.textContent = error.message;
        compareStatus.classList.add("index-error");
      } finally {
        compareBtn.disabled = false;
      }
    }

    // 3. Multi-document term postings explorer
    async function lookupTermPostings(page = 1) {
      const term = termInput.value.trim();
      termStatus.classList.remove("index-error");
      if (!term) {
        termStatus.textContent = "Enter a term to inspect its postings.";
        termStatus.classList.add("index-error");
        return;
      }

      termBtn.disabled = true;
      termStatus.textContent = "Loading postings...";

      try {
        const params = new URLSearchParams({ page: String(page), page_size: "10" });
        const response = await fetch(
          "/api/text-index/term/" + encodeURIComponent(term) + "?" + params.toString()
        );
        if (!response.ok) throw new Error("Server error: " + response.status);
        const data = await response.json();
        if (data.status !== "ok") throw new Error(data.message || "Postings lookup failed.");

        termBody.replaceChildren();
        termPagination.replaceChildren();

        if (data.document_frequency === 0) {
          termResults.classList.add("is-hidden");
          termStatus.textContent =
            'Normalized term "' + data.normalized_term + '" does not appear in any document (df = 0).';
          return;
        }

        data.postings.forEach(function (entry) {
          const row = document.createElement("tr");
          const docCell = document.createElement("td");
          const badge = document.createElement("span");
          badge.className = "doc-badge";
          badge.textContent = entry.doc_id;
          docCell.appendChild(badge);

          const posCell = document.createElement("td");
          posCell.className = "mono-text";
          posCell.textContent = "[" + entry.positions.join(", ") + "]";

          row.appendChild(docCell);
          row.appendChild(posCell);
          termBody.appendChild(row);
        });

        termStatus.textContent =
          'Normalized term "' + data.normalized_term + '" · Document frequency (df): ' +
          data.document_frequency.toLocaleString() + " · Total occurrences: " +
          data.total_occurrences.toLocaleString() + " · Page " + data.page + " of " + data.total_pages;

        if (data.total_pages > 1) {
          const prev = document.createElement("button");
          prev.type = "button";
          prev.className = "page-btn";
          prev.textContent = "Previous";
          prev.disabled = data.page <= 1;
          prev.addEventListener("click", function () { lookupTermPostings(data.page - 1); });
          termPagination.appendChild(prev);

          const info = document.createElement("span");
          info.className = "card-caption";
          info.style.margin = "0 8px";
          info.textContent = "Page " + data.page + " / " + data.total_pages;
          termPagination.appendChild(info);

          const next = document.createElement("button");
          next.type = "button";
          next.className = "page-btn";
          next.textContent = "Next";
          next.disabled = data.page >= data.total_pages;
          next.addEventListener("click", function () { lookupTermPostings(data.page + 1); });
          termPagination.appendChild(next);
        }

        termResults.classList.remove("is-hidden");
      } catch (error) {
        termResults.classList.add("is-hidden");
        termStatus.textContent = error.message;
        termStatus.classList.add("index-error");
      } finally {
        termBtn.disabled = false;
      }
    }

    // 4. Step-by-step phrase search trace
    async function runPhraseTrace(event) {
      if (event) event.preventDefault();
      const phrase = traceInput.value.trim().replace(/^"|"$/g, "").trim();
      traceStatus.classList.remove("index-error");
      if (!phrase) {
        traceStatus.textContent = "Enter a phrase to trace.";
        traceStatus.classList.add("index-error");
        return;
      }

      traceBtn.disabled = true;
      traceStatus.textContent = "Tracing positional phrase search...";

      try {
        const response = await fetch("/api/text-index/phrase-trace?q=" + encodeURIComponent(phrase));
        if (!response.ok) throw new Error("Server error: " + response.status);
        const data = await response.json();
        if (data.status !== "ok") throw new Error(data.message || "Phrase trace failed.");

        // Step 1: tokens
        const traceTokensEl = document.getElementById("trace-tokens");
        traceTokensEl.replaceChildren();
        data.normalized_tokens.forEach(function (tok, idx) {
          const pill = document.createElement("span");
          pill.className = "token-pill";
          pill.appendChild(document.createTextNode(tok + " "));
          const pos = document.createElement("span");
          pos.className = "token-pos";
          pos.textContent = "+" + idx;
          pill.appendChild(pos);
          traceTokensEl.appendChild(pill);
        });

        // Step 2 & 3: per-term df + candidate intersection
        const summaryEl = document.getElementById("trace-term-summary");
        summaryEl.replaceChildren();
        data.term_postings.forEach(function (tp) {
          const p = document.createElement("p");
          p.className = "card-caption";
          p.style.margin = "4px 0";
          const b = document.createElement("span");
          b.className = "term-badge";
          b.textContent = tp.term;
          p.appendChild(b);
          p.appendChild(document.createTextNode(
            " → " + tp.document_frequency.toLocaleString() + " docs" +
            (tp.sample_doc_ids.length ? " (sample: " + tp.sample_doc_ids.slice(0, 5).join(", ") + ")" : "")
          ));
          summaryEl.appendChild(p);
        });

        document.getElementById("trace-intersection-summary").textContent =
          "Candidate intersection: " + data.candidate_count.toLocaleString() + " document(s)" +
          (data.candidate_sample.length ? " (sample: " + data.candidate_sample.slice(0, 8).join(", ") + ")" : "");

        // Step 4: adjacency checks
        document.getElementById("trace-adjacency-note").textContent = data.adjacency_sample_note;
        const adjBody = document.getElementById("trace-adjacency-body");
        adjBody.replaceChildren();
        if (!data.adjacency_checks.length) {
          const row = document.createElement("tr");
          const cell = document.createElement("td");
          cell.colSpan = 4;
          cell.className = "card-caption";
          cell.textContent = "No candidate documents contain all phrase terms.";
          row.appendChild(cell);
          adjBody.appendChild(row);
        } else {
          data.adjacency_checks.forEach(function (chk) {
            const row = document.createElement("tr");
            const cDoc = document.createElement("td");
            const b = document.createElement("span");
            b.className = "doc-badge";
            b.textContent = chk.doc_id;
            cDoc.appendChild(b);

            const cPos = document.createElement("td");
            cPos.className = "mono-text";
            cPos.textContent = chk.term_positions
              .map(function (tp) { return tp.term + ": [" + tp.positions.join(", ") + "]"; })
              .join(" | ");

            const cStarts = document.createElement("td");
            cStarts.className = "mono-text";
            cStarts.textContent = chk.matched_starts.length
              ? "[" + chk.matched_starts.join(", ") + "]"
              : "[]";

            const cRes = document.createElement("td");
            const chip = document.createElement("span");
            chip.className = chk.matched ? "status-chip is-verified" : "status-chip is-failed";
            chip.textContent = chk.matched ? "Adjacent match" : "Not adjacent";
            cRes.appendChild(chip);

            row.appendChild(cDoc);
            row.appendChild(cPos);
            row.appendChild(cStarts);
            row.appendChild(cRes);
            adjBody.appendChild(row);
          });
        }

        // Step 5: final matches
        document.getElementById("trace-final-summary").textContent =
          data.final_match_count.toLocaleString() + " final matching document(s)" +
          (data.final_match_count > data.final_match_sample.length
            ? " (showing first " + data.final_match_sample.length + ")"
            : "");

        const finalDocsEl = document.getElementById("trace-final-docs");
        finalDocsEl.replaceChildren();
        if (!data.final_match_sample.length) {
          const empty = document.createElement("span");
          empty.className = "card-caption";
          empty.textContent = "No documents matched the exact phrase in order.";
          finalDocsEl.appendChild(empty);
        } else {
          data.final_match_sample.forEach(function (id) {
            const badge = document.createElement("span");
            badge.className = "doc-badge is-relevant";
            badge.textContent = id;
            finalDocsEl.appendChild(badge);
          });
        }

        traceResults.classList.remove("is-hidden");
        traceStatus.textContent = 'Completed trace for "' + data.original_phrase + '".';
      } catch (error) {
        traceResults.classList.add("is-hidden");
        traceStatus.textContent = error.message;
        traceStatus.classList.add("index-error");
      } finally {
        traceBtn.disabled = false;
      }
    }

    // 5. Phrase reload verification
    function renderDocumentIds(container, ids) {
      container.replaceChildren();
      const count = document.createElement("p");
      count.className = "phrase-result-count";
      count.textContent = ids.length.toLocaleString() + " matching documents";
      container.appendChild(count);

      if (!ids.length) {
        const empty = document.createElement("span");
        empty.className = "card-caption";
        empty.textContent = "No matching documents.";
        container.appendChild(empty);
        return;
      }

      ids.slice(0, 10).forEach(function (id) {
        const badge = document.createElement("span");
        badge.className = "doc-badge";
        badge.textContent = id;
        container.appendChild(badge);
      });

      if (ids.length > 10) {
        const details = document.createElement("details");
        details.className = "phrase-all-results";
        const summary = document.createElement("summary");
        summary.textContent = "Show remaining " + (ids.length - 10) + " documents";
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

    async function verifyPhrase(event) {
      if (event) event.preventDefault();
      const phrase = phraseInput.value.trim().replace(/^"|"$/g, "").trim();
      beforeReload.replaceChildren();
      afterReload.replaceChildren();
      reloadStatus.classList.remove("is-verified", "is-failed");

      if (!phrase) {
        reloadStatus.textContent = "Please enter a valid phrase.";
        reloadStatus.classList.add("is-failed");
        return;
      }

      phraseHeading.textContent = 'Phrase reload verification: "' + phrase + '"';
      phraseButton.disabled = true;
      reloadStatus.textContent = "Reloading index and comparing results...";

      try {
        const response = await fetch(
          "/api/text-index/verify-phrase?q=" + encodeURIComponent(phrase)
        );
        if (!response.ok) throw new Error("Server error: " + response.status);
        const data = await response.json();
        if (data.status !== "ok") throw new Error(data.message || "Verification failed.");

        renderDocumentIds(beforeReload, data.before_doc_ids);
        renderDocumentIds(afterReload, data.after_doc_ids);

        if (data.verified) {
          reloadStatus.classList.add("is-verified");
          reloadStatus.textContent =
            "Verified: identical document IDs before and after reload.";
          if (data.before_count === 0) {
            reloadStatus.textContent += " Both searches returned no matches.";
          }
        } else {
          reloadStatus.classList.add("is-failed");
          reloadStatus.textContent = "Verification failed: results differ.";
        }
      } catch (error) {
        reloadStatus.classList.add("is-failed");
        reloadStatus.textContent = error.message;
      } finally {
        phraseButton.disabled = false;
      }
    }

    // Register event listeners
    docForm.addEventListener("submit", inspectDocument);
    compareForm.addEventListener("submit", runPreprocessingCompare);
    termForm.addEventListener("submit", function (e) {
      e.preventDefault();
      lookupTermPostings(1);
    });
    traceForm.addEventListener("submit", runPhraseTrace);
    phraseForm.addEventListener("submit", verifyPhrase);

    // Initial load with real corpus examples
    const params = new URLSearchParams(window.location.search);
    const initialDocId = params.get("doc_id") || "R05569";
    docInput.value = initialDocId;
    compareDocInput.value = initialDocId;
    phraseInput.value = "battery life";

    inspectDocument();
    runPreprocessingCompare();
    lookupTermPostings(1);
    runPhraseTrace();
  });
})();
