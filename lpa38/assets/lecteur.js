(function () {
  "use strict";
  var PAGES = window.PAGES || {};
  var PDF_URL = window.PDF_URL || "source.pdf";
  var DOC_ID = window.DOC_ID || "tableau";
  var maxPage = Object.keys(PAGES).length;
  var viewer = document.getElementById("viewer");
  var canvas = document.getElementById("v-canvas");
  var empty = document.getElementById("v-empty");
  var hls = [document.getElementById("v-hl"), document.getElementById("v-hl2")];
  var label = document.getElementById("v-label");
  var pdfLink = document.getElementById("v-pdf");
  var wrap = document.getElementById("v-page");
  var showBtn = document.getElementById("show-page");
  var state = { page: null, block: null, zones: [], pdf: null, loading: null, renderTask: null };

  // Le PDF archivé n'est chargé qu'au premier passage sélectionné.
  function loadPdf() {
    if (state.pdf) return Promise.resolve(state.pdf);
    if (state.loading) return state.loading;
    if (!window.pdfjsLib) return Promise.reject(new Error("PDF.js indisponible"));
    label.textContent = "chargement du PDF…";
    state.loading = pdfjsLib.getDocument(PDF_URL).promise.then(function (pdf) {
      state.pdf = pdf;
      return pdf;
    });
    return state.loading;
  }

  function placeHighlights(page) {
    var size = PAGES[page];
    var shown = 0;
    hls.forEach(function (h) { h.hidden = true; });
    state.zones.forEach(function (z) {
      if (z.page !== page || !size || shown >= hls.length) return;
      var h = hls[shown++];
      h.hidden = false;
      h.style.left = (z.bbox[0] / size[0] * 100) + "%";
      h.style.top = (z.bbox[1] / size[1] * 100) + "%";
      h.style.width = ((z.bbox[2] - z.bbox[0]) / size[0] * 100) + "%";
      h.style.height = ((z.bbox[3] - z.bbox[1]) / size[1] * 100) + "%";
    });
    var first = state.zones.filter(function (z) { return z.page === page; })[0];
    if (first && size) wrap.scrollTop = Math.max(0, first.bbox[1] / size[1] * canvas.clientHeight - 80);
  }

  function showPage(page) {
    page = Math.max(1, Math.min(maxPage, page));
    state.page = page;
    pdfLink.href = PDF_URL + "#page=" + page;
    loadPdf().then(function (pdf) {
      return pdf.getPage(page);
    }).then(function (p) {
      if (state.page !== page) return;
      var width = wrap.clientWidth || 600;
      var base = p.getViewport({ scale: 1 });
      var scale = width / base.width;
      var ratio = window.devicePixelRatio || 1;
      var vp = p.getViewport({ scale: scale * ratio });
      canvas.width = vp.width;
      canvas.height = vp.height;
      canvas.style.width = width + "px";
      canvas.style.height = (vp.height / ratio) + "px";
      if (state.renderTask) state.renderTask.cancel();
      state.renderTask = p.render({ canvasContext: canvas.getContext("2d"), viewport: vp });
      return state.renderTask.promise.then(function () {
        empty.hidden = true;
        canvas.hidden = false;
        var id = state.block ? " · " + state.block.id : "";
        label.textContent = "page " + page + " / " + maxPage + id;
        placeHighlights(page);
      });
    }).catch(function (err) {
      if (err && err.name === "RenderingCancelledException") return;
      label.textContent = "page " + page;
      empty.hidden = false;
      empty.textContent = "Impossible d'afficher la page ici. Ouvrez le PDF archivé avec le lien « PDF ».";
    });
  }

  function zonesOf(el) {
    var z = [{ page: Number(el.dataset.p), bbox: el.dataset.bb.split(",").map(Number) }];
    if (el.dataset.p2) z.push({ page: Number(el.dataset.p2), bbox: el.dataset.bb2.split(",").map(Number) });
    return z;
  }

  function select(el, scroll) {
    if (state.block) state.block.classList.remove("sel");
    state.block = el;
    el.classList.add("sel");
    state.zones = zonesOf(el);
    showPage(state.zones[0].page);
    if (scroll) el.scrollIntoView({ block: "center" });
    if (showBtn) showBtn.hidden = false;
  }

  document.getElementById("content").addEventListener("click", function (e) {
    var btn = e.target.closest(".csv-btn");
    if (btn) {
      var tbl = btn.closest("table");
      if (!tbl) return;
      var csv = Array.from(tbl.querySelectorAll("tr")).map(function (tr) {
        return Array.from(tr.children).map(function (td) {
          var s = td.textContent.replace(/\r?\n/g, " ").trim();
          return /[",;\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
        }).join(",");
      }).join("\n") + "\n";
      var a = document.createElement("a");
      a.href = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
      a.download = DOC_ID + "-" + (btn.dataset.id || "tableau") + ".csv";
      a.click();
      setTimeout(function () { URL.revokeObjectURL(a.href); }, 1000);
      return;
    }
    if (e.target.closest("summary, pre, a, button")) return;
    var el = e.target.closest(".blk");
    if (!el) return;
    select(el, false);
    history.replaceState(null, "", "#" + el.id);
  });

  document.getElementById("v-prev").addEventListener("click", function () { if (state.page) showPage(state.page - 1); });
  document.getElementById("v-next").addEventListener("click", function () { if (state.page) showPage(state.page + 1); });
  document.getElementById("v-close").addEventListener("click", function () { viewer.classList.remove("open"); });
  if (showBtn) showBtn.addEventListener("click", function () { viewer.classList.add("open"); if (state.page) showPage(state.page); });

  var furn = document.getElementById("show-furniture");
  if (furn) furn.addEventListener("change", function () { document.body.classList.toggle("show-furniture", furn.checked); });

  var resizeTimer;
  window.addEventListener("resize", function () {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(function () { if (state.page) showPage(state.page); }, 200);
  });

  function fromHash() {
    var id = decodeURIComponent(location.hash.slice(1));
    if (!id) return;
    var el = document.getElementById(id);
    if (el && el.classList.contains("blk")) { select(el, true); return; }
    var m = /^p(\d+)-[yt](\d+)/.exec(id);
    if (m) {
      var pg = Number(m[1]), y = Number(m[2]), sz = PAGES[pg];
      var pm = document.getElementById("page-" + pg);
      if (pm) pm.scrollIntoView({ block: "start" });
      state.zones = sz ? [{ page: pg, bbox: [0, y, sz[0], Math.min(sz[1], y + 18)] }] : [];
      showPage(pg);
    } else if (/^page-\d+$/.test(id)) { state.zones = []; showPage(Number(id.slice(5))); }
  }
  window.addEventListener("hashchange", fromHash);
  fromHash();
})();
