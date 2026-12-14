/**
 * dashboard.js - Loads real-time SQLite dashboard statistics, charts,
 * recent transactions, and handles the Quick Add Transaction modal.
 */

(function () {
  "use strict";

  let monthlyChart = null;
  let categoryChart = null;
  let allCategories = [];

  const kpiBalance = document.getElementById("kpiBalance");
  const kpiTxCount = document.getElementById("kpiTxCount");
  const kpiIncome = document.getElementById("kpiIncome");
  const kpiExpenses = document.getElementById("kpiExpenses");
  const kpiMonthExpenses = document.getElementById("kpiMonthExpenses");
  const kpiMonthLabel = document.getElementById("kpiMonthLabel");
  const recentBody = document.getElementById("recentTransactionsBody");

  // Quick Add Modal elements
  const quickAddBtn = document.getElementById("quickAddBtn");
  const quickAddModal = document.getElementById("quickAddModal");
  const closeQuickModalBtn = document.getElementById("closeQuickModalBtn");
  const cancelQuickModalBtn = document.getElementById("cancelQuickModalBtn");
  const quickAddForm = document.getElementById("quickAddForm");
  const quickAddError = document.getElementById("quickAddError");
  const qaCategory = document.getElementById("qaCategory");
  const qaDate = document.getElementById("qaDate");

  async function loadDashboard() {
    try {
      const now = new Date();
      const data = await apiFetch(
        `/api/dashboard?month=${now.getMonth() + 1}&year=${now.getFullYear()}`
      );
      renderKPIs(data);
      renderMonthlyChart(data.monthly_series || []);
      renderCategoryChart(data.expense_by_category || []);
      renderRecentTransactions(data.recent_transactions || []);
    } catch (err) {
      showToast(err.message || "Failed to load dashboard.", "error");
    }
  }

  function renderKPIs(data) {
    kpiBalance.textContent = formatCurrency(data.total_balance);
    kpiBalance.classList.toggle("amount-expense", Number(data.total_balance) < 0);
    kpiBalance.classList.toggle("amount-income", Number(data.total_balance) > 0);

    const count = Number(data.total_transactions || 0);
    kpiTxCount.textContent = `${count} recorded transaction${count === 1 ? "" : "s"}`;
    kpiIncome.textContent = formatCurrency(data.total_income);
    kpiExpenses.textContent = formatCurrency(data.total_expenses);
    kpiMonthExpenses.textContent = formatCurrency(data.current_month_expenses);
    kpiMonthLabel.textContent = `${data.current_month_label} spending`;
  }

  function renderMonthlyChart(series) {
    const wrap = document.getElementById("monthlyChartWrap");
    const emptyEl = document.getElementById("monthlyChartEmpty");
    const hasValues = series.some((item) => item.income > 0 || item.expense > 0);

    if (!hasValues) {
      wrap.style.display = "none";
      emptyEl.style.display = "flex";
      if (monthlyChart) {
        monthlyChart.destroy();
        monthlyChart = null;
      }
      return;
    }

    wrap.style.display = "block";
    emptyEl.style.display = "none";

    const ctx = document.getElementById("monthlyComparisonChart").getContext("2d");
    if (monthlyChart) monthlyChart.destroy();

    monthlyChart = new Chart(ctx, {
      type: "bar",
      data: {
        labels: series.map((s) => s.label),
        datasets: [
          {
            label: "Income",
            data: series.map((s) => s.income),
            backgroundColor: "#16a34a",
            borderRadius: 5,
            maxBarThickness: 28,
          },
          {
            label: "Expenses",
            data: series.map((s) => s.expense),
            backgroundColor: "#dc2626",
            borderRadius: 5,
            maxBarThickness: 28,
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

  function renderCategoryChart(categories) {
    const wrap = document.getElementById("categoryChartWrap");
    const emptyEl = document.getElementById("categoryChartEmpty");

    if (!categories || categories.length === 0) {
      wrap.style.display = "none";
      emptyEl.style.display = "flex";
      if (categoryChart) {
        categoryChart.destroy();
        categoryChart = null;
      }
      return;
    }

    wrap.style.display = "block";
    emptyEl.style.display = "none";

    const ctx = document.getElementById("categoryBreakdownChart").getContext("2d");
    if (categoryChart) categoryChart.destroy();

    categoryChart = new Chart(ctx, {
      type: "doughnut",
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
        cutout: "62%",
        plugins: {
          legend: { position: "right" },
          tooltip: {
            callbacks: {
              label: (ctxItem) => `${ctxItem.label}: ${formatCurrency(ctxItem.raw)}`,
            },
          },
        },
      },
    });
  }

  function renderRecentTransactions(items) {
    if (!items || items.length === 0) {
      recentBody.innerHTML = `
        <div class="empty-state">
          <h3>No transactions recorded yet</h3>
          <p>Start by adding your first income or expense transaction.</p>
          <button type="button" class="btn btn-primary btn-sm" onclick="document.getElementById('quickAddBtn').click()">Add First Transaction</button>
        </div>
      `;
      return;
    }

    const rowsHtml = items
      .map((tx) => {
        const isIncome = tx.type === "income";
        const amountClass = isIncome ? "amount-income" : "amount-expense";
        const sign = isIncome ? "+" : "-";
        const typeBadge = isIncome
          ? '<span class="badge badge-income">Income</span>'
          : '<span class="badge badge-expense">Expense</span>';

        return `
          <tr>
            <td>${escapeHtml(formatDate(tx.date))}</td>
            <td>
              <div style="font-weight: 600;">${escapeHtml(tx.title)}</div>
              ${tx.description ? `<div style="font-size:12.5px; color:#64748b;">${escapeHtml(tx.description)}</div>` : ""}
            </td>
            <td>
              <span class="category-pill">
                <span class="category-dot" style="background:${escapeHtml(tx.category_color)}"></span>
                ${escapeHtml(tx.category_name)}
              </span>
            </td>
            <td>${typeBadge}</td>
            <td class="text-right tabular-nums ${amountClass}">${sign}${formatCurrency(tx.amount)}</td>
          </tr>
        `;
      })
      .join("");

    recentBody.innerHTML = `
      <div class="table-responsive">
        <table class="data-table">
          <thead>
            <tr>
              <th>Date</th>
              <th>Title</th>
              <th>Category</th>
              <th>Type</th>
              <th class="text-right">Amount</th>
            </tr>
          </thead>
          <tbody>${rowsHtml}</tbody>
        </table>
      </div>
    `;
  }

  // Quick Add Modal logic
  async function ensureCategoriesLoaded() {
    if (allCategories.length === 0) {
      const res = await apiFetch("/api/categories");
      allCategories = res.categories || [];
    }
  }

  function getSelectedQuickType() {
    const checked = quickAddForm.querySelector('input[name="type"]:checked');
    return checked ? checked.value : "expense";
  }

  async function openQuickModal() {
    await ensureCategoriesLoaded();
    quickAddForm.reset();
    document.getElementById("qaTypeExpense").checked = true;
    qaDate.value = getTodayISO();
    populateCategorySelect(qaCategory, allCategories, "expense");
    quickAddError.classList.remove("visible");
    quickAddError.textContent = "";
    quickAddModal.classList.add("open");
    document.getElementById("qaTitle").focus();
  }

  function closeQuickModal() {
    quickAddModal.classList.remove("open");
  }

  if (quickAddBtn) quickAddBtn.addEventListener("click", openQuickModal);
  if (closeQuickModalBtn) closeQuickModalBtn.addEventListener("click", closeQuickModal);
  if (cancelQuickModalBtn) cancelQuickModalBtn.addEventListener("click", closeQuickModal);
  if (quickAddModal) {
    quickAddModal.addEventListener("click", function (e) {
      if (e.target === quickAddModal) closeQuickModal();
    });
  }
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape") closeQuickModal();
  });

  quickAddForm.querySelectorAll('input[name="type"]').forEach((radio) => {
    radio.addEventListener("change", () => {
      populateCategorySelect(qaCategory, allCategories, getSelectedQuickType());
    });
  });

  quickAddForm.addEventListener("submit", async function (e) {
    e.preventDefault();
    quickAddError.classList.remove("visible");

    const title = document.getElementById("qaTitle").value.trim();
    const amount = Number(document.getElementById("qaAmount").value);
    const txType = getSelectedQuickType();
    const categoryId = qaCategory.value;
    const date = qaDate.value;
    const description = document.getElementById("qaDescription").value.trim();

    if (!title) {
      quickAddError.textContent = "Transaction title is required.";
      quickAddError.classList.add("visible");
      return;
    }
    if (!Number.isFinite(amount) || amount <= 0) {
      quickAddError.textContent = "Amount must be a positive number greater than 0.";
      quickAddError.classList.add("visible");
      return;
    }
    if (!categoryId || !date) {
      quickAddError.textContent = "Category and date are required.";
      quickAddError.classList.add("visible");
      return;
    }

    try {
      await apiFetch("/api/transactions", {
        method: "POST",
        body: JSON.stringify({
          title,
          amount,
          type: txType,
          category_id: Number(categoryId),
          date,
          description,
        }),
      });
      closeQuickModal();
      showToast("Transaction added successfully.");
      await loadDashboard();
    } catch (err) {
      quickAddError.textContent = err.message;
      quickAddError.classList.add("visible");
    }
  });

  // Initial load
  loadDashboard();
})();
