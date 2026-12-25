const drawer = document.getElementById("drawer");
const opener = document.getElementById("drawer-open");

opener.addEventListener("click", () => {
  drawer.showModal();
  opener.setAttribute("aria-expanded", "true");
});

drawer.addEventListener("click", (event) => {
  // A link, the close button, or a tap on the backdrop (the dialog itself).
  if (event.target === drawer || event.target.closest("[data-close]")) drawer.close();
});

drawer.addEventListener("close", () => opener.setAttribute("aria-expanded", "false"));

matchMedia("(min-width: 768px)").addEventListener("change", (e) => {
  if (e.matches) drawer.close();
});
