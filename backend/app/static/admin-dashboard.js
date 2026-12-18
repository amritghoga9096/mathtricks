/* Dashboard charts (D-167) — reads the JSON island rendered by dashboard.html.
 *
 * Served from 'self' because CSP has no inline scripts. Chart.js itself is
 * vendored (static/vendor/chart.js-4.6.3.min.js). Motion honours
 * prefers-reduced-motion per the UI pro-max checklist.
 */
(function () {
  "use strict";

  function readData() {
    var island = document.getElementById("dashboard-data");
    if (!island) return null;
    try {
      return JSON.parse(island.textContent);
    } catch (err) {
      return null;
    }
  }

  var data = readData();
  if (!data || typeof Chart === "undefined") return;

  var reduceMotion = window.matchMedia(
    "(prefers-reduced-motion: reduce)"
  ).matches;
  var animation = reduceMotion ? false : { duration: 400 };
  var gridColor = "#e2e8f0";
  var tickColor = "#475569";

  function baseOptions() {
    return {
      responsive: true,
      maintainAspectRatio: false,
      animation: animation,
      plugins: {
        legend: {
          labels: { color: "#334155", usePointStyle: true, boxWidth: 8 },
        },
        tooltip: {
          backgroundColor: "#0f172a",
          titleColor: "#f8fafc",
          bodyColor: "#e2e8f0",
          padding: 10,
          cornerRadius: 6,
        },
      },
    };
  }

  function axisTicks() {
    return { color: tickColor, font: { size: 11 } };
  }

  // 1. Signups vs XP earned, last 14 days (dual axis: counts differ by scale).
  var activity = document.getElementById("chart-activity");
  if (activity && data.activity) {
    var lineOptions = baseOptions();
    lineOptions.scales = {
      x: { ticks: axisTicks(), grid: { color: gridColor } },
      y: {
        beginAtZero: true,
        ticks: axisTicks(),
        grid: { color: gridColor },
        title: { display: true, text: "Signups", color: tickColor },
      },
      y1: {
        position: "right",
        beginAtZero: true,
        ticks: axisTicks(),
        grid: { drawOnChartArea: false },
        title: { display: true, text: "XP earned", color: tickColor },
      },
    };
    new Chart(activity, {
      type: "line",
      data: {
        labels: data.activity.labels,
        datasets: [
          {
            label: "New signups",
            data: data.activity.signups,
            borderColor: "#4f46e5",
            backgroundColor: "#4f46e5",
            borderWidth: 2,
            tension: 0.35,
            pointRadius: 3,
            pointHoverRadius: 5,
            yAxisID: "y",
          },
          {
            label: "XP earned",
            data: data.activity.xp,
            borderColor: "#f59e0b",
            backgroundColor: "#f59e0b",
            borderWidth: 2,
            tension: 0.35,
            pointRadius: 3,
            pointHoverRadius: 5,
            yAxisID: "y1",
          },
        ],
      },
      options: lineOptions,
    });
  }

  // 2. Audit activity mix, last 14 days.
  var auditMix = document.getElementById("chart-audit-mix");
  if (auditMix && data.auditMix && data.auditMix.labels.length) {
    var doughnutOptions = baseOptions();
    doughnutOptions.plugins.tooltip.callbacks = {
      label: function (ctx) {
        var total = ctx.dataset.data.reduce(function (a, b) {
          return a + b;
        }, 0);
        var pct = total ? Math.round((ctx.parsed / total) * 100) : 0;
        return " " + ctx.label + ": " + ctx.parsed + " (" + pct + "%)";
      },
    };
    new Chart(auditMix, {
      type: "doughnut",
      data: {
        labels: data.auditMix.labels,
        datasets: [
          {
            data: data.auditMix.values,
            backgroundColor: [
              "#4f46e5",
              "#f59e0b",
              "#0ea5e9",
              "#10b981",
              "#8b5cf6",
              "#f43f5e",
            ],
            borderColor: "#ffffff",
            borderWidth: 2,
          },
        ],
      },
      options: doughnutOptions,
    });
  }

  // 3. Published content inventory.
  var inventory = document.getElementById("chart-inventory");
  if (inventory && data.inventory) {
    var barOptions = baseOptions();
    barOptions.plugins.legend.display = false;
    barOptions.scales = {
      x: { ticks: axisTicks(), grid: { display: false } },
      y: { beginAtZero: true, ticks: axisTicks(), grid: { color: gridColor } },
    };
    new Chart(inventory, {
      type: "bar",
      data: {
        labels: data.inventory.labels,
        datasets: [
          {
            label: "Published",
            data: data.inventory.values,
            backgroundColor: "#4f46e5",
            hoverBackgroundColor: "#4338ca",
            borderRadius: 6,
            maxBarThickness: 42,
          },
        ],
      },
      options: barOptions,
    });
  }
})();
