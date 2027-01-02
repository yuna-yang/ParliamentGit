// Marks the change whose detail is shown and moves focus to it. The page works without this file:
// every change is an ordinary link to its own page, and "Back to this change" an ordinary link to its place in the text.
document.addEventListener("htmx:afterSwap", function (event) {
  if (!event.detail || !event.detail.target || event.detail.target.id !== "change-detail") return;
  document.querySelectorAll("a.chg.selected").forEach(function (a) { a.classList.remove("selected"); a.removeAttribute("aria-current"); });
  var link = event.detail.requestConfig && event.detail.requestConfig.elt;
  if (link && link.classList && link.classList.contains("chg")) { link.classList.add("selected"); link.setAttribute("aria-current", "true"); }
  var heading = event.detail.target.querySelector("h2, p.gap[tabindex]");
  if (heading) heading.focus({ preventScroll: false });
});
document.addEventListener("click", function (event) {
  var back = event.target && event.target.closest ? event.target.closest("a.back") : null;
  if (!back || event.button || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
  var change = document.getElementById(back.getAttribute("href").slice(1));
  if (!change || !change.getClientRects().length) return;
  event.preventDefault(); // no new step in the history: the address already names this change
  change.focus({ preventScroll: true });
  change.scrollIntoView({ block: "center" });
});
