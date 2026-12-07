(function () {
  "use strict";

  var dataElement = document.getElementById("chart-data");
  if (!dataElement) { return; }

  var data = JSON.parse(dataElement.textContent);
  var reduceMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var boxes = document.querySelectorAll("[data-chart]");

  function chartBox(name) { return document.querySelector('[data-chart="' + name + '"]'); }
  function ready(element) { if (element) { element.classList.remove("mf-skeleton"); } }

  function showEmpty(name) {
    var element = chartBox(name);
    if (element) { element.classList.add("d-none"); }
    var note = document.querySelector('[data-empty="' + name + '"]');
    if (note) { note.classList.remove("d-none"); }
  }

  // If the chart library could not be loaded, say so and keep the page useful.
  if (typeof Chart === "undefined") {
    boxes.forEach(function (element) {
      element.classList.remove("mf-skeleton");
      element.innerHTML =
        '<p class="text-muted small p-3 mb-0">The chart could not be loaded. All the numbers on this page are still correct.</p>';
    });
    return;
  }

  var PRIMARY = "rgba(79, 70, 229, 0.85)";
  var ACCENT = "#22d3ee";
  var PALETTE = ["#4f46e5", "#22d3ee", "#f59e0b", "#10b981", "#ef4444", "#8b5cf6", "#ec4899", "#14b8a6", "#f97316", "#64748b"];

  Chart.defaults.font.family = window.getComputedStyle(document.body).fontFamily;
  Chart.defaults.color = "#64748b";
  Chart.defaults.animation = reduceMotion ? false : { duration: 600 };

  function money(value) {
    return "\u09F3 " + Number(value).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }

  /* ---------- Sales per day (bars) with the number of orders (line); 7 / 14 / 30 day buttons ---------- */
  var salesBox = chartBox("sales");
  if (salesBox && data.daily) {
    var all = data.daily;
    var pick = function (days) {
      return {
        labels: all.labels.slice(-days),
        revenue: all.revenue.slice(-days),
        orders: all.orders.slice(-days)
      };
    };
    var first = pick(14);

    var sales = new Chart(salesBox.querySelector("canvas"), {
      type: "bar",
      data: {
        labels: first.labels,
        datasets: [
          { type: "bar", label: "Revenue", data: first.revenue, backgroundColor: PRIMARY, borderRadius: 6, yAxisID: "y", order: 2 },
          { type: "line", label: "Orders", data: first.orders, borderColor: ACCENT, backgroundColor: ACCENT, tension: 0.35, pointRadius: 3, yAxisID: "y1", order: 1 }
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: "index", intersect: false },
        plugins: {
          legend: { position: "bottom" },
          tooltip: {
            callbacks: {
              label: function (context) {
                return context.dataset.label === "Revenue"
                  ? "Revenue: " + money(context.parsed.y)
                  : "Orders: " + context.parsed.y;
              }
            }
          }
        },
        scales: {
          x: { grid: { display: false }, ticks: { maxRotation: 0, autoSkip: true, maxTicksLimit: 10 } },
          y: { beginAtZero: true, grid: { color: "#eef2f7" }, ticks: { callback: function (value) { return Number(value).toLocaleString("en-US"); } } },
          y1: { beginAtZero: true, position: "right", grid: { drawOnChartArea: false }, ticks: { precision: 0 } }
        }
      }
    });
    ready(salesBox);

    var rangeButtons = document.querySelectorAll("[data-range]");
    rangeButtons.forEach(function (button) {
      button.addEventListener("click", function () {
        var chosen = pick(parseInt(button.getAttribute("data-range"), 10));
        sales.data.labels = chosen.labels;
        sales.data.datasets[0].data = chosen.revenue;
        sales.data.datasets[1].data = chosen.orders;
        sales.update();
        rangeButtons.forEach(function (other) {
          other.classList.toggle("active", other === button);
          other.setAttribute("aria-pressed", other === button ? "true" : "false");
        });
      });
    });
  }

  /* ---------- Orders by status (doughnut) ---------- */
  var statusBox = chartBox("statuses");
  if (statusBox && data.statuses) {
    if (!data.statuses.values.length) {
      showEmpty("statuses");
    } else {
      new Chart(statusBox.querySelector("canvas"), {
        type: "doughnut",
        data: {
          labels: data.statuses.labels,
          datasets: [{ data: data.statuses.values, backgroundColor: data.statuses.colors, borderWidth: 2, borderColor: "#ffffff" }]
        },
        options: { responsive: true, maintainAspectRatio: false, cutout: "62%", plugins: { legend: { position: "bottom" } } }
      });
      ready(statusBox);
    }
  }

  /* ---------- Revenue by business (doughnut), on the all-businesses overview ---------- */
  var businessBox = chartBox("businesses");
  if (businessBox && data.businesses) {
    var total = data.businesses.values.reduce(function (sum, value) { return sum + value; }, 0);
    if (!total) {
      showEmpty("businesses");
    } else {
      new Chart(businessBox.querySelector("canvas"), {
        type: "doughnut",
        data: {
          labels: data.businesses.labels,
          datasets: [{ data: data.businesses.values, backgroundColor: PALETTE, borderWidth: 2, borderColor: "#ffffff" }]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          cutout: "62%",
          plugins: {
            legend: { position: "bottom" },
            tooltip: { callbacks: { label: function (context) { return context.label + ": " + money(context.parsed); } } }
          }
        }
      });
      ready(businessBox);
    }
  }

  boxes.forEach(ready);
})();