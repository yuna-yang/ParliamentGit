// Optional enhancement of the comparison page ("island"). The comparison itself is rendered on the server and is
// complete without this file. The island adds view controls that act on that server-rendered result by setting
// classes on its container; it never fetches, rewrites or re-computes the comparison.
import { useCallback, useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";

const CHANGED = ".row-changed, .row-moved, .row-inserted, .row-deleted";
const VIEWS = [
  ["both", "Both, with changes marked"],
  ["earlier", "Earlier text only"],
  ["later", "Later text only"],
];

function CompareTools({ target }) {
  const [onlyChanged, setOnlyChanged] = useState(false);
  const [view, setView] = useState("both");
  const [count, setCount] = useState(0);
  const [position, setPosition] = useState(0); // 0 = none visited yet
  const current = useRef(null);

  const recount = useCallback(() => {
    setCount(target.querySelectorAll(CHANGED).length);
    setPosition(0);
    current.current = null;
  }, [target]);

  useEffect(() => {
    recount();
    // HTMX replaces the result when the reader picks other versions; count again afterwards.
    const onSwap = (event) => {
      if (event.target === target || target.contains(event.target)) recount();
    };
    document.body.addEventListener("htmx:afterSwap", onSwap);
    return () => document.body.removeEventListener("htmx:afterSwap", onSwap);
  }, [target, recount]);

  useEffect(() => {
    target.classList.toggle("only-changed", onlyChanged);
    target.classList.toggle("view-earlier", view === "earlier");
    target.classList.toggle("view-later", view === "later");
  }, [target, onlyChanged, view]);

  const go = (step) => {
    const rows = Array.from(target.querySelectorAll(CHANGED));
    if (rows.length === 0) return;
    const next = position === 0 ? (step > 0 ? 1 : rows.length) : ((position - 1 + step + rows.length) % rows.length) + 1;
    if (current.current) current.current.classList.remove("current-change");
    const row = rows[next - 1];
    row.classList.add("current-change");
    row.setAttribute("tabindex", "-1");
    row.focus({ preventScroll: true });
    if (typeof row.scrollIntoView === "function") row.scrollIntoView({ block: "center" });
    current.current = row;
    setPosition(next);
  };

  if (count === 0) return null;
  return (
    <fieldset className="compare-tools">
      <legend>View</legend>
      <label>
        <input type="checkbox" checked={onlyChanged} onChange={(e) => setOnlyChanged(e.target.checked)} /> Only changed paragraphs
      </label>
      <span role="radiogroup" aria-label="Which text to show">
        {VIEWS.map(([value, label]) => (
          <label key={value}>
            <input type="radio" name="compare-view" value={value} checked={view === value} onChange={() => setView(value)} /> {label}
          </label>
        ))}
      </span>
      <span className="stepper">
        <button type="button" onClick={() => go(-1)}>Previous change</button>
        <button type="button" onClick={() => go(1)}>Next change</button>
        <span role="status">{position === 0 ? `${count} changed paragraph${count === 1 ? "" : "s"}` : `Change ${position} of ${count}`}</span>
      </span>
    </fieldset>
  );
}

export function mount(doc = document) {
  const host = doc.getElementById("compare-tools");
  const target = doc.getElementById("compare-result");
  if (!host || !target || host.dataset.mounted) return false;
  host.dataset.mounted = "1";
  createRoot(host).render(<CompareTools target={target} />);
  return true;
}

if (typeof document !== "undefined") {
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", () => mount());
  else mount();
}
