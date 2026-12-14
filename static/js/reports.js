/**
 * reports.js - Renders monthly/annual income & expense reports,
 * expense category pie chart, income vs expense bar chart,
 * 12-month spending trend chart, and CSV export link.
 */

(function () {
  "use strict";

  const MONTH_NAMES = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December"
  ];

  let pieChart = null;
  let barChart = null;
  let trendChart = null;

  const monthSelect = document.getElementById("reportMonthSelect");
  const yearSelect = document.getElementById("reportYearSelect");
  const csvBtn = document.getElementById("reportCsvBtn");

  function initSelectors() {
    const now = new Date();
    const curMonth = now.getMonth() + 1;
    const curYear = now.getFullYear();

    monthSelect.innerHTML = '<option value="">All Months</option>';
    MONTH_NAMES.forEach((name, idx) => {
      const opt = document.createElement("option");
      opt.value = idx + 1;
      opt.textContent = name;
      if (idx + 1 === curMonth) opt.selected = true;
      monthSelect.appendChild(opt);
    });

    yearSelect.innerHTML = "";
    for (let y = curYear + 1; y >= curYear - 5; y--) {
      const opt = document.createElement("option");
      opt.value = y;
      opt.textContent = String(y);
      if (y === curYear) opt.selected = true;
      yearSelect.appendChild(opt);
    }
  }

  function updateYearOptions(years, currentYear) {
    const nowYear = new Date().getFullYear();
    const yearSet = new Set(years || []);
    for (let y = nowYear + 1; y >= nowYear - 5; y--) {
      yearSet.add(y);
    }
    const sortedYears = Array.from(yearSet).sort((a, b) => b - a);
    yearSelect.innerHTML = "";
    sortedYears.forEach((yr) => {
      const opt = document.createElement("option");
      opt.value = yr;
      opt.textContent = String(yr);
      if (Number(yr) === Number(currentYear)) opt.selected = true;
      yearSelect.appendChild(opt);
    });
  }

  async function loadReports() {
    const month = monthSelect.value;
    const year = yearSelect.value;

    const params = new URLSearchParams();
    params.set("year", year);
    if (month) params.set("month", month);

    csvBtn.href = `/api/export/csv?${params.toString()}`;

    try {
      const data = await apiFetch(`/api/reports?${params.toString()}`);
      updateYearOptions(data.available_years, data.year);
      renderSummary(data);
      renderPieChart(data.expense_categories || [], data.period_label);
      renderBarChart(data);
      renderTrendChart(data.monthly_trends || [], data.year);
      renderBreakdownTable(
        document.getElementById("expenseReportTable"),
        data.expense_categories || [],
        "expense"
      );
      renderBreakdownTable(
        document.getElementById("incomeReportTable"),
        data.income_categories || [],
        "income"
      );
    } catch (err) {
      showToast(err.message || "Failed to load reports.", "error");
    }
  }

  function renderSummary(data) {
    document.querySelectorAll(".period-label").forEach((el) => {
      el.textContent = data.period_label;
    });
    document.getElementById("repTotalIncome").textContent = formatCurrency(data.total_income);
    document.getElementById("repIncomeCount").textContent =
      `${data.income_count} income transaction${data.income_count === 1 ? "" : "s"}`;

    document.getElementById("repTotalExpense").textContent = formatCurrency(data.total_expense);
    document.getElementById("repExpenseCount").textContent =
      `${data.expense_count} expense transaction${data.expense_count === 1 ? "" : "s"}`;

    const netEl = document.getElementById("repNetSavings");
    netEl.textContent = formatCurrency(data.net_savings);
    netEl.classList.toggle("amount-income", data.net_savings > 0);
    netEl.classList.toggle("amount-expense", data.net_savings < 0);

    document.getElementById("repSavingsRate").textContent = `${data.savings_rate}%`;
    document.getElementById("repComparisonText").textContent =
      data.net_savings >= 0 ? "Surplus in selected period" : "Deficit in selected period";
  }

  function renderPieChart(categories, periodLabel) {
    document.getElementById("pieChartSubtitle").textContent = `Expense distribution for ${periodLabel}`;
    const wrap = document.getElementById("repPieWrap");
    const emptyEl = document.getElementById("repPieEmpty");

    if (!categories || categories.length === 0) {
      wrap.style.display = "none";
      emptyEl.style.display = "flex";
      if (pieChart) {
        pieChart.destroy();
        pieChart = null;
      }
      return;
    }

    wrap.style.display = "block";
    emptyEl.style.display = "none";

    const ctx = document.getElementById("reportExpensePieChart").getContext("2d");
    if (pieChart) pieChart.destroy();

    pieChart = new Chart(ctx, {
      type: "pie",
      data: {
        labels: categories.map((c) => c.category_name),
        datasets: [
          {
            data: categories.map((c) => c.total_amount),
            backgroundColor: categories.map((c) => c.category_color || "#64748b"),
            borderColor: "#ffffff",
            borderWidth: 2,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { position: "right" },
          tooltip: {
            callbacks: {
              label: (ctxItem) => {
                const cat = categories[ctxItem.dataIndex];
                return `${ctxItem.label}: ${formatCurrency(ctxItem.raw)} (${cat.percentage}%)`;
              },
            },
          },
        },
      },
    });
  }

  function renderBarChart(data) {
    document.getElementById("barChartSubtitle").textContent = `Comparison for ${data.period_label}`;
    const wrap = document.getElementById("repBarWrap");
    const emptyEl = document.getElementById("repBarEmpty");

    if (data.total_income === 0 && data.total_expense === 0) {
      wrap.style.display = "none";
      emptyEl.style.display = "flex";
      if (barChart) {
        barChart.destroy();
        barChart = null;
      }
      return;
    }

    wrap.style.display = "block";
    emptyEl.style.display = "none";

    const ctx = document.getElementById("reportComparisonBarChart").getContext("2d");
    if (barChart) barChart.destroy();

    const netColor = data.net_savings >= 0 ? "#0f766e" : "#dc2626";
    barChart = new Chart(ctx, {
      type: "bar",
      data: {
        labels: ["Total Income", "Total Expenses", "Net Balance"],
        datasets: [
          {
            label: data.period_label,
            data: [data.total_income, data.total_expense, data.net_savings],
            backgroundColor: ["#16a34a", "#dc2626", netColor],
            borderRadius: 6,
            maxBarThickness: 56,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: false },
          tooltip: {
            callbacks: {
              label: (ctxItem) => formatCurrency(ctxItem.raw),
            },
          },
        },
        scales: {
          y: {
            beginAtZero: true,
            grid: { color: "#f1f5f9" },
            ticks: {
              callback: (val) => `₹${Number(val).toLocaleString("en-IN")}`,
            },
          },
          x: {
            grid: { display: false },
          },
        },
      },
    });
  }

  function renderTrendChart(trends, year) {
    document.getElementById("trendSubtitle").textContent =
      `Month-by-month income and spending trends in ${year}`;
    const wrap = document.getElementById("repTrendWrap");
    const emptyEl = document.getElementById("repTrendEmpty");
    const hasAny = trends.some((m) => m.income > 0 || m.expense > 0);

    if (!hasAny) {
      wrap.style.display = "none";
      emptyEl.style.display = "flex";
      if (trendChart) {
        trendChart.destroy();
        trendChart = null;
      }
      return;
    }

    wrap.style.display = "block";
    emptyEl.style.display = "none";

    const ctx = document.getElementById("reportTrendChart").getContext("2d");
    if (trendChart) trendChart.destroy();

    trendChart = new Chart(ctx, {
      type: "line",
      data: {
        labels: trends.map((t) => t.label),
        datasets: [
          {
            label: "Monthly Income",
            data: trends.map((t) => t.income),
            borderColor: "#16a34a",
            backgroundColor: "rgba(22, 163, 74, 0.1)",
            borderWidth: 2.5,
            tension: 0.25,
            fill: false,
          },
          {
            label: "Monthly Expenses",
            data: trends.map((t) => t.expense),
            borderColor: "#dc2626",
            backgroundColor: "rgba(220, 38, 38, 0.1)",
            borderWidth: 2.5,
            tension: 0.25,
            fill: false,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { position: "top", align: "end" },
          tooltip: {
            callbacks: {
              label: (ctxItem) => `${ctxItem.dataset.label}: ${formatCurrency(ctxItem.raw)}`,
            },
          },
        },
        scales: {
          y: {
            beginAtZero: true,
            grid: { color: "#f1f5f9" },
            ticks: {
              callback: (val) => `₹${Number(val).toLocaleString("en-IN")}`,
            },
          },
          x: {
            grid: { display: false },
          },
        },
      },
    });
  }

  function renderBreakdownTable(container, rows, type) {
    if (!rows || rows.length === 0) {
      container.innerHTML = `<div class="empty-state">No ${type} transactions in this period.</div>`;
      return;
    }

    const amountClass = type === "income" ? "amount-income" : "amount-expense";
    const rowsHtml = rows
      .map(
        (item) => `
          <tr>
            <td>
              <span class="category-pill">
                <span class="category-dot" style="background:${escapeHtml(item.category_color)}"></span>
                ${escapeHtml(item.category_name)}
              </span>
            </td>
            <td class="tabular-nums">${item.tx_count}</td>
            <td class="tabular-nums">${item.percentage}%</td>
            <td class="text-right tabular-nums ${amountClass}">${formatCurrency(item.total_amount)}</td>
          </tr>
        `
      )
      .join("");

    container.innerHTML = `
      <div class="table-responsive">
        <table class="data-table">
          <thead>
            <tr>
              <th>Category</th>
              <th>Entries</th>
              <th>Share</th>
              <th class="text-right">Total</th>
            </tr>
          </thead>
          <tbody>${rowsHtml}</tbody>
        </table>
      </div>
    `;
  }

  monthSelect.addEventListener("change", loadReports);
  yearSelect.addEventListener("change", loadReports);

  initSelectors();
  loadReports();
})();
