(function (window) {
  "use strict";

  function getCsrfToken() {
    const meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute("content") : "";
  }

  function escapeHtml(value) {
    if (value === null || value === undefined) return "";
    return String(value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function showToast(message, variant = "danger") {
    const region = document.getElementById("global-toast-region");
    if (!region) return;
    region.innerHTML = `
      <div class="alert alert-${escapeHtml(variant)} alert-dismissible fade show py-2 px-3 mb-0" role="alert" style="font-size: 13px;">
        ${escapeHtml(message)}
        <button type="button" class="btn-close btn-sm" data-bs-dismiss="alert" aria-label="Close"></button>
      </div>
    `;
  }

  async function apiFetch(url, options = {}) {
    const headers = new Headers(options.headers || {});
    const csrfToken = getCsrfToken();
    if (csrfToken) {
      headers.set("X-CSRFToken", csrfToken);
    }

    const response = await fetch(url, {
      ...options,
      headers,
      credentials: "same-origin",
    });

    const contentType = response.headers.get("content-type") || "";
    const payload = contentType.includes("application/json") ? await response.json() : null;

    if (!response.ok) {
      const msg = (payload && (payload.message || payload.error)) || `Request failed (${response.status})`;
      throw new Error(msg);
    }
    return payload;
  }

  function formatPct(score) {
    if (score === null || score === undefined || Number.isNaN(score)) return "—";
    return `${(Number(score) * 100).toFixed(1)}%`;
  }

  function renderConfidenceBars(scores) {
    if (!scores) return "";
    const classes = [
      { key: "positive", label: "Positive" },
      { key: "neutral", label: "Neutral" },
      { key: "negative", label: "Negative" },
    ];
    return classes
      .map(({ key, label }) => {
        const val = Number(scores[key] || 0);
        const pct = Math.max(0, Math.min(100, val * 100));
        return `
          <div class="confidence-row">
            <div class="confidence-row-head">
              <span>${label}</span>
              <span class="tabular-nums">${pct.toFixed(1)}%</span>
            </div>
            <div class="confidence-track">
              <div class="confidence-fill is-${key}" style="width: ${pct.toFixed(1)}%;"></div>
            </div>
          </div>
        `;
      })
      .join("");
  }

  function renderEngineCard(title, result) {
    if (!result) return "";
    if (result.status !== "success") {
      return `
        <div class="p-3 border rounded mb-3" style="border-color: var(--neg-border) !important; background-color: var(--neg-bg);">
          <div class="d-flex justify-content-between align-items-center mb-1">
            <span class="fw-semibold" style="font-size: 13px;">${escapeHtml(title)}</span>
            <span class="sentiment-badge is-negative">Unavailable</span>
          </div>
          <div style="font-size: 12.5px; color: var(--neg-text);">${escapeHtml(result.error_message || "Engine failed to classify.")}</div>
        </div>
      `;
    }

    const label = result.predicted_label || "neutral";
    const details = result.details || {};

    let extraHtml = "";
    if (Array.isArray(details.top_terms) && details.top_terms.length > 0) {
      const chips = details.top_terms
        .map((t) => `<span class="term-chip">${escapeHtml(t.term)}</span>`)
        .join("");
      extraHtml = `
        <div class="mt-3 pt-2 border-top">
          <div class="text-muted mb-1" style="font-size: 11.5px;">Key Contributing N-grams</div>
          <div class="d-flex flex-wrap gap-1">${chips}</div>
        </div>
      `;
    }

    return `
      <div class="p-3 border rounded mb-3" style="background-color: var(--bg-surface);">
        <div class="d-flex justify-content-between align-items-center mb-3">
          <div>
            <div class="fw-semibold" style="font-size: 13.5px;">${escapeHtml(title)}</div>
            <div class="text-muted tabular-nums" style="font-size: 11.5px;">
              ${escapeHtml(result.model_version || "")} &middot; ${result.latency_ms ?? 0} ms
            </div>
          </div>
          <div class="text-end">
            <span class="sentiment-badge is-${escapeHtml(label)}">${escapeHtml(label)}</span>
            <div class="text-muted tabular-nums mt-1" style="font-size: 11.5px;">Confidence ${formatPct(result.overall_confidence)}</div>
          </div>
        </div>
        ${renderConfidenceBars(result.confidence_scores)}
        ${extraHtml}
      </div>
    `;
  }

  window.ReviewPulse = {
    apiFetch,
    escapeHtml,
    showToast,
    formatPct,
    renderEngineCard,
  };
})(window);
