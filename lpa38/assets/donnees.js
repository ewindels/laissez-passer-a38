(function () {
  "use strict";
  var table = document.getElementById("data");
  var tbody = table.tBodies[0];
  var rows = Array.prototype.slice.call(tbody.rows);
  var filter = document.getElementById("filter");

  filter.addEventListener("input", function () {
    var q = filter.value.trim().toLowerCase();
    rows.forEach(function (r) { r.hidden = q && r.textContent.toLowerCase().indexOf(q) === -1; });
  });

  var dir = {};
  Array.prototype.forEach.call(table.tHead.rows[0].cells, function (th, i) {
    th.addEventListener("click", function () {
      dir[i] = -(dir[i] || -1);
      var numeric = th.dataset.k === "n";
      rows.sort(function (a, b) {
        var x = a.cells[i], y = b.cells[i];
        if (numeric) return (Number(x.dataset.s || -1) - Number(y.dataset.s || -1)) * dir[i];
        return x.textContent.localeCompare(y.textContent, "fr") * dir[i];
      });
      rows.forEach(function (r) { tbody.appendChild(r); });
    });
  });
})();
