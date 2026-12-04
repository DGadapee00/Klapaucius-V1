// Table sort, row filter, and quick edit. No dependencies.
(function () {
  "use strict";

  function cellValue(row, index) {
    var cell = row.cells[index];
    if (!cell) return "";
    var text = cell.textContent.trim().replace(/[$,%]/g, "");
    var number = parseFloat(text);
    return isNaN(number) || !/^-?[\d.]/.test(text) ? cell.textContent.trim().toLowerCase() : number;
  }

  document.querySelectorAll("table.sortable thead th").forEach(function (th, index) {
    th.addEventListener("click", function () {
      var table = th.closest("table");
      var body = table.tBodies[0];
      var asc = !th.classList.contains("sorted-asc");
      table.querySelectorAll("thead th").forEach(function (h) { h.classList.remove("sorted-asc", "sorted-desc"); });
      th.classList.add(asc ? "sorted-asc" : "sorted-desc");
      var rows = Array.prototype.slice.call(body.querySelectorAll("tr.item-row"));
      rows.sort(function (a, b) {
        var x = cellValue(a, index), y = cellValue(b, index);
        if (x === y) return 0;
        return (x > y ? 1 : -1) * (asc ? 1 : -1);
      });
      rows.forEach(function (r) { body.appendChild(r); });
    });
  });

  document.querySelectorAll("input[data-filter-table]").forEach(function (input) {
    var table = document.getElementById(input.dataset.filterTable);
    input.addEventListener("input", function () {
      var q = input.value.toLowerCase();
      table.querySelectorAll("tbody tr.item-row").forEach(function (row) {
        row.style.display = row.textContent.toLowerCase().indexOf(q) === -1 ? "none" : "";
      });
    });
  });

  function fragment(html) {
    var t = document.createElement("tbody");
    t.innerHTML = html.trim();
    return t.firstElementChild;
  }

  function wireForm(formRow, originalRow) {
    var form = formRow.querySelector("form.quick");
    var first = form.querySelector("input:not([type=hidden]), select, textarea");
    if (first) first.focus();
    form.querySelector("button.cancel").addEventListener("click", function () {
      formRow.replaceWith(originalRow);
    });
    form.addEventListener("keydown", function (e) {
      if (e.key === "Escape") formRow.replaceWith(originalRow);
      if (e.key === "Enter" && e.target.tagName === "TEXTAREA" && !e.shiftKey) { e.preventDefault(); form.requestSubmit(); }
    });
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      fetch(form.action, { method: "POST", body: new FormData(form), headers: { "X-Requested-With": "fetch" } })
        .then(function (resp) { return resp.text().then(function (html) { return { ok: resp.ok, html: html }; }); })
        .then(function (r) {
          var replacement = fragment(r.html);
          formRow.replaceWith(replacement);
          if (r.ok) { wireRow(replacement); } else { wireForm(replacement, originalRow); }
        });
    });
  }

  function wireRow(row) {
    row.addEventListener("click", function (e) {
      if (e.target.closest("a, button, input, select, textarea")) return;
      fetch(row.dataset.editUrl + "?row=1").then(function (r) { return r.text(); }).then(function (html) {
        var formRow = fragment(html);
        row.replaceWith(formRow);
        wireForm(formRow, row);
      });
    });
  }

  document.querySelectorAll("tr.item-row[data-edit-url]").forEach(wireRow);
})();
