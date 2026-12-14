/**
 * add_transaction.js - Handles the dedicated Add Transaction page form.
 */

(function () {
  "use strict";

  let allCategories = [];

  const form = document.getElementById("addTransactionForm");
  const errorBox = document.getElementById("addFormError");
  const titleInput = document.getElementById("txTitle");
  const amountInput = document.getElementById("txAmount");
  const categorySelect = document.getElementById("txCategory");
  const dateInput = document.getElementById("txDate");
  const descInput = document.getElementById("txDescription");
  const resetBtn = document.getElementById("resetAddFormBtn");

  function getSelectedType() {
    const checked = form.querySelector('input[name="type"]:checked');
    return checked ? checked.value : "expense";
  }

  function showError(msg) {
    errorBox.textContent = msg;
    errorBox.classList.add("visible");
  }

  function clearError() {
    errorBox.textContent = "";
    errorBox.classList.remove("visible");
  }

  form.querySelectorAll('input[name="type"]').forEach((radio) => {
    radio.addEventListener("change", () => {
      populateCategorySelect(categorySelect, allCategories, getSelectedType());
    });
  });

  resetBtn.addEventListener("click", () => {
    form.reset();
    document.getElementById("txTypeExpense").checked = true;
    dateInput.value = getTodayISO();
    populateCategorySelect(categorySelect, allCategories, "expense");
    clearError();
  });

  form.addEventListener("submit", async function (e) {
    e.preventDefault();
    clearError();

    const title = titleInput.value.trim();
    const amount = Number(amountInput.value);
    const txType = getSelectedType();
    const categoryId = categorySelect.value;
    const date = dateInput.value;
    const description = descInput.value.trim();

    if (!title) {
      showError("Transaction title is required.");
      titleInput.focus();
      return;
    }
    if (!Number.isFinite(amount) || amount <= 0) {
      showError("Amount must be a positive number greater than 0.");
      amountInput.focus();
      return;
    }
    if (!categoryId) {
      showError("Please select a category.");
      return;
    }
    if (!date) {
      showError("Transaction date is required.");
      dateInput.focus();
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
      showToast("Transaction saved to database.");
      form.reset();
      document.getElementById(txType === "income" ? "txTypeIncome" : "txTypeExpense").checked = true;
      dateInput.value = getTodayISO();
      populateCategorySelect(categorySelect, allCategories, txType);
      titleInput.focus();
    } catch (err) {
      showError(err.message);
    }
  });

  async function init() {
    dateInput.value = getTodayISO();
    const params = new URLSearchParams(window.location.search);
    const presetType = params.get("type") === "income" ? "income" : "expense";
    document.getElementById(presetType === "income" ? "txTypeIncome" : "txTypeExpense").checked = true;

    try {
      const res = await apiFetch("/api/categories");
      allCategories = res.categories || [];
      populateCategorySelect(categorySelect, allCategories, presetType);
    } catch (err) {
      showError("Could not load categories.");
    }
  }

  init();
})();
