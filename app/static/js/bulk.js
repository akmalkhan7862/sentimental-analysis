(function () {
  "use strict";

  const { apiFetch, escapeHtml, showToast, formatPct } = window.ReviewPulse;

  const form = document.getElementById("bulk-upload-form");
  const dropzone = document.getElementById("csv-dropzone");
  const fileInput = document.getElementById("csv-file-input");
  const dropzoneLabel = document.getElementById("dropzone-label");
  const submitBtn = document.getElementById("bulk-submit-btn");
  const progressPanel = document.getElementById("bulk-progress-panel");
  const statusOutput = document.getElementById("bulk-status-output");

  const analysisPanel = document.getElementById("batch-analysis-panel");
  const analysisTitle = document.getElementById("batch-analysis-title");
  const analysisMeta = document.getElementById("batch-analysis-meta");
  const analysisBody = document.getElementById("batch-analysis-body");
  const analysisExportLink = document.getElementById("batch-analysis-export-link");
  const analysisDeleteBtn = document.getElementById("batch-analysis-delete-btn");
  const analysisCloseBtn = document.getElementById("batch-analysis-close-btn");

  let batchDistChart = null;
  let batchProductChart = null;
  let activeBatchId = null;

  if (!form || !dropzone || !fileInput) return;

  if (analysisCloseBtn && analysisPanel) {
    analysisCloseBtn.addEventListener("click", () => {
      analysisPanel.classList.add("d-none");
      activeBatchId = null;
    });
  }

  async function deleteBatch(batchId, batchName) {
    const label = batchName ? `"${batchName}"` : `Batch #${batchId}`;
    if (!window.confirm(`Remove dataset ${label} and all of its analyzed reviews?`)) return;

    try {
      const res = await apiFetch(`/api/v1/bulk/${batchId}`, { method: "DELETE" });
      const row = document.querySelector(`tr[data-batch-row="${batchId}"]`);
      if (row) row.remove();
      if (String(activeBatchId) === String(batchId) && analysisPanel) {
        analysisPanel.classList.add("d-none");
        activeBatchId = null;
      }
      if (progressPanel) progressPanel.classList.add("d-none");
      showToast(`Dataset ${label} removed (${res.deleted_reviews ?? 0} reviews deleted).`, "success");
    } catch (err) {
      showToast(err.message, "danger");
    }
  }

  if (analysisDeleteBtn) {
    analysisDeleteBtn.addEventListener("click", () => {
      if (activeBatchId) deleteBatch(activeBatchId);
    });
  }

  function renderBatchCharts(summary) {
    if (typeof Chart === "undefined") return;
    Chart.defaults.font.family = '"Manrope", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif';
    Chart.defaults.color = "#4b554e";

    if (batchDistChart) {
      batchDistChart.destroy();
      batchDistChart = null;
    }
    if (batchProductChart) {
      batchProductChart.destroy();
      batchProductChart = null;
    }

    const distCanvas = document.getElementById("batchDistChart");
    if (distCanvas && summary.kpis.analyzed_count > 0) {
      const dist = summary.distribution || {};
      batchDistChart = new Chart(distCanvas, {
        type: "doughnut",
        data: {
          labels: ["Positive", "Neutral", "Negative"],
          datasets: [
            {
              data: [dist.positive || 0, dist.neutral || 0, dist.negative || 0],
              backgroundColor: ["#3b7361", "#c28b48", "#b24c40"],
              borderWidth: 2,
              borderColor: "#ffffff",
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          animation: false,
          cutout: "66%",
          plugins: {
            legend: { position: "bottom", labels: { boxWidth: 10, padding: 14, font: { size: 12 } } },
          },
        },
      });
    }

    const prodCanvas = document.getElementById("batchProductChart");
    if (prodCanvas && summary.product_breakdown && summary.product_breakdown.labels.length > 0) {
      batchProductChart = new Chart(prodCanvas, {
        type: "bar",
        data: {
          labels: summary.product_breakdown.labels,
          datasets: [
            { label: "Positive", data: summary.product_breakdown.positive, backgroundColor: "#3b7361", borderRadius: 2 },
            { label: "Neutral", data: summary.product_breakdown.neutral, backgroundColor: "#c28b48", borderRadius: 2 },
            { label: "Negative", data: summary.product_breakdown.negative, backgroundColor: "#b24c40", borderRadius: 2 },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          animation: false,
          scales: {
            x: { stacked: true, grid: { display: false } },
            y: { stacked: true, beginAtZero: true, ticks: { precision: 0 }, grid: { color: "#eceae2" } },
          },
          plugins: {
            legend: { position: "bottom", labels: { boxWidth: 10, padding: 14, font: { size: 12 } } },
          },
        },
      });
    }
  }

  async function loadBatchAnalysis(batchId) {
    if (!analysisPanel || !analysisBody) return;
    analysisPanel.classList.remove("d-none");
    analysisTitle.textContent = `Dataset Analysis — Batch #${batchId}`;
    analysisMeta.textContent = "Loading dataset summary...";
    analysisBody.innerHTML = `<div class="text-muted" style="font-size: 13px;">Computing class distribution and sample predictions...</div>`;

    try {
      const res = await apiFetch(`/api/v1/bulk/${batchId}/summary`);
      const summary = res.data;
      const b = summary.batch;
      const k = summary.kpis;

      analysisTitle.textContent = `Dataset Analysis: ${b.filename}`;
      analysisMeta.textContent = `BATCH #${b.id} · ${b.processed_rows}/${b.total_rows} PROCESSED · AVG CONFIDENCE ${k.avg_confidence !== null ? k.avg_confidence + "%" : "—"}`;
      analysisExportLink.href = `/api/v1/bulk/${b.id}/export`;
      activeBatchId = b.id;

      const hasProducts = summary.product_breakdown && summary.product_breakdown.labels.length > 0;
      const sampleRows = (summary.sample_reviews || [])
        .map((item) => {
          const ml = (item.results || {}).custom_ml;
          const badge =
            ml && ml.status === "success"
              ? `<span class="sentiment-badge is-${escapeHtml(ml.predicted_label)}">${escapeHtml(ml.predicted_label)}</span>`
              : `<span class="text-danger" style="font-size: 12px;">Failed</span>`;
          const conf = ml && ml.overall_confidence !== null && ml.overall_confidence !== undefined ? formatPct(ml.overall_confidence) : "—";
          return `
            <tr>
              <td>
                <div class="fw-semibold" style="font-size: 12.5px;">${escapeHtml(item.product_name || "Unspecified")}</div>
                <div class="text-muted text-truncate" style="max-width: 360px; font-size: 12px;">${escapeHtml(item.review_text)}</div>
              </td>
              <td>${badge}</td>
              <td class="tabular-nums text-secondary" style="font-size: 12px;">${conf}</td>
            </tr>
          `;
        })
        .join("");

      analysisBody.innerHTML = `
        <div class="row g-3 mb-4">
          <div class="col-sm-6 col-xl-3">
            <div class="kpi-card is-primary">
              <div class="kpi-label">Analyzed Rows</div>
              <div class="kpi-value">${k.analyzed_count}</div>
              <div class="kpi-meta"><span class="font-mono">${b.failed_rows}</span> skipped/failed</div>
            </div>
          </div>
          <div class="col-sm-6 col-xl-3">
            <div class="kpi-card is-positive">
              <div class="kpi-label">Positive</div>
              <div class="kpi-value">${k.positive_share}%</div>
              <div class="kpi-meta"><span class="font-mono">${k.positive_count}</span> reviews</div>
            </div>
          </div>
          <div class="col-sm-6 col-xl-3">
            <div class="kpi-card is-neutral">
              <div class="kpi-label">Neutral</div>
              <div class="kpi-value">${k.neutral_share}%</div>
              <div class="kpi-meta"><span class="font-mono">${k.neutral_count}</span> reviews</div>
            </div>
          </div>
          <div class="col-sm-6 col-xl-3">
            <div class="kpi-card is-negative">
              <div class="kpi-label">Negative</div>
              <div class="kpi-value">${k.negative_share}%</div>
              <div class="kpi-meta"><span class="font-mono">${k.negative_count}</span> reviews</div>
            </div>
          </div>
        </div>

        <div class="row g-3 mb-4">
          <div class="${hasProducts ? "col-lg-5" : "col-lg-5"}">
            <div class="p-3 border rounded h-100" style="border-color: var(--border-subtle) !important;">
              <div class="surface-card-title mb-2">Class Distribution</div>
              <div class="chart-box" style="height: 220px;">
                <canvas id="batchDistChart"></canvas>
              </div>
            </div>
          </div>
          ${
            hasProducts
              ? `
            <div class="col-lg-7">
              <div class="p-3 border rounded h-100" style="border-color: var(--border-subtle) !important;">
                <div class="surface-card-title mb-2">Top Products in Dataset</div>
                <div class="chart-box" style="height: 220px;">
                  <canvas id="batchProductChart"></canvas>
                </div>
              </div>
            </div>
          `
              : `
            <div class="col-lg-7">
              <div class="p-3 border rounded h-100 d-flex align-items-center justify-content-center text-muted" style="border-color: var(--border-subtle) !important; font-size: 13px;">
                No <code>product_name</code> column was present in this CSV.
              </div>
            </div>
          `
          }
        </div>

        <div>
          <div class="surface-card-title mb-2">Sample Classified Reviews (First ${summary.sample_reviews.length})</div>
          <div class="table-responsive border rounded" style="border-color: var(--border-subtle) !important;">
            <table class="data-table">
              <thead>
                <tr>
                  <th>Product / Review Excerpt</th>
                  <th>Sentiment</th>
                  <th>Confidence</th>
                </tr>
              </thead>
              <tbody>
                ${sampleRows || '<tr><td colspan="3" class="text-muted text-center py-3">No classified rows in this batch.</td></tr>'}
              </tbody>
            </table>
          </div>
        </div>
      `;

      renderBatchCharts(summary);
      analysisPanel.scrollIntoView({ behavior: "smooth", block: "nearest" });
    } catch (err) {
      analysisPanel.classList.add("d-none");
      showToast(err.message, "danger");
    }
  }

  document.querySelectorAll(".view-batch-analysis-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const batchId = btn.dataset.batchId;
      if (batchId) loadBatchAnalysis(batchId);
    });
  });

  document.querySelectorAll(".delete-batch-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const batchId = btn.dataset.batchId;
      if (batchId) deleteBatch(batchId, btn.dataset.batchName);
    });
  });

  function setSelectedFile(file) {
    if (!file) return;
    dropzoneLabel.textContent = `Selected: ${file.name} (${(file.size / 1024).toFixed(1)} KB)`;
  }

  dropzone.addEventListener("click", () => fileInput.click());

  fileInput.addEventListener("change", () => {
    if (fileInput.files && fileInput.files[0]) {
      setSelectedFile(fileInput.files[0]);
    }
  });

  dropzone.addEventListener("dragover", (e) => {
    e.preventDefault();
    dropzone.classList.add("is-dragover");
  });

  dropzone.addEventListener("dragleave", () => {
    dropzone.classList.remove("is-dragover");
  });

  dropzone.addEventListener("drop", (e) => {
    e.preventDefault();
    dropzone.classList.remove("is-dragover");
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      fileInput.files = e.dataTransfer.files;
      setSelectedFile(e.dataTransfer.files[0]);
    }
  });

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!fileInput.files || !fileInput.files[0]) {
      showToast("Please select a CSV file first.", "warning");
      return;
    }

    const formData = new FormData(form);
    submitBtn.disabled = true;
    submitBtn.textContent = "Processing...";
    progressPanel.classList.remove("d-none");
    statusOutput.textContent = "Uploading and classifying rows with Custom ML...";

    try {
      const res = await apiFetch("/api/v1/bulk", {
        method: "POST",
        body: formData,
      });
      const b = res.data;
      statusOutput.innerHTML = `
        <div class="d-flex flex-wrap align-items-center justify-content-between gap-2">
          <div>
            <strong>Batch #${escapeHtml(b.id)} (${escapeHtml(b.filename)})</strong> &mdash;
            Processed <span class="tabular-nums">${escapeHtml(b.processed_rows)}/${escapeHtml(b.total_rows)}</span> rows
            (${escapeHtml(b.failed_rows)} failed).
          </div>
          <div class="d-flex gap-2">
            <a href="/api/v1/bulk/${escapeHtml(b.id)}/export" class="btn btn-sm btn-accent">Download Results CSV</a>
            <button type="button" class="btn btn-sm btn-neutral" onclick="window.location.reload()">Refresh Table</button>
          </div>
        </div>
      `;
      await loadBatchAnalysis(b.id);
    } catch (err) {
      progressPanel.classList.add("d-none");
      showToast(err.message, "danger");
    } finally {
      submitBtn.disabled = false;
      submitBtn.textContent = "Process CSV";
    }
  });
})();
