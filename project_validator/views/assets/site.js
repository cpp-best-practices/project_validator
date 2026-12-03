// The documentation site's behaviour, on the project reports' index (upstream #455, #551 N7): the tabs filter the rows
// by every group at once, a column's button sorts the rows by it (ascending, then descending when clicked again), and
// both are kept in the address (`?language=Rust&sort=Score&order=descending`), so that a view can be linked to.
"use strict";

(function () {
  const table = document.querySelector("table.reports");
  if (!(table instanceof HTMLTableElement)) return;
  const body = table.tBodies[0];
  const tabs = /** @type {HTMLElement[]} */ (Array.from(document.querySelectorAll(".tabs .tab")));
  const heads = /** @type {HTMLElement[]} */ (Array.from(table.querySelectorAll("th")));
  const params = new URLSearchParams(location.search);
  /** @type {Map<string, string>} */
  const filters = new Map();
  const group = (/** @type {HTMLElement} */ tab) => /** @type {string} */ (tab.dataset.filter);
  const value = (/** @type {HTMLElement} */ tab) => /** @type {string} */ (tab.dataset.value);

  function keep() {
    const query = params.toString();
    try {
      history.replaceState(null, "", (query ? "?" + query : location.pathname) + location.hash);
    } catch {
      // an address that cannot change: the view lasts until the page is left
    }
  }

  function filter() {
    tabs.forEach((tab) => tab.setAttribute("aria-pressed", String(filters.get(group(tab)) === value(tab))));
    Array.from(body.rows).forEach((row) => {
      const shown = Array.from(filters).every(([key, wanted]) => !wanted || row.getAttribute("data-" + key) === wanted);
      row.style.display = shown ? "" : "none";
    });
  }

  /**
   * @param {HTMLElement} head
   * @param {boolean} up
   */
  function sort(head, up) {
    const index = heads.indexOf(head);
    const number = head.dataset.type === "number";
    heads.forEach((other) => other.removeAttribute("aria-sort"));
    head.setAttribute("aria-sort", up ? "ascending" : "descending");
    const key = (/** @type {HTMLTableRowElement} */ row) => {
      const cell = /** @type {HTMLElement} */ (row.cells.item(index));
      return number
        ? parseFloat(/** @type {string} */ (cell.dataset.sort))
        : String(cell.textContent).trim().toLowerCase();
    };
    Array.from(body.rows)
      .sort((x, y) => {
        const a = key(x);
        const b = key(y);
        const order = number ? Number(a) - Number(b) : String(a).localeCompare(String(b));
        return up ? order : -order;
      })
      .forEach((row) => body.appendChild(row));
  }

  const label = (/** @type {HTMLElement} */ head) => String(head.textContent).trim();

  tabs.forEach((tab) => {
    filters.set(group(tab), params.get(group(tab)) || "");
    tab.addEventListener("click", () => {
      filters.set(group(tab), value(tab));
      if (value(tab)) params.set(group(tab), value(tab));
      else params.delete(group(tab));
      filter();
      keep();
    });
  });
  heads.forEach((head) => {
    /** @type {HTMLElement} */ (head.querySelector("button")).addEventListener("click", () => {
      const up = head.getAttribute("aria-sort") !== "ascending";
      sort(head, up);
      params.set("sort", label(head));
      params.set("order", up ? "ascending" : "descending");
      keep();
    });
  });
  const sorted = heads.find((head) => label(head) === params.get("sort"));
  if (sorted) sort(sorted, params.get("order") !== "descending");
  filter();
})();
