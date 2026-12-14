/**
 * categories.js - Displays default and custom categories with SQLite usage stats
 * and allows adding/deleting custom categories.
 */

(function () {
  "use strict";

  const form = document.getElementById("addCategoryForm");
  const errorBox = document.getElementById("catFormError");
  const catName = document.getElementById("catName");
  const catType = document.getElementById("catType");
  const catColor = document.getElementById("catColor");

  const expenseContainer = document.getElementById("expenseCategoriesContainer");
  const incomeContainer = document.getElementById("incomeCategoriesContainer");
  const expenseCount = document.getElementById("expenseCatCount");
  const incomeCount = document.getElementById("incomeCatCount");

  async function loadCategories() {
    try {
      const res = await apiFetch("/api/categories?include_stats=1");
      const categories = res.categories || [];
      const expenses = categories.filter((c) => c.type === "expense");
      const incomes = categories.filter((c) => c.type === "income");

      expenseCount.textContent = String(expenses.length);
      incomeCount.textContent = String(incomes.length);

      renderCategoryTable(expenseContainer, expenses, "expense");
      renderCategoryTable(incomeContainer, incomes, "income");
    } catch (err) {
      showToast(err.message || "Failed to load categories.", "error");
    }
  }

  function renderCategoryTable(container, list, type) {
    if (list.length === 0) {
      container.innerHTML = `<div class="empty-state">No ${type} categories found.</div>`;
      return;
    }

    const rowsHtml = list
      .map((cat) => {
        const isDefault = Number(cat.is_default) === 1;
        const originBadge = isDefault
          ? '<span class="badge badge-neutral">Default</span>'
          : '<span class="badge badge-ok">Custom</span>';
        const amountClass = type === "income" ? "amount-income" : "amount-expense";
        const deleteBtn = isDefault
          ? '<span style="font-size:12px; color:var(--text-muted);">Protected</span>'
          : `<button type="button" class="btn btn-ghost-danger btn-sm" data-delete-id="${cat.id}" data-delete-name="${escapeHtml(cat.name)}">Delete</button>`;

        return `
          <tr>
            <td>
              <span class="category-pill">
                <span class="category-dot" style="background:${escapeHtml(cat.color)}"></span>
                ${escapeHtml(cat.name)}
              </span>
            </td>
            <td>${originBadge}</td>
            <td class="tabular-nums">${Number(cat.transaction_count || 0)}</td>
            <td class="text-right tabular-nums ${amountClass}">${formatCurrency(cat.total_amount || 0)}</td>
            <td class="text-right">${deleteBtn}</td>
          </tr>
        `;
      })
      .join("");

    container.innerHTML = `
      <div class="table-responsive">
        <table class="data-table">
          <thead>
            <tr>
              <th>Category</th>
              <th>Source</th>
              <th>Transactions</th>
              <th class="text-right">Total Amount</th>
              <th class="text-right">Action</th>
            </tr>
          </thead>
          <tbody>${rowsHtml}</tbody>
        </table>
      </div>
    `;
  }

  async function handleDeleteClick(e) {
    const btn = e.target.closest("button[data-delete-id]");
    if (!btn) return;
    const id = btn.getAttribute("data-delete-id");
    const name = btn.getAttribute("data-delete-name");

    try {
      await apiFetch(`/api/categories/${id}`, { method: "DELETE" });
      showToast(`Category '${name}' deleted.`);
      await loadCategories();
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  expenseContainer.addEventListener("click", handleDeleteClick);
  incomeContainer.addEventListener("click", handleDeleteClick);

  form.addEventListener("submit", async function (e) {
    e.preventDefault();
    errorBox.classList.remove("visible");

    const name = catName.value.trim();
    if (!name) {
      errorBox.textContent = "Category name is required.";
      errorBox.classList.add("visible");
      return;
    }

    try {
      await apiFetch("/api/categories", {
        method: "POST",
        body: JSON.stringify({
          name,
          type: catType.value,
          color: catColor.value,
        }),
      });
      showToast("Custom category added.");
      catName.value = "";
      await loadCategories();
    } catch (err) {
      errorBox.textContent = err.message;
      errorBox.classList.add("visible");
    }
  });

  loadCategories();
})();
