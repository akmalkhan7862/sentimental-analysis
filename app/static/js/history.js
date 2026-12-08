(function () {
  "use strict";

  const { apiFetch, escapeHtml, showToast, renderEngineCard } = window.ReviewPulse;

  const drawerEl = document.getElementById("reviewDetailDrawer");
  const drawerBody = document.getElementById("reviewDetailBody");
  const drawer = drawerEl && typeof bootstrap !== "undefined" ? new bootstrap.Offcanvas(drawerEl) : null;

  document.querySelectorAll(".inspect-review-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const reviewId = btn.dataset.reviewId;
      if (!reviewId || !drawerBody) return;

      drawerBody.innerHTML = `<div class="text-muted" style="font-size: 13px;">Loading review #${escapeHtml(reviewId)}...</div>`;
      if (drawer) drawer.show();

      try {
        const res = await apiFetch(`/api/v1/reviews/${reviewId}`);
        const item = res.data;
        const results = item.results || {};

        let cards = "";
        if (results.custom_ml) {
          cards += renderEngineCard("Custom ML (TF-IDF + Logistic Regression)", results.custom_ml);
        }

        drawerBody.innerHTML = `
          <div class="mb-3">
            <div class="text-muted" style="font-size: 11.5px;">Product</div>
            <div class="fw-semibold" style="font-size: 14px;">${escapeHtml(item.product_name || "Unspecified")}</div>
            ${item.product_category ? `<div class="text-secondary" style="font-size: 12px;">${escapeHtml(item.product_category)}</div>` : ""}
          </div>
          <div class="p-3 border rounded mb-3" style="background-color: var(--bg-canvas); font-size: 13.5px;">
            ${escapeHtml(item.review_text)}
          </div>
          ${cards}
        `;
      } catch (err) {
        drawerBody.innerHTML = `<div class="text-danger" style="font-size: 13px;">${escapeHtml(err.message)}</div>`;
      }
    });
  });

  document.querySelectorAll(".delete-review-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const reviewId = btn.dataset.reviewId;
      if (!reviewId) return;
      if (!window.confirm("Delete this review and its sentiment records?")) return;

      try {
        await apiFetch(`/api/v1/reviews/${reviewId}`, { method: "DELETE" });
        const row = document.querySelector(`tr[data-review-row="${reviewId}"]`);
        if (row) row.remove();
        showToast("Review deleted.", "success");
      } catch (err) {
        showToast(err.message, "danger");
      }
    });
  });
})();
