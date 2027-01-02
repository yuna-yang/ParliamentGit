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
  if (!change) return;
  event.preventDefault(); // no new step in the history: the address already names this change
  if (!change.getClientRects().length) { // "Earlier text only" or "Later text only" hides its paragraph: go to the one before it
    var place = change.closest("p");
    while (place && !place.getClientRects().length) place = place.previousElementSibling;
    change = document.getElementById("compare-result");
    change.focus({ preventScroll: true });
    (place || change).scrollIntoView({ block: place ? "center" : "start" });
    return;
  }
  change.focus({ preventScroll: true });
  change.scrollIntoView({ block: "center" });
});
