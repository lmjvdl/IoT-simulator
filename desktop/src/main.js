// Splash UI only — Rust navigates to Django once the backend is ready.
const statusEl = document.getElementById("status");

window.__setSplashStatus = (message) => {
  if (statusEl && typeof message === "string") {
    statusEl.textContent = message;
  }
};
