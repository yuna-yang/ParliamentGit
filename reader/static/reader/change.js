// Marks the change whose detail is shown and moves focus to it. The page works without this file:
// every change is an ordinary link to its own page.
document.addEventListener("htmx:afterSwap", function (event) {
  if (!event.detail || !event.detail.target || event.detail.target.id !== "change-detail") return;
  document.querySelectorAll("a.chg.selected").forEach(function (a) { a.classList.remove("selected"); a.removeAttribute("aria-current"); });
  var link = event.detail.requestConfig && event.detail.requestConfig.elt;
  if (link && link.classList && link.classList.contains("chg")) { link.classList.add("selected"); link.setAttribute("aria-current", "true"); }
  var heading = event.detail.target.querySelector("h2");
  if (heading) heading.focus({ preventScroll: false });
});
