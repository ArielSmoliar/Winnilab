for (const path of document.querySelectorAll("#paths .path")) {
  const group = path.querySelector('[role="group"]');
  const options = group.querySelectorAll("button");
  for (const button of options) {
    button.addEventListener("click", () => {
      for (const option of options) {
        const panel = document.getElementById(option.getAttribute("aria-controls"));
        option.setAttribute("aria-pressed", String(option === button));
        panel.hidden = option !== button;
        if (option === button && panel.dataset.setup) {
          path.querySelector(".launch").hash = panel.dataset.setup;
        }
      }
    });
  }
  group.hidden = false;
}
