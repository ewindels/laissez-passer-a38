// Le lecteur d'un document (`d/<doc>/index.html`). La page ne porte que l'en-tête : le texte, le sommaire
// et les tableaux sont dessinés ici depuis `blocs.jsonl` et `tableaux.jsonl` du corpus (et
// `enregistrements.jsonl`, `liens.json` quand ils existent). Le rendu reprend l'ancien site.py.
(function () {
  "use strict";
  var DOC = window.DOC || {};
  var PAGES = {};
  (function () {
    var pg = DOC.pages || { n: 0, taille: [0, 0], autres: {} };
    for (var i = 1; i <= pg.n; i++) PAGES[i] = (pg.autres || {})[i] || pg.taille;
  })();
  var PDF_URL = DOC.pdf;
  var DOC_ID = DOC.id || "tableau";
  var maxPage = Object.keys(PAGES).length;

  // --- Rendu du texte -------------------------------------------------------------------------------
  function esc(s) {
    return String(s === null || s === undefined ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;")
      .replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#x27;");
  }

  // Comme parseur/tableaux.py : is_value, is_group_row.
  var NON_VALUES = ["nc", "nd", "ε", "-nc", "n.c.", "n.d.", "-", "–", "—"];
  var VALUE = /^[-+–]?\s*(\d{1,3}(?:[  \xa0]\d{3})+|\d+)(?:[,.]\d+)?\s*(%|M€|Md€|€)?$/;
  var NUM_POINTS = /^[-−–+]?\s?\d{1,3}(?:\.\d{3}){2,}$/;
  function isValue(cell) {
    var c = (cell || "").trim();
    if (!c) return false;
    if (NON_VALUES.indexOf(c.toLowerCase()) >= 0) return true;
    return (VALUE.test(c) || NUM_POINTS.test(c)) && !/^(?:(19|20)\d{2}|\d{5,})$/.test(c);
  }
  function isGroupRow(r) {
    return r.length > 1 && !!r[0] && !r.slice(1).some(Boolean);
  }

  // Comme markdown.py : numeric_columns, table_caption, apply_marks (positions en points de code).
  function numericColumns(t) {
    var rows = t.lignes.filter(function (r) { return !isGroupRow(r); });
    var width = Math.max.apply(null, [(t.colonnes || []).length].concat(rows.map(function (r) { return r.length; })));
    var out = {};
    for (var i = 0; i < width; i++) {
      var cells = rows.filter(function (r) { return i < r.length && r[i]; }).map(function (r) { return r[i]; });
      if (cells.length && cells.filter(isValue).length / cells.length >= 0.6) out[i] = true;
    }
    return out;
  }

  function tableCaption(t, pages, suite) {
    var parts = [t.titre, t.unite_brut].filter(Boolean);
    if (pages.length > 1) {
      parts.push("tableau sur les pages " + pages[0] + " à " + pages[pages.length - 1]);
      var starts = (suite || []).filter(function (s) { return "ligne" in s; }).map(function (s) {
        return "page " + s.page + " à partir de la ligne " + (s.ligne + 1);
      });
      if (starts.length) parts.push(starts.join(", "));
    }
    return parts.join(" · ");
  }

  var MARKS = { gras: ["<strong>", "</strong>"], italique: ["<em>", "</em>"], exposant: ["<sup>", "</sup>"] };

  function rich(b) {
    var text = b.texte || "", marks = b.marques;
    if (!marks || !marks.length) return esc(text);
    var chars = Array.from(text);
    var events = {}, bounds = [0, chars.length];
    marks.forEach(function (m) {
      var w = MARKS[m.type] || ["", ""], o = w[0], c = w[1];
      if (m.note) { o = o + '<a class="appel" href="#' + m.note + '">'; c = "</a>" + c; }
      (events[m.debut] = events[m.debut] || []).push([m.fin, o, c]);
      bounds.push(m.debut, m.fin);
    });
    bounds = bounds.filter(function (v, i, a) { return a.indexOf(v) === i; }).sort(function (a, b) { return a - b; });
    var out = [], stack = [], pos = 0;
    bounds.forEach(function (b) {
      if (b > pos) { out.push(esc(chars.slice(pos, b).join(""))); pos = b; }
      while (stack.length && stack[stack.length - 1][0] <= b) out.push(stack.pop()[1]);
      (events[b] || []).slice().sort(function (x, y) { return y[0] - x[0]; }).forEach(function (ev) {
        var fin = stack.length ? Math.min(ev[0], stack[stack.length - 1][0]) : ev[0];
        out.push(ev[1]);
        stack.push([fin, ev[2]]);
      });
    });
    while (stack.length) out.push(stack.pop()[1]);
    return out.join("");
  }

  // Comme markdown.py : entetes_affiches, lignes_affichees.
  function norm(s) { return (s || "").split(/\s+/).filter(Boolean).join(" "); }
  function entetesAffiches(t) {
    var head = t.colonnes || [], rangs = t.en_tetes || [], chemins = t.colonnes_chemins || [];
    if (rangs.length < 2) return head;
    return head.map(function (col, j) {
      var chemin = chemins[j] || [];
      var morceaux = rangs.filter(function (r) { return j < r.length && norm(r[j]); }).map(function (r) { return norm(r[j]); });
      if (!morceaux.length || morceaux.join(" ") !== norm(col) || chemin.length <= morceaux.length) return col;
      var k = 0;
      var ok = morceaux.every(function (m) {
        while (k < chemin.length && chemin[k] !== m) k++;
        return k++ < chemin.length;
      });
      return ok ? chemin.join(" ") : col;
    });
  }
  function lignesAffichees(t) {
    var rows = t.lignes, fam = t.famille || {};
    if (fam.lecture !== "rap-deux-lignes" || !(fam.colonnes || []).length) return rows;
    var k = Math.min.apply(null, fam.colonnes.map(function (c) { return c[0]; }));
    if (k < 1) return rows;
    rows = rows.slice();
    (fam.rangees || []).forEach(function (x) {
      var i = x[0];
      if (x[1].phase === "execute" && i < rows.length && !rows[i].slice(0, k).some(function (c) { return norm(c); })) {
        rows[i] = rows[i].slice();
        rows[i][k - 1] = "Consommation";
      }
    });
    return rows;
  }

  function tableHtml(t, pages, suite) {
    var head = entetesAffiches(t), rows = lignesAffichees(t);
    var width = Math.max.apply(null, [head.length].concat(rows.map(function (r) { return r.length; })));
    var num = numericColumns(t);
    function cls(i) { return num[i] ? ' class="num"' : ""; }
    var out = ['<div class="table-wrap"><table>'];
    var cap = tableCaption(t, pages, suite);
    var btn = ' <button type="button" class="csv-btn" data-id="' + esc(t.id) + '" title="Télécharger en CSV">CSV</button>';
    out.push("<caption>" + (cap ? esc(cap) : "") + btn + "</caption>");
    if (head.length) out.push("<thead><tr>" + head.map(function (c, i) { return "<th" + cls(i) + ">" + esc(c) + "</th>"; }).join("") + "</tr></thead>");
    out.push("<tbody>");
    rows.forEach(function (r) {
      if (isGroupRow(r)) { out.push('<tr class="groupe"><th colspan="' + width + '">' + esc(r[0]) + "</th></tr>"); return; }
      out.push("<tr>" + r.map(function (c, i) { return "<td" + cls(i) + ">" + esc(c) + "</td>"; }).join("") + "</tr>");
    });
    out.push("</tbody></table></div>");
    (t.notes || []).forEach(function (n) { out.push('<p class="table-note">' + esc(n) + "</p>"); });
    return out.join("");
  }

  // Une correction de tableau porte une rangée (liste) : on l'écrit en JSON.
  function texteDe(v) { return typeof v === "string" || v === null || v === undefined ? v : JSON.stringify(v); }

  var NATURES = { "coquille-source": "Coquille du PDF corrigée", "orthographe-source": "Faute de frappe du PDF corrigée" };

  function blockHtml(b, tables, inCard, recByChamps) {
    var bid = b.id, t = b.type;
    var cls = ["blk", "blk-" + t];
    if (t === "entete-page" || t === "pied-page") cls.push("furniture");
    if (inCard) cls.push("in-fiche");
    var attrs = 'id="' + bid + '" class="' + cls.join(" ") + '" data-p="' + b.page + '" data-bb="' + b.bbox.join(",") + '"';
    if (b.suite && b.suite.length) attrs += ' data-p2="' + b.suite[0].page + '" data-bb2="' + b.suite[0].bbox.join(",") + '"';
    var gutter = '<a class="anchor" href="#' + bid + '" title="Lien vers ce passage">' + bid + "</a>";
    var inner;
    if (t === "titre") {
      var lv = Math.min(6, b.niveau + 1), texte = esc(b.texte);
      if (inCard === "title") {
        var k = b.texte.indexOf(" – ");
        var numero = k < 0 ? b.texte : b.texte.slice(0, k), reste = k < 0 ? "" : b.texte.slice(k + 3);
        texte = '<span class="df-num">' + esc(numero) + "</span> " + esc(reste);
      }
      inner = "<h" + lv + ">" + texte + "</h" + lv + ">";
    } else if (t === "liste") {
      inner = '<p><span class="puce">' + esc(b.puce || "•") + "</span>" + rich(b) + "</p>";
    } else if (t === "note") {
      var back = (b.appels || []).map(function (a) { return ' <a class="retour" href="#' + a + '" title="Revenir à l\'appel">↩</a>'; }).join("");
      inner = "<p>" + rich(b) + back + "</p>";
    } else if (t === "sommaire") {
      inner = '<nav class="sommaire" aria-label="Sommaire du document"><ol>' + b.entrees.map(function (e) {
        var c = ciblePage(e.cible);
        return '<li class="som-l' + e.niveau + '">' + (c ? '<a href="#' + esc(c) + '">' + esc(e.texte) + "</a>" : esc(e.texte)) +
          '<span class="som-p">' + e.page + "</span></li>";
      }).join("") + "</ol></nav>";
    } else if (t === "tableau") {
      var pages = [b.page].concat((b.suite || []).map(function (x) { return x.page; }));
      inner = tables[bid] ? tableHtml(tables[bid], pages, b.suite) : "";
    } else if (t === "champs") {
      inner = '<dl class="champs">' + b.champs.map(function (c) {
        return "<dt>" + esc(c.libelle) + "</dt><dd>" + (esc(c.valeur) || '<span class=vide>—</span>') + "</dd>";
      }).join("") + "</dl>";
      var rec = recByChamps[bid];
      if (rec) {
        inner += '<details class="rec"><summary>Données extraites de la fiche ' + esc(rec.numero) + "</summary>" +
          "<pre>" + esc(JSON.stringify(rec, null, 2)) + "</pre></details>";
      }
    } else {
      inner = "<p>" + rich(b) + "</p>";
      if (b.suite && b.suite.length) inner += '<p class="suite-note">Ce paragraphe continue page ' + b.suite[0].page + ".</p>";
    }
    if (b.corrections && b.corrections.length) {
      var auto = 0;
      var items = b.corrections.map(function (c) {
        if (c.regle) auto++;
        var par = c.regle ? " (règle <code>" + esc(c.regle) + "</code>)" : "";
        if (c.avant == null) {
          return "<li>" + (NATURES[c.nature] || "Erreur d'extraction corrigée") + par + " : " +
            esc(texteDe(c.apres)) + '. <span class="motif">' + esc(c.motif || "") + "</span></li>";
        }
        return "<li>" + (NATURES[c.nature] || "Erreur d'extraction corrigée") + par + " : le PDF imprime « " + esc(texteDe(c.avant)) +
          " », on lit « " + esc(texteDe(c.apres)) + ' ». <span class="motif">' + esc(c.motif || "") + "</span></li>";
      });
      var etiquette = auto === items.length ? "Corrigé d'office" : !auto ? "Corrigé à la main" : "Corrigé";
      inner += '<details class="corr"><summary>' + etiquette + " (" + items.length + ")</summary><ul>" + items.join("") + "</ul></details>";
    }
    return "<div " + attrs + ">" + gutter + inner + "</div>";
  }

  // Comme site_sections.cible_page : une entrée de sommaire qui vise une page sans bloc mène à la suivante,
  // ou n'a pas de lien (page au-delà du PDF).
  var PRESENTES = {};
  function ciblePage(cible) {
    if (PRESENTES[cible] || cible.indexOf("page-") !== 0) return cible;
    var n = parseInt(cible.slice(5), 10);
    for (var k = n + 1; k <= n + 10; k++) if (PRESENTES["page-" + k]) return "page-" + k;
    return null;
  }

  function render(blocks, tables, records, liens) {
    blocks.forEach(function (b) { PRESENTES["page-" + b.page] = true; });
    var recByChamps = {}, cardTitles = {};
    records.forEach(function (r) {
      var src = r.sources || {};
      if (src.champs) recByChamps[src.champs.split("#").slice(1).join("#")] = r;
      // Les fiches de dépense fiscale seulement : un article évalué n'a pas de numéro de fiche à mettre en avant.
      if (r.type === "depense-fiscale") cardTitles[src.titre.split("#").slice(1).join("#")] = true;
    });
    var toc = [], body = [], page = null, inCard = false;
    blocks.forEach(function (b) {
      if (b.page !== page) {
        page = b.page;
        body.push('<div class="page-marker" id="page-' + page + '"><span>page ' + page + "</span></div>");
      }
      var flag = false;
      if (b.type === "titre") {
        inCard = !!cardTitles[b.id];
        flag = inCard ? "title" : false;
      } else if (inCard && b.type !== "entete-page" && b.type !== "pied-page") flag = true;
      body.push(blockHtml(b, tables, flag, recByChamps));
      if (b.type === "titre" && liens[b.id]) body.push(liens[b.id]);
      if (b.type === "titre" && !cardTitles[b.id] && b.niveau <= 4) {
        toc.push('<li class="toc-l' + b.niveau + '"><a href="#' + b.id + '">' + esc(b.texte) + "</a></li>");
      }
    });
    document.getElementById("toc-liste").innerHTML = toc.join("");
    document.getElementById("content").innerHTML = body.join("");
  }

  function lignes(texte) {
    return texte.split("\n").filter(Boolean).map(function (l) { return JSON.parse(l); });
  }

  function lire(nom, utile) {
    if (!utile) return Promise.resolve("");
    return fetch(DOC.corpus + nom).then(function (r) {
      if (!r.ok) throw new Error(nom + " : " + r.status);
      return r.text();
    });
  }

  function charger() {
    return Promise.all([lire("blocs.jsonl", true), lire("tableaux.jsonl", true).catch(function () { return ""; }),
                        lire("enregistrements.jsonl", DOC.fiches), DOC.liens ? fetch("liens.json").then(function (r) { return r.json(); }) : {}])
      .then(function (r) {
        var tables = {};
        lignes(r[1]).forEach(function (t) { tables[t.id] = t; });
        render(lignes(r[0]), tables, lignes(r[2]), r[3] || {});
      });
  }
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
    if (DOC.tableur) return Promise.reject(new Error("tableur"));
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
      empty.textContent = DOC.tableur ? "Ce document est un tableur : ouvrez le fichier archivé avec le lien « Tableur » (onglet " + page + ")."
        : "Impossible d'afficher la page ici. Ouvrez le PDF archivé avec le lien « PDF ».";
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
  charger().then(function () {
    window.addEventListener("hashchange", fromHash);
    fromHash();
  }).catch(function () {
    var c = document.getElementById("chargement");
    if (c) c.innerHTML = 'Impossible de charger le texte. Lisez le <a href="' + esc(DOC.corpus) + 'texte.md">texte en Markdown</a> ' +
      'ou le <a href="' + esc(PDF_URL) + '">PDF archivé</a>.';
  });
})();
