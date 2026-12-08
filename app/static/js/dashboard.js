(function () {
  "use strict";

  const dataNode = document.getElementById("dashboard-chart-data");
  if (!dataNode || typeof Chart === "undefined") return;

  const summary = JSON.parse(dataNode.textContent);

  Chart.defaults.font.family = '"Manrope", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif';
  Chart.defaults.color = "#4b554e";
  Chart.defaults.animation = false;

  const COLORS = {
    positive: "#3b7361",
    neutral: "#c28b48",
    negative: "#b24c40",
    grid: "#eceae2",
  };

  // 1. Sentiment Trend Line Chart
  const trendCanvas = document.getElementById("trendChart");
  if (trendCanvas && summary.trend && summary.trend.labels.length > 0) {
    new Chart(trendCanvas, {
      type: "line",
      data: {
        labels: summary.trend.labels,
        datasets: [
          {
            label: "Positive",
            data: summary.trend.positive,
            borderColor: COLORS.positive,
            backgroundColor: "rgba(59, 115, 97, 0.08)",
            borderWidth: 2,
            tension: 0.2,
            pointRadius: 2.5,
          },
          {
            label: "Neutral",
            data: summary.trend.neutral,
            borderColor: COLORS.neutral,
            backgroundColor: "rgba(194, 139, 72, 0.08)",
            borderWidth: 2,
            tension: 0.2,
            pointRadius: 2.5,
          },
          {
            label: "Negative",
            data: summary.trend.negative,
            borderColor: COLORS.negative,
            backgroundColor: "rgba(178, 76, 64, 0.08)",
            borderWidth: 2,
            tension: 0.2,
            pointRadius: 2.5,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        animation: false,
        interaction: { mode: "index", intersect: false },
        scales: {
          y: { beginAtZero: true, ticks: { precision: 0 }, grid: { color: COLORS.grid } },
          x: { grid: { display: false } },
        },
        plugins: {
          legend: { position: "bottom", labels: { boxWidth: 10, padding: 14, font: { size: 12 } } },
        },
      },
    });
  }

  // 2. Sentiment Distribution Doughnut
  const distCanvas = document.getElementById("distributionChart");
  if (distCanvas && summary.kpis.total_reviews > 0) {
    const dist = summary.distribution || {};
    new Chart(distCanvas, {
      type: "doughnut",
      data: {
        labels: ["Positive", "Neutral", "Negative"],
        datasets: [
          {
            data: [dist.positive || 0, dist.neutral || 0, dist.negative || 0],
            backgroundColor: [COLORS.positive, COLORS.neutral, COLORS.negative],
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

  // 3. Top Products Stacked Bar Chart
  const productCanvas = document.getElementById("productChart");
  if (productCanvas && summary.product_breakdown && summary.product_breakdown.labels.length > 0) {
    new Chart(productCanvas, {
      type: "bar",
      data: {
        labels: summary.product_breakdown.labels,
        datasets: [
          { label: "Positive", data: summary.product_breakdown.positive, backgroundColor: COLORS.positive, borderRadius: 2 },
          { label: "Neutral", data: summary.product_breakdown.neutral, backgroundColor: COLORS.neutral, borderRadius: 2 },
          { label: "Negative", data: summary.product_breakdown.negative, backgroundColor: COLORS.negative, borderRadius: 2 },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        animation: false,
        scales: {
          x: { stacked: true, grid: { display: false } },
          y: { stacked: true, beginAtZero: true, ticks: { precision: 0 }, grid: { color: COLORS.grid } },
        },
        plugins: {
          legend: { position: "bottom", labels: { boxWidth: 10, padding: 14, font: { size: 12 } } },
        },
      },
    });
  }
})();
