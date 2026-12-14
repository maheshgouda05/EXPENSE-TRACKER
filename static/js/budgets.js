/**
 * budgets.js - Manages Overall Monthly Budget and Category-wise Budgets
 * with 80% warning and 100% exceeded alerts calculated from SQLite transactions.
 */

(function () {
  "use strict";

  const MONTH_NAMES = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December"
  ];

  const monthSelect = document.getElementById("budgetMonthSelect");
  const yearSelect = document.getElementById("budgetYearSelect");
  const alertsContainer = document.getElementById("budgetAlertsContainer");
  const overallBody = document.getElementById("overallBudgetBody");
  const overallBadge = document.getElementById("overallStatusBadge");
  const overallSubtitle = document.getElementById("overallPeriodSubtitle");
  const categoryBudgetsContainer = document.getElementById("categoryBudgetsContainer");

  const budgetForm = document.getElementById("budgetForm");
  const budgetFormError = document.getElementById("budgetFormError");
  const budgetTargetSelect = document.getElementById("budgetTargetSelect");
  const budgetAmountInput = document.getElementById("budgetAmountInput");

  function initPeriodSelectors() {
    const now = new Date();
    const curMonth = now.getMonth() + 1;
    const curYear = now.getFullYear();

    monthSelect.innerHTML = "";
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

  function statusBadgeHtml(status, pct) {
    if (status === "exceeded") {
      return `<span class="badge badge-expense">Exceeded (${pct}%)</span>`;
    }
    if (status === "warning") {
      return `<span class="badge badge-warning">Warning (${pct}%)</span>`;
    }
    return `<span class="badge badge-ok">On Track (${pct}%)</span>`;
  }

  async function loadExpenseCategories() {
    const res = await apiFetch("/api/categories?type=expense");
    const categories = res.categories || [];
    budgetTargetSelect.innerHTML = '<option value="">Overall Monthly Budget</option>';
    categories.forEach((cat) => {
      const opt = document.createElement("option");
      opt.value = cat.id;
      opt.textContent = `${cat.name} (Category Budget)`;
      budgetTargetSelect.appendChild(opt);
    });
  }

  async function loadBudgets() {
    const month = Number(monthSelect.value);
    const year = Number(yearSelect.value);
    overallSubtitle.textContent = `Tracking total expenses for ${MONTH_NAMES[month - 1]} ${year}`;

    try {
      const data = await apiFetch(`/api/budgets?month=${month}&year=${year}`);
      renderAlerts(data);
      renderOverallBudget(data);
      renderCategoryBudgets(data.category_budgets || []);
    } catch (err) {
      showToast(err.message || "Failed to load budgets.", "error");
    }
  }

  function renderAlerts(data) {
    const banners = [];
    const itemsToCheck = [];
    if (data.overall_budget) itemsToCheck.push(data.overall_budget);
    (data.category_budgets || []).forEach((b) => itemsToCheck.push(b));

    itemsToCheck.forEach((item) => {
      if (item.status === "exceeded") {
        const overBy = Math.abs(item.remaining_amount);
        banners.push(`
          <div class="alert-banner exceeded" role="alert">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" width="20" height="20" style="flex-shrink:0; margin-top:1px;"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>
            <div>
              <strong>Budget Exceeded Alert — ${escapeHtml(item.category_name)}:</strong>
              Spent ${formatCurrency(item.spent_amount)} out of ${formatCurrency(item.budget_amount)} (${item.percentage}%). Over budget by ${formatCurrency(overBy)}.
            </div>
          </div>
        `);
      } else if (item.status === "warning") {
        banners.push(`
          <div class="alert-banner warning" role="alert">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" width="20" height="20" style="flex-shrink:0; margin-top:1px;"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>
            <div>
              <strong>80% Budget Warning — ${escapeHtml(item.category_name)}:</strong>
              You have used ${item.percentage}% of your budget (${formatCurrency(item.spent_amount)} / ${formatCurrency(item.budget_amount)}). Remaining: ${formatCurrency(item.remaining_amount)}.
            </div>
          </div>
        `);
      }
    });

    alertsContainer.innerHTML = banners.join("");
  }

  function renderOverallBudget(data) {
    const overall = data.overall_budget;
    if (!overall) {
      overallBadge.innerHTML = '<span class="badge badge-neutral">Not Set</span>';
      overallBody.innerHTML = `
        <div style="display:flex; justify-content:space-between; align-items:center; gap:16px; flex-wrap:wrap;">
          <div>
            <div style="font-weight:600; margin-bottom:4px;">No overall monthly budget configured for this month.</div>
            <div style="font-size:13.5px; color:var(--text-secondary);">
              Total expenses recorded this month: <strong class="tabular-nums">${formatCurrency(data.total_month_spent)}</strong>.
              Use the form below to set an overall monthly limit.
            </div>
          </div>
        </div>
      `;
      return;
    }

    overallBadge.innerHTML = statusBadgeHtml(overall.status, overall.percentage);
    const barWidth = Math.min(overall.percentage, 100);
    const remainingText =
      overall.remaining_amount >= 0
        ? `${formatCurrency(overall.remaining_amount)} remaining`
        : `Exceeded by ${formatCurrency(Math.abs(overall.remaining_amount))}`;

    overallBody.innerHTML = `
      <div style="display:grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap:16px; margin-bottom:14px;">
        <div>
          <div style="font-size:12.5px; color:var(--text-muted);">Budget Limit</div>
          <div class="tabular-nums" style="font-size:20px; font-weight:700;">${formatCurrency(overall.budget_amount)}</div>
        </div>
        <div>
          <div style="font-size:12.5px; color:var(--text-muted);">Amount Spent</div>
          <div class="tabular-nums amount-expense" style="font-size:20px; font-weight:700;">${formatCurrency(overall.spent_amount)}</div>
        </div>
        <div>
          <div style="font-size:12.5px; color:var(--text-muted);">Remaining Balance</div>
          <div class="tabular-nums ${overall.remaining_amount < 0 ? "amount-expense" : "amount-income"}" style="font-size:20px; font-weight:700;">
            ${formatCurrency(overall.remaining_amount)}
          </div>
        </div>
      </div>

      <div class="progress-track" style="height:12px; margin-bottom:10px;">
        <div class="progress-fill ${overall.status}" style="width:${barWidth}%;"></div>
      </div>

      <div style="display:flex; justify-content:space-between; align-items:center; font-size:13px; color:var(--text-secondary); flex-wrap:wrap; gap:8px;">
        <span>${overall.percentage}% used — ${remainingText}</span>
        <button type="button" class="btn btn-ghost-danger btn-sm" data-delete-budget="${overall.id}">Remove Overall Budget</button>
      </div>
    `;
  }

  function renderCategoryBudgets(items) {
    if (!items || items.length === 0) {
      categoryBudgetsContainer.innerHTML = `
        <div class="empty-state">
          <h3>No category budgets set</h3>
          <p>Select an expense category in the form on the left to set a monthly spending cap.</p>
        </div>
      `;
      return;
    }

    const cardsHtml = items
      .map((item) => {
        const barWidth = Math.min(item.percentage, 100);
        return `
          <div class="budget-item">
            <div style="display:flex; justify-content:space-between; align-items:center; gap:8px;">
              <span class="category-pill">
                <span class="category-dot" style="background:${escapeHtml(item.category_color || "#64748b")}"></span>
                ${escapeHtml(item.category_name)}
              </span>
              ${statusBadgeHtml(item.status, item.percentage)}
            </div>

            <div class="progress-track">
              <div class="progress-fill ${item.status}" style="width:${barWidth}%;"></div>
            </div>

            <div class="budget-stats-row tabular-nums">
              <span>Spent: <strong>${formatCurrency(item.spent_amount)}</strong></span>
              <span>Limit: <strong>${formatCurrency(item.budget_amount)}</strong></span>
              <span class="${item.remaining_amount < 0 ? "amount-expense" : "amount-income"}">
                ${item.remaining_amount >= 0 ? "Left: " + formatCurrency(item.remaining_amount) : "Over: " + formatCurrency(Math.abs(item.remaining_amount))}
              </span>
            </div>

            <div style="display:flex; justify-content:flex-end; gap:8px;">
              <button type="button" class="btn btn-ghost btn-sm" data-edit-cat="${item.category_id}" data-edit-amt="${item.budget_amount}">Edit</button>
              <button type="button" class="btn btn-ghost-danger btn-sm" data-delete-budget="${item.id}">Delete</button>
            </div>
          </div>
        `;
      })
      .join("");

    categoryBudgetsContainer.innerHTML = `<div class="budget-card-list">${cardsHtml}</div>`;
  }

  async function handleBudgetAction(e) {
    const delBtn = e.target.closest("button[data-delete-budget]");
    if (delBtn) {
      const budgetId = delBtn.getAttribute("data-delete-budget");
      try {
        await apiFetch(`/api/budgets/${budgetId}`, { method: "DELETE" });
        showToast("Budget removed.");
        await loadBudgets();
      } catch (err) {
        showToast(err.message, "error");
      }
      return;
    }

    const editBtn = e.target.closest("button[data-edit-cat]");
    if (editBtn) {
      budgetTargetSelect.value = editBtn.getAttribute("data-edit-cat");
      budgetAmountInput.value = editBtn.getAttribute("data-edit-amt");
      budgetAmountInput.focus();
    }
  }

  overallBody.addEventListener("click", handleBudgetAction);
  categoryBudgetsContainer.addEventListener("click", handleBudgetAction);

  budgetForm.addEventListener("submit", async function (e) {
    e.preventDefault();
    budgetFormError.classList.remove("visible");

    const month = Number(monthSelect.value);
    const year = Number(yearSelect.value);
    const amount = Number(budgetAmountInput.value);
    const catVal = budgetTargetSelect.value;

    if (!Number.isFinite(amount) || amount <= 0) {
      budgetFormError.textContent = "Budget limit must be a positive number greater than 0.";
      budgetFormError.classList.add("visible");
      return;
    }

    try {
      await apiFetch("/api/budgets", {
        method: "POST",
        body: JSON.stringify({
          month,
          year,
          amount,
          category_id: catVal === "" ? null : Number(catVal),
        }),
      });
      showToast("Budget saved successfully.");
      budgetAmountInput.value = "";
      await loadBudgets();
    } catch (err) {
      budgetFormError.textContent = err.message;
      budgetFormError.classList.add("visible");
    }
  });

  monthSelect.addEventListener("change", loadBudgets);
  yearSelect.addEventListener("change", loadBudgets);

  async function init() {
    initPeriodSelectors();
    await loadExpenseCategories();
    await loadBudgets();
  }

  init();
})();
