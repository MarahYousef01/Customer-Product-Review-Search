
(function () {
  "use strict";

  document.addEventListener("DOMContentLoaded", function () {

    const ratioValue = document.getElementById(
      "compression-ratio-value"
    );

    const savedValue = document.getElementById(
      "space-saved-value"
    );

    const losslessValue = document.getElementById(
      "lossless-status-value"
    );

    const losslessDetail = document.getElementById(
      "lossless-status-detail"
    );

    const originalSize = document.getElementById(
      "original-size-value"
    );

    const compressedSize = document.getElementById(
      "compressed-size-value"
    );

    const originalBar = document.getElementById(
      "original-size-bar"
    );

    const compressedBar = document.getElementById(
      "compressed-size-bar"
    );

    const refreshButton = document.getElementById(
      "refresh-compression-btn"
    );

    const statusNote = document.getElementById(
      "compression-status-note"
    );

    const comparisonCard = document.getElementById(
      "size-comparison-card"
    );


    // Create integrity verification section
    const verificationSection = document.createElement("section");

    verificationSection.className =
      "card compression-verification-card";

    verificationSection.innerHTML = `
      <h2 class="card-title">
        Integrity verification
      </h2>

      <p class="card-caption">
        Verify that compression preserves the complete
        positional index and its search behavior.
      </p>

      <div id="compression-checks-list"
           class="compression-checks-list">
      </div>

      <div id="compression-phrase-test"
           class="compression-phrase-test">
      </div>
    `;

    comparisonCard.after(verificationSection);

    const checksList = document.getElementById(
      "compression-checks-list"
    );

    const phraseTest = document.getElementById(
      "compression-phrase-test"
    );


    // Format actual file sizes
    function formatBytes(bytes) {

      const mb = bytes / 1000000;

      return mb.toFixed(2) +
        " MB (" +
        bytes.toLocaleString() +
        " bytes)";
    }


    // Update visual size comparison bars
    function updateBar(bar, percentage) {

      const value = Math.max(
        0,
        Math.min(100, percentage)
      );

      bar.style.width = value + "%";

      const track = bar.parentElement;

      track.setAttribute(
        "aria-valuenow",
        value.toFixed(2)
      );
    }


    // Create an integrity check row
    function createCheck(label, description, passed) {

      const row = document.createElement("div");

      row.className = "compression-check-row";

      const icon = document.createElement("span");

      icon.className = passed
        ? "compression-check-icon is-passed"
        : "compression-check-icon is-failed";

      icon.textContent = passed ? "✓" : "×";

      const content = document.createElement("div");

      content.className = "compression-check-content";

      const title = document.createElement("strong");

      title.textContent = label;

      const detail = document.createElement("p");

      detail.textContent = description;

      const badge = document.createElement("span");

      badge.className = passed
        ? "compression-check-badge is-passed"
        : "compression-check-badge is-failed";

      badge.textContent = passed
        ? "Passed"
        : "Failed";

      content.appendChild(title);
      content.appendChild(detail);

      row.appendChild(icon);
      row.appendChild(content);
      row.appendChild(badge);

      return row;
    }


    // Render real verification results
    function renderChecks(data) {

      checksList.replaceChildren();

      checksList.appendChild(
        createCheck(
          "Byte-level integrity",
          "Decompressed bytes match the original JSON file.",
          data.bytes_identical
        )
      );

      checksList.appendChild(
        createCheck(
          "Index structure integrity",
          "Restored postings and positions match the search index.",
          data.index_identical
        )
      );

      checksList.appendChild(
        createCheck(
          "Lossless restoration",
          "The complete index is preserved without data loss.",
          data.lossless
        )
      );

      checksList.appendChild(
        createCheck(
          "Phrase search consistency",
          "Complete result lists match before and after decompression.",
          data.phrase_test.verified
        )
      );

      renderPhraseTest(data.phrase_test);
    }


    // Display phrase search verification
    function renderPhraseTest(test) {

      phraseTest.replaceChildren();

      const heading = document.createElement("h3");

      heading.textContent =
        'Phrase test: "' + test.query + '"';

      phraseTest.appendChild(heading);

      const grid = document.createElement("div");

      grid.className = "compression-phrase-grid";

      const values = [
        ["Before compression", test.before_count],
        ["After decompression", test.after_count]
      ];

      values.forEach(function ([label, value]) {

        const card = document.createElement("div");

        card.className = "compression-phrase-stat";

        const caption = document.createElement("span");

        caption.textContent = label;

        const number = document.createElement("strong");

        number.textContent = value.toLocaleString();

        const detail = document.createElement("small");

        detail.textContent = "Matching documents";

        card.appendChild(caption);
        card.appendChild(number);
        card.appendChild(detail);

        grid.appendChild(card);

      });

      phraseTest.appendChild(grid);

      const result = document.createElement("p");

      result.className = test.verified
        ? "compression-phrase-result is-passed"
        : "compression-phrase-result is-failed";

      result.textContent = test.verified
        ? "Verified: identical document IDs and result order."
        : "Verification failed: search results differ.";

      phraseTest.appendChild(result);
    }


    // Clear previous metrics
    function clearMetrics() {

      ratioValue.textContent = "-- : 1";

      savedValue.textContent = "--%";

      losslessValue.textContent = "Pending";

      losslessValue.classList.remove(
        "compression-passed",
        "compression-failed"
      );

      losslessDetail.textContent =
        "Waiting for integrity verification.";

      originalSize.textContent = "--";

      compressedSize.textContent = "--";

      updateBar(originalBar, 0);

      updateBar(compressedBar, 0);

      checksList.replaceChildren();

      phraseTest.replaceChildren();
    }


    // Request actual compression metrics
    async function loadMetrics() {

      refreshButton.disabled = true;

      clearMetrics();

      statusNote.classList.remove(
        "compression-failed"
      );

      statusNote.textContent =
        "Compressing index and verifying integrity...";

      try {

        const response = await fetch(
          "/api/compression/metrics",
          {
            cache: "no-store"
          }
        );

        if (!response.ok) {

          throw new Error(
            "Server error: " + response.status
          );

        }

        const data = await response.json();

        if (data.status !== "ok") {

          throw new Error(
            data.message || "Compression failed."
          );

        }

        // Display calculated metrics
        ratioValue.textContent =
          Number(data.compression_ratio)
            .toFixed(3) + " : 1";

        savedValue.textContent =
          Number(data.space_saved_percent)
            .toFixed(2) + "%";

        const allPassed =
          data.lossless &&
          data.phrase_test.verified;

        losslessValue.textContent =
          allPassed ? "Passed" : "Failed";

        losslessValue.classList.add(
          allPassed
            ? "compression-passed"
            : "compression-failed"
        );

        losslessDetail.textContent =
          allPassed
            ? "Lossless restoration verified"
            : "Integrity verification failed";

        originalSize.textContent = formatBytes(
          data.original_size_bytes
        );

        compressedSize.textContent = formatBytes(
          data.compressed_size_bytes
        );

        // Use the larger file as the visual scale
        const maximumSize = Math.max(
          data.original_size_bytes,
          data.compressed_size_bytes
        );

        updateBar(
          originalBar,
          data.original_size_bytes /
            maximumSize * 100
        );

        updateBar(
          compressedBar,
          data.compressed_size_bytes /
            maximumSize * 100
        );

        renderChecks(data);

        statusNote.textContent =
          data.algorithm +
          " compression level " +
          data.compression_level +
          " — " +
          data.message;

        if (!allPassed) {

          statusNote.classList.add(
            "compression-failed"
          );

        }

      } catch (error) {

        clearMetrics();

        losslessValue.textContent = "Unavailable";

        losslessDetail.textContent =
          "Verification could not be completed.";

        statusNote.textContent = error.message;

        statusNote.classList.add(
          "compression-failed"
        );

      } finally {

        refreshButton.disabled = false;

      }
    }


    // Remove visual placeholders
    document.querySelectorAll(".placeholder-banner")
      .forEach(function (element) {

        element.remove();

      });

    document.querySelectorAll(".kpi-sub")
      .forEach(function (element) {

        element.textContent =
          element.textContent.replace(
            " (placeholder)",
            ""
          );

      });

    originalBar.parentElement.setAttribute(
      "aria-label",
      "Original index size"
    );

    compressedBar.parentElement.setAttribute(
      "aria-label",
      "Compressed index size"
    );

    document.querySelectorAll(".site-footer span")
      .forEach(function (element) {

        element.textContent =
          element.textContent.replace(
            " (Frontend Prototype)",
            ""
          );

      });


    // Refresh metrics on demand
    refreshButton.addEventListener(
      "click",
      loadMetrics
    );


    // Load actual metrics when the page opens
    loadMetrics();

  });

})();
