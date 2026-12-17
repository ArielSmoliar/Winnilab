const comparison = document.querySelector(".compare");
if (comparison) {
  const buttons = comparison.querySelectorAll("button");
  buttons.forEach(button => button.addEventListener("click", () => {
    const selected = document.getElementById(button.getAttribute("aria-controls"));
    document.querySelector("#room-count").textContent =
      selected.querySelector(".count").textContent === "1" ? "One room." : "Two rooms.";
    buttons.forEach(option => {
      const active = option === button;
      option.setAttribute("aria-pressed", String(active));
      document.getElementById(option.getAttribute("aria-controls")).hidden = !active;
    });
  }));
}

const form = document.querySelector("#retry");
if (form) {
  const results = JSON.parse(form.dataset.cases);
  function render() {
    const {crash, policy, check} = form.elements;
    const [calls, rooms, receipt, actual] = results[crash.value + "-" + policy.value];
    const passed = check.value === "receipt" ? Boolean(receipt) : actual === "pass";
    const heading = document.querySelector("#verdict");
    heading.textContent = passed ? "Test passed" : "Test failed";
    heading.parentElement.dataset.outcome = passed ? "passed" : "failed";
    document.querySelector("#summary").textContent =
      `${calls} hotel call${calls === "1" ? "" : "s"} · Receipt ${receipt} · ${rooms} room${rooms === "1" ? "" : "s"} held`;
    document.querySelector("#ledger").textContent = rooms === "2"
      ? "HH-831 and HH-832. Only the second reservation appears on the receipt."
      : "HH-831. The receipt matches the only reservation.";
  }
  form.addEventListener("change", render);
  window.addEventListener("pageshow", render);
  render();
}
