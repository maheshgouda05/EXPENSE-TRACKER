/**
 * transactions.js - Search, Filter, Sort, Edit, Delete, and CSV Export
 * for the Transactions Management page.
 */

(function () {
  "use strict";

  let allCategories = [];
  let loadedTransactions = [];
  let pendingDeleteId = null;
  let searchTimer = null;

  const filterSearch = document.getElementById("filterSearch");
  const filterType = document.getElementById("filterType");
  const filterCategory = document.getElementById("filterCategory");
  const filterStartDate = document.getElementById("filterStartDate");
  const filterEndDate = document.getElementById("filterEndDate");
  const filterSort = document.getElementById("filterSort");
  const resetFiltersBtn = document.getElementById("resetFiltersBtn");
  const exportCsvBtn = document.getElementById("exportCsvBtn");
  const tableContainer = document.getElementById("transactionsTableContainer");

  const filteredIncomeEl = document.getElementById("filteredIncome");
  const filteredExpensesEl = document.getElementById("filteredExpenses");
  const filteredCountEl = document.getElementById("filteredCount");

  // Edit modal refs
  const editTxModal = document.getElementById("editTxModal");
  const editTxForm = document.getElementById("editTxForm");
  const editTxError = document.getElementById("editTxError");
  const editTxId = document.getElementById("editTxId");
  const editTitle = document.getElementById("editTitle");
  const editAmount = document.getElementById("editAmount");
  const editCategory = document.getElementById("editCategory");
  const editDate = document.getElementById("editDate");
  const editDescription = document.getElementById("editDescription");

  // Delete modal refs
  const deleteTxModal = document.getElementById("deleteTxModal");
  const deleteTxName = document.getElementById("deleteTxName");
  const confirmDeleteBtn = document.getElementById("confirmDeleteBtn");

  function buildFilterQueryParams() {
    const params = new URLSearchParams();
    if (filterSearch.value.trim()) params.set("search", filterSearch.value.trim());
    if (filterType.value) params.set("type", filterType.value);
    if (filterCategory.value) params.set("category_id", filterCategory.value);
    if (filterStartDate.value) params.set("start_date", filterStartDate.value);
    if (filterEndDate.value) params.set("end_date", filterEndDate.value);

    const [sortBy, sortOrder] = filterSort.value.split(":");
    params.set("sort_by", sortBy || "date");
    params.set("sort_order", sortOrder || "desc");
    return params;
  }

  function populateFilterCategories() {
    const selectedType = filterType.value;
    const prevValue = filterCategory.value;
    filterCategory.innerHTML = '<option value="">All Categories</option>';

    allCategories
      .filter((c) => !selectedType || c.type === selectedType)
      .forEach((cat) => {
        const opt = document.createElement("option");
        opt.value = cat.id;
        opt.textContent = selectedType ? cat.name : `${cat.name} (${cat.type})`;
        if (String(cat.id) === String(prevValue)) {
          opt.selected = true;
        }
        filterCategory.appendChild(opt);
      });
  }

  async function loadTransactions() {
    const params = buildFilterQueryParams();
    exportCsvBtn.href = `/api/export/csv?${params.toString()}`;

    try {
      const data = await apiFetch(`/api/transactions?${params.toString()}`);
      loadedTransactions = data.transactions || [];
      renderSummary(loadedTransactions);
      renderTable(loadedTransactions);
    } catch (err) {
      showToast(err.message || "Failed to load transactions.", "error");
    }
  }

  function renderSummary(items) {
    let incomeTotal = 0;
    let expenseTotal = 0;
    items.forEach((tx) => {
      if (tx.type === "income") incomeTotal += Number(tx.amount);
      else expenseTotal += Number(tx.amount);
    });
    filteredIncomeEl.textContent = formatCurrency(incomeTotal);
    filteredExpensesEl.textContent = formatCurrency(expenseTotal);
    filteredCountEl.textContent = String(items.length);
  }

  function renderTable(items) {
    if (!items || items.length === 0) {
      tableContainer.innerHTML = `
        <div class="empty-state">
          <h3>No matching transactions found</h3>
          <p>Try adjusting your search or filters, or add a new transaction.</p>
          <a href="/add-transaction" class="btn btn-primary btn-sm">Add Transaction</a>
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
            <td class="text-right" style="white-space: nowrap;">
              <button type="button" class="btn btn-ghost btn-sm" data-action="edit" data-id="${tx.id}">Edit</button>
              <button type="button" class="btn btn-ghost-danger btn-sm" data-action="delete" data-id="${tx.id}">Delete</button>
            </td>
          </tr>
        `;
      })
      .join("");

    tableContainer.innerHTML = `
      <div class="table-responsive">
        <table class="data-table">
          <thead>
            <tr>
              <th>Date</th>
              <th>Title &amp; Notes</th>
              <th>Category</th>
              <th>Type</th>
              <th class="text-right">Amount</th>
              <th class="text-right">Actions</th>
            </tr>
          </thead>
          <tbody>${rowsHtml}</tbody>
        </table>
      </div>
    `;
  }

  function getSelectedEditType() {
    const checked = editTxForm.querySelector('input[name="editType"]:checked');
    return checked ? checked.value : "expense";
  }

  function openEditModal(tx) {
    editTxError.classList.remove("visible");
    editTxId.value = tx.id;
    editTitle.value = tx.title;
    editAmount.value = tx.amount;
    editDate.value = tx.date;
    editDescription.value = tx.description || "";

    document.getElementById(tx.type === "income" ? "editTypeIncome" : "editTypeExpense").checked = true;
    populateCategorySelect(editCategory, allCategories, tx.type, tx.category_id);
    editTxModal.classList.add("open");
  }

  function closeEditModal() {
    editTxModal.classList.remove("open");
  }

  function openDeleteModal(tx) {
    pendingDeleteId = tx.id;
    deleteTxName.textContent = `${tx.title} (${formatCurrency(tx.amount)})`;
    deleteTxModal.classList.add("open");
  }

  function closeDeleteModal() {
    pendingDeleteId = null;
    deleteTxModal.classList.remove("open");
  }

  // Event listeners
  tableContainer.addEventListener("click", function (e) {
    const btn = e.target.closest("button[data-action]");
    if (!btn) return;
    const id = Number(btn.getAttribute("data-id"));
    const tx = loadedTransactions.find((item) => item.id === id);
    if (!tx) return;

    if (btn.getAttribute("data-action") === "edit") {
      openEditModal(tx);
    } else if (btn.getAttribute("data-action") === "delete") {
      openDeleteModal(tx);
    }
  });

  editTxForm.querySelectorAll('input[name="editType"]').forEach((radio) => {
    radio.addEventListener("change", () => {
      populateCategorySelect(editCategory, allCategories, getSelectedEditType());
    });
  });

  editTxForm.addEventListener("submit", async function (e) {
    e.preventDefault();
    editTxError.classList.remove("visible");

    const id = editTxId.value;
    const title = editTitle.value.trim();
    const amount = Number(editAmount.value);
    const txType = getSelectedEditType();
    const categoryId = editCategory.value;
    const date = editDate.value;
    const description = editDescription.value.trim();

    if (!title) {
      editTxError.textContent = "Transaction title is required.";
      editTxError.classList.add("visible");
      return;
    }
    if (!Number.isFinite(amount) || amount <= 0) {
      editTxError.textContent = "Amount must be a positive number greater than 0.";
      editTxError.classList.add("visible");
      return;
    }
    if (!categoryId || !date) {
      editTxError.textContent = "Category and date are required.";
      editTxError.classList.add("visible");
      return;
    }

    try {
      await apiFetch(`/api/transactions/${id}`, {
        method: "PUT",
        body: JSON.stringify({
          title,
          amount,
          type: txType,
          category_id: Number(categoryId),
          date,
          description,
        }),
      });
      closeEditModal();
      showToast("Transaction updated successfully.");
      await loadTransactions();
    } catch (err) {
      editTxError.textContent = err.message;
      editTxError.classList.add("visible");
    }
  });

  confirmDeleteBtn.addEventListener("click", async function () {
    if (!pendingDeleteId) return;
    try {
      await apiFetch(`/api/transactions/${pendingDeleteId}`, { method: "DELETE" });
      closeDeleteModal();
      showToast("Transaction deleted successfully.");
      await loadTransactions();
    } catch (err) {
      showToast(err.message || "Failed to delete transaction.", "error");
    }
  });

  document.getElementById("closeEditModalBtn").addEventListener("click", closeEditModal);
  document.getElementById("cancelEditModalBtn").addEventListener("click", closeEditModal);
  document.getElementById("closeDeleteModalBtn").addEventListener("click", closeDeleteModal);
  document.getElementById("cancelDeleteModalBtn").addEventListener("click", closeDeleteModal);

  editTxModal.addEventListener("click", function (e) {
    if (e.target === editTxModal) closeEditModal();
  });
  deleteTxModal.addEventListener("click", function (e) {
    if (e.target === deleteTxModal) closeDeleteModal();
  });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape") {
      closeEditModal();
      closeDeleteModal();
    }
  });

  filterSearch.addEventListener("input", () => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(loadTransactions, 220);
  });

  filterType.addEventListener("change", () => {
    populateFilterCategories();
    loadTransactions();
  });

  [filterCategory, filterStartDate, filterEndDate, filterSort].forEach((el) => {
    el.addEventListener("change", loadTransactions);
  });

  resetFiltersBtn.addEventListener("click", () => {
    filterSearch.value = "";
    filterType.value = "";
    filterStartDate.value = "";
    filterEndDate.value = "";
    filterSort.value = "date:desc";
    populateFilterCategories();
    filterCategory.value = "";
    loadTransactions();
  });

  async function init() {
    try {
      const catData = await apiFetch("/api/categories");
      allCategories = catData.categories || [];
      populateFilterCategories();
      await loadTransactions();
    } catch (err) {
      showToast(err.message || "Initialization error.", "error");
    }
  }

  init();
})();
