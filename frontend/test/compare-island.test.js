// Runs the built file (the one the site serves) in a simulated browser page. Run `npm run build` first.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { JSDOM } from "jsdom";

const bundle = readFileSync(new URL("../../reader/static/reader/island/compare-island.js", import.meta.url), "utf8");
const ROWS = `<p class="row-equal">Artikel 1</p><p class="row-changed">a <del>dertig</del><ins>zestig</ins></p>
<p class="row-equal">x</p><p class="row-inserted"><ins>nieuw</ins></p><p class="row-deleted"><del>weg</del></p>`;

async function page(rows = ROWS) {
  const dom = new JSDOM(`<body><div id="compare-tools"></div><div id="compare-result"><div class="diff">${rows}</div></div></body>`, { runScripts: "outside-only", pretendToBeVisual: true });
  dom.window.eval(bundle);
  await new Promise((r) => setTimeout(r, 50));
  return dom;
}
const settle = () => new Promise((r) => setTimeout(r, 30));
const $ = (dom, sel) => dom.window.document.querySelector(sel);
const click = async (dom, el) => { el.click(); await settle(); };
const button = (dom, text) => Array.from(dom.window.document.querySelectorAll("button")).find((b) => b.textContent === text);

test("mounts and counts changed paragraphs", async () => {
  const dom = await page();
  assert.equal($(dom, "[role=status]").textContent, "3 changed paragraphs");
  assert.equal(dom.window.document.querySelectorAll("input[type=radio]").length, 3);
});

test("stays out of the way when nothing changed", async () => {
  const dom = await page(`<p class="row-equal">zelfde</p>`);
  assert.equal($(dom, "#compare-tools").children.length, 0);
});

test("filters by setting classes on the server-rendered result only", async () => {
  const dom = await page();
  const result = $(dom, "#compare-result");
  const before = $(dom, ".diff").innerHTML;
  await click(dom, $(dom, "input[type=checkbox]"));
  assert.ok(result.classList.contains("only-changed"));
  await click(dom, $(dom, "input[value=later]"));
  assert.ok(result.classList.contains("view-later") && !result.classList.contains("view-earlier"));
  await click(dom, $(dom, "input[value=earlier]"));
  assert.ok(result.classList.contains("view-earlier") && !result.classList.contains("view-later"));
  await click(dom, $(dom, "input[value=both]"));
  assert.ok(!result.classList.contains("view-earlier") && !result.classList.contains("view-later"));
  assert.equal($(dom, ".diff").innerHTML.replace(/ tabindex="-1"| current-change/g, ""), before);
});

test("steps through changes in both directions and wraps", async () => {
  const dom = await page();
  const status = () => $(dom, "[role=status]").textContent;
  await click(dom, button(dom, "Next change"));
  assert.equal(status(), "Change 1 of 3");
  assert.ok($(dom, ".row-changed").classList.contains("current-change"));
  assert.equal(dom.window.document.activeElement, $(dom, ".row-changed"));
  await click(dom, button(dom, "Next change"));
  await click(dom, button(dom, "Next change"));
  assert.equal(status(), "Change 3 of 3");
  await click(dom, button(dom, "Next change"));
  assert.equal(status(), "Change 1 of 3");
  await click(dom, button(dom, "Previous change"));
  assert.equal(status(), "Change 3 of 3");
  assert.equal(dom.window.document.querySelectorAll(".current-change").length, 1);
});

test("counts again after HTMX swaps the result", async () => {
  const dom = await page();
  await click(dom, button(dom, "Next change"));
  const result = $(dom, "#compare-result");
  result.innerHTML = `<div class="diff"><p class="row-changed">een</p></div>`;
  result.dispatchEvent(new dom.window.CustomEvent("htmx:afterSwap", { bubbles: true }));
  await settle();
  assert.equal($(dom, "[role=status]").textContent, "1 changed paragraph");
});
