(function () {
  "use strict";

  const { apiFetch, escapeHtml, showToast, renderEngineCard } = window.ReviewPulse;

  const form = document.getElementById("analyze-form");
  const reviewInput = document.getElementById("review_text");
  const productInput = document.getElementById("product_name");
  const categoryInput = document.getElementById("product_category");
  const counterEl = document.getElementById("char-counter");
  const submitBtn = document.getElementById("analyze-submit-btn");
  const clearBtn = document.getElementById("clear-form-btn");
  const resultsEl = document.getElementById("results-container");

  if (!form || !reviewInput) return;

  const SAMPLES = {
    pos: {
      product: "Studio Wireless Headphones",
      category: "Audio",
      text: "Crystal clear sound quality, comfortable ear cushions for long coding sessions, and battery easily lasts over 30 hours.",
    },
    neu: {
      product: "Smart Kettle Pro",
      category: "Kitchen",
      text: "Boils water reliably to the selected temperature, though the beep volume is loud and the lid feels slightly stiff.",
    },
    neg: {
      product: "USB-C Travel Hub",
      category: "Accessories",
      text: "Overheated within twenty minutes, disconnected my external SSD mid-transfer, and HDMI flickers constantly.",
    },
  };

  function updateCounter() {
    const maxLen = reviewInput.getAttribute("maxlength") || "5000";
    counterEl.textContent = `${reviewInput.value.length} / ${maxLen}`;
  }

  reviewInput.addEventListener("input", updateCounter);
  updateCounter();

  document.querySelectorAll(".sample-fill-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const sample = SAMPLES[btn.dataset.sample];
      if (!sample) return;
      productInput.value = sample.product;
      categoryInput.value = sample.category;
      reviewInput.value = sample.text;
      updateCounter();
    });
  });

  clearBtn.addEventListener("click", () => {
    form.reset();
    updateCounter();
    resultsEl.innerHTML = `
      <div class="empty-state py-5">
        <div class="empty-state-title">Ready to classify</div>
        <div style="font-size: 13px;">Submit a product review to inspect sentiment, class probabilities, and key contributing terms.</div>
      </div>
    `;
  });

  form.addEventListener("submit", async (event) => {
    event.preventDefault();

    submitBtn.disabled = true;
    submitBtn.textContent = "Analyzing...";

    try {
      const res = await apiFetch("/api/v1/analyze", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          product_name: productInput.value.trim(),
          product_category: categoryInput.value.trim(),
          review_text: reviewInput.value.trim(),
          engine: "custom_ml",
        }),
      });

      const data = res.data;
      const results = data.results || {};

      let html = "";
      if (results.custom_ml) {
        html += renderEngineCard("Custom ML (TF-IDF + Logistic Regression)", results.custom_ml);
      }
      html += `<div class="text-muted" style="font-size: 12px;">Saved to Review History (ID #${escapeHtml(data.id)}).</div>`;
      resultsEl.innerHTML = html;
    } catch (err) {
      showToast(err.message, "danger");
    } finally {
      submitBtn.disabled = false;
      submitBtn.textContent = "Analyze Sentiment";
    }
  });
})();
