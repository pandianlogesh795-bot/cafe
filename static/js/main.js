// Brew & Bite — minimal progressive enhancement script
document.addEventListener("DOMContentLoaded", () => {
  // Auto-dismiss non-error info/success alerts after 6 seconds
  const alerts = document.querySelectorAll(".alert-auto-dismiss");
  alerts.forEach((alert) => {
    window.setTimeout(() => {
      if (window.bootstrap && window.bootstrap.Alert) {
        const instance = window.bootstrap.Alert.getOrCreateInstance(alert);
        instance.close();
      }
    }, 6000);
  });

  // Confirm booking cancellation cleanly before submitting POST form
  document.querySelectorAll("form[data-confirm]").forEach((form) => {
    form.addEventListener("submit", (event) => {
      const message = form.getAttribute("data-confirm");
      if (message && !window.confirm(message)) {
        event.preventDefault();
      }
    });
  });
});
