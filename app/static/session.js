document.querySelectorAll("[data-add-set]").forEach((button) => {
  button.addEventListener("click", () => {
    const section = button.closest("[data-set-section]");
    const rows = section.querySelector("[data-set-rows]");
    const templateRow = rows.querySelector("[data-set-row]");
    if (!templateRow) {
      return;
    }

    const exerciseId = section.dataset.exerciseId;
    const setNumber = Number(rows.dataset.nextSet);
    const row = templateRow.cloneNode(true);

    row.dataset.setNumber = String(setNumber);
    row.querySelector("[data-set-title]").textContent = `Serie ${setNumber}`;

    const weight = row.querySelector('[data-field="weight"]');
    const reps = row.querySelector('[data-field="reps"]');

    weight.value = "";
    weight.id = `weight-${exerciseId}-${setNumber}`;
    weight.name = `weight_${exerciseId}_${setNumber}`;

    reps.value = "";
    reps.id = `reps-${exerciseId}-${setNumber}`;
    reps.name = `reps_${exerciseId}_${setNumber}`;

    row.querySelector('[data-field-label="weight"]').htmlFor = weight.id;
    row.querySelector('[data-field-label="reps"]').htmlFor = reps.id;

    rows.append(row);
    rows.dataset.nextSet = String(setNumber + 1);
    weight.focus();
  });
});
