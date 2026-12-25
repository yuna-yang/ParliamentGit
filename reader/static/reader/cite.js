// Adds "Copy" to each reference. The page works without this file: a reference is plain text that can be selected.
// References can arrive later (the detail of a change is swapped in), so one listener on the document serves them all.
if (navigator.clipboard && navigator.clipboard.writeText) {
  document.documentElement.classList.add("can-copy");
  document.addEventListener("click", function (event) {
    var button = event.target && event.target.closest ? event.target.closest("button.copy") : null;
    if (!button) return;
    var form = button.closest(".cite-form");
    var status = form.querySelector("[role=status]");
    navigator.clipboard.writeText(form.querySelector("pre").textContent).then(
      function () { status.textContent = "Copied."; },
      function () { status.textContent = "Could not copy; select the text instead."; }
    );
  });
}
