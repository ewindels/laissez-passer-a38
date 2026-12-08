// Page d'une entité de série (`s/<serie>/<slug>/`), dessinée dans le navigateur.
// Aucune page n'est stockée à cette adresse : le Worker (et `lpa38 servir`) y sert le modèle `s/entite.html`.
// Le script retrouve la clé dans `series/<serie>/serie.json` (`cles`), lit l'entité à
// `series/<serie>/entites/<clé>.json` (une ligne de `entites.jsonl`, servie par ses octets), puis la met en forme.
// window.SERIES : titre de chaque série ; window.PREFIXES : préfixe de clé → séries qui en ont (ordre des liens).
(function () {
  "use strict";
  var UP = "../../../";
  var VIDE = '<span class="vide">—</span>';
  var COULEURS = ["var(--accent)", "var(--warn)", "var(--ok)"];
  var CHAMPS_META = [
    ["niveau", "Niveau"], ["rubrique", "Rubrique"], ["categorie", "Catégorie"],
    ["code_ligne", "Code ligne"], ["mission", "Mission"], ["programme", "Programme"],
    ["action", "Action"], ["objectif_courant", "Objectif"], ["indicateur_courant", "Indicateur"],
    ["unite_courante", "Unité"], ["point_de_vue", "Point de vue"]];
  var COLONNES_ETATS = [
    ["numero", "Numéro"], ["niveau", "Niveau"], ["impot", "Impôt"], ["mission", "Mission"],
    ["programme", "Programme"], ["action", "Action"], ["fiabilite", "Fiabilité"],
    ["unite", "Unité"], ["atteinte_cible", "Atteinte cible"], ["intitule", "Intitulé"]];
  var SERIES = window.SERIES || {};
  var PREFIXES = window.PREFIXES || {};
  var cles = {};  // série → promesse de {clé: intitulé}
  var index = {}; // clé → [série, intitulé], pour les clés citées par l'entité

  function vide(v) { return v === undefined || v === null || v === "" || v === 0 || v === false; }
  function ou() { for (var i = 0; i < arguments.length; i++) if (!vide(arguments[i])) return arguments[i]; return arguments[arguments.length - 1]; }
  function esc(s) {
    return String(s === undefined || s === null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;")
      .replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#x27;");
  }
  function titreSerie(nom) { return SERIES[nom] || (nom.charAt(0).toUpperCase() + nom.slice(1).toLowerCase()).replace(/-/g, " "); }
  function slugCle(cle) { return cle.replace(/[^a-zA-Z0-9._-]+/g, "-").replace(/^-+|-+$/g, "") || "entite"; }
  function lienEntite(serie, cle, texte) {
    return '<a href="' + UP + "s/" + esc(serie) + "/" + slugCle(cle) + '/index.html">' + esc(texte === undefined ? cle : texte) + "</a>";
  }
  function hrefSource(src) {
    var i = src.indexOf("#");
    return UP + "d/" + (i < 0 ? src : src.slice(0, i)) + "/index.html" + (i < 0 || i === src.length - 1 ? "" : src.slice(i));
  }
  function capitale(s) { return s.charAt(0).toUpperCase() + s.slice(1).toLowerCase(); }
  function cmp(a, b) { for (var i = 0; i < a.length; i++) { if (a[i] < b[i]) return -1; if (a[i] > b[i]) return 1; } return 0; }
  function trier(liste, cle) { return liste.slice().sort(function (a, b) { return cmp(cle(a), cle(b)); }); }

  function milliers(s) { return s.replace(/\B(?=(\d{3})+(?!\d))/g, " "); }
  function nombre(v) {
    var signe = v < 0 ? "-" : "", a = Math.abs(v);
    if (!Number.isInteger(v)) {
      var p = a.toFixed(2).split(".");
      return (signe + milliers(p[0]) + "," + p[1]).replace(/0+$/, "").replace(/,$/, "");
    }
    return signe + milliers(String(Math.trunc(a)));
  }
  // L'arrondi de Python (`round`) : au pair en cas d'égalité.
  function arrondi(v) { var r = Math.round(v); return Math.abs(v % 1) === 0.5 && r % 2 !== 0 ? r - 1 : r; }
  function plages(annees) {
    var vus = {}, ans = [];
    (annees || []).forEach(function (a) { if (a !== null && a !== undefined && !vus[a]) { vus[a] = 1; ans.push(parseInt(a, 10)); } });
    ans.sort(function (x, y) { return x - y; });
    var out = [], debut = null;
    ans.forEach(function (a, i) {
      debut = debut === null ? a : debut;
      if (i + 1 === ans.length || ans[i + 1] !== a + 1) { out.push(debut === a ? String(a) : debut + "–" + a); debut = null; }
    });
    return out.join(", ");
  }

  function cellulePoint(p) {
    var txt = p.etat === "chiffre" && p.valeur !== null && p.valeur !== undefined ? nombre(p.valeur) : ou(p.brut, p.etat, "");
    if (!p.source) return '<span class="vide" title="' + esc(p.edition || "") + '">' + esc(txt || "—") + "</span>";
    var parts = [p.edition || "millésime " + p.millesime, p.source.split("#").slice(1).join("#")];
    if (p.rang !== null && p.rang !== undefined) parts.push("rang " + p.rang);
    ["rappel", "commentaire"].forEach(function (k) { if (!vide(p[k])) parts.push(String(p[k])); });
    var cls = p.etat && p.etat !== "chiffre" ? "etat-" + p.etat : "";
    return '<a class="' + cls + '" href="' + hrefSource(p.source) + '" title="' + esc(parts.filter(Boolean).join(", ")) + '">' + esc(txt || "—") + "</a>";
  }

  // Courbes SVG (jusqu'à 3 colonnes numériques) ; `par` : année → colonne → point.
  function graphique(par, annees, cols, unite) {
    var choisies = [];
    for (var c = 0; c < cols.length && choisies.length < COULEURS.length; c++) {
      var k = cols[c][0], pts = [];
      annees.forEach(function (a) {
        var p = par[a][k];
        if (p && p.etat === "chiffre" && p.valeur !== null && p.valeur !== undefined) pts.push([a, p.valeur]);
      });
      if (pts.length >= 2) choisies.push([cols[c][1], pts]);
    }
    var xs = {};
    choisies.forEach(function (ch) { ch[1].forEach(function (p) { xs[p[0]] = 1; }); });
    var ans = Object.keys(xs).map(Number).sort(function (x, y) { return x - y; });
    if (ans.length < 2) return "";
    var vals = [];
    choisies.forEach(function (ch) { ch[1].forEach(function (p) { vals.push(p[1]); }); });
    var vmin = Math.min(0, Math.min.apply(null, vals)), vmax = Math.max(0, Math.max.apply(null, vals));
    vmax = vmax > vmin ? vmax : vmin + 1;
    var W = 640, H = 200, g = 56, b = 22, h = 10;
    function x(a) { return g + (a - ans[0]) * (W - g - 10) / (ans[ans.length - 1] - ans[0]); }
    function y(v) { return H - b - (v - vmin) * (H - b - h) / (vmax - vmin); }
    var out = ['<svg class="chart" viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="Évolution par année">'];
    [0, 0.5, 1].forEach(function (f) {
      var v = vmin + (vmax - vmin) * f;
      out.push('<line x1="' + g + '" x2="' + (W - 10) + '" y1="' + y(v).toFixed(1) + '" y2="' + y(v).toFixed(1) + '" class="grille"/>' +
        '<text x="' + (g - 4) + '" y="' + (y(v) + 4).toFixed(1) + '" text-anchor="end">' + esc(nombre(arrondi(v))) + "</text>");
    });
    var pas = Math.max(1, Math.floor((ans.length + 7) / 8));
    for (var i = 0; i < ans.length; i += pas) out.push('<text x="' + x(ans[i]).toFixed(1) + '" y="' + (H - 6) + '" text-anchor="middle">' + ans[i] + "</text>");
    var legende = [], u = unite ? " " + unite : "";
    choisies.forEach(function (ch, n) {
      var coul = COULEURS[n];
      out.push('<polyline fill="none" stroke="' + coul + '" stroke-width="1.6" points="' +
        ch[1].map(function (p) { return x(p[0]).toFixed(1) + "," + y(p[1]).toFixed(1); }).join(" ") + '"/>');
      ch[1].forEach(function (p) {
        out.push('<circle cx="' + x(p[0]).toFixed(1) + '" cy="' + y(p[1]).toFixed(1) + '" r="2.6" fill="' + coul + '"><title>' +
          esc(ch[0]) + " " + p[0] + " : " + esc(nombre(p[1])) + esc(u) + "</title></circle>");
      });
      legende.push('<span><i style="background:' + coul + '"></i>' + esc(ch[0]) + "</span>");
    });
    out.push("</svg>");
    return '<figure class="chart-wrap"><figcaption class="legende">' + legende.join("") + (unite ? " · " + esc(unite) : "") +
      "</figcaption>" + out.join("") + "</figure>";
  }

  function colCle(p, avecEcart) {
    var parts = ["nature", "reference", "titre", "document_type"].filter(function (k) { return !vide(p[k]); }).map(function (k) { return p[k]; });
    if (avecEcart && p.millesime != null && p.annee != null) {
      var e = p.millesime - p.annee;
      parts.push(e === 0 ? "N" : "N" + (e > 0 ? "+" : "") + e);
    }
    return parts.length ? parts : ["valeur"];
  }

  function tablePointsListe(points) {
    var rows = trier(points, function (p) { return [p.annee || 0, p.millesime || 0, String(p.grandeur || "")]; }).map(function (p) {
      var dim = ["nature", "reference", "titre", "document_type"].filter(function (k) { return !vide(p[k]); }).map(function (k) { return String(p[k]); }).join(" · ");
      return "<tr><th>" + esc(p.annee != null ? p.annee : "—") + "</th><td>" + esc(p.edition || p.millesime || "") + "</td><td>" + esc(dim) +
        '</td><td class="num">' + cellulePoint(p) + "</td><td>" + esc(p.unite || "") + "</td></tr>";
    });
    return '<div class="table-wrap"><table class="serie"><thead><tr><th>Année</th><th>Édition</th>' +
      '<th>Détail</th><th class="num">Valeur</th><th>Unité</th></tr></thead><tbody>' + rows.join("") + "</tbody></table></div>";
  }

  function tablePointsGroupe(points) {
    var avec = points.filter(function (p) { return p.annee != null; });
    if (!avec.length) return tablePointsListe(points);
    var vus = {};
    avec.forEach(function (p) { vus[JSON.stringify([p.annee, colCle(p, false)])] = 1; });
    var avecEcart = Object.keys(vus).length < avec.length;
    var par = {}, autres = [], ordre = [], noms = {};
    trier(avec, function (p) { return [p.annee, p.millesime || 0]; }).forEach(function (p) {
      var cle = colCle(p, avecEcart), k = JSON.stringify(cle);
      par[p.annee] = par[p.annee] || {};
      if (!(k in par[p.annee])) {
        par[p.annee][k] = p;
        if (!(k in noms)) { noms[k] = cle.map(String).join(" · "); ordre.push(k); }
      } else autres.push(p);
    });
    if (ordre.length > 8) return tablePointsListe(points);
    var cols = ordre.map(function (k) { return [k, noms[k]]; });
    var unites = {};
    avec.forEach(function (p) { if (p.unite) unites[p.unite] = 1; });
    var u = Object.keys(unites), unite = u.length === 1 ? u[0] : "";
    var annees = Object.keys(par).map(Number).sort(function (x, y) { return x - y; });
    var head = cols.map(function (c) { return '<th class="num">' + esc(c[1]) + "</th>"; }).join("");
    var rows = annees.map(function (a) {
      return "<tr><th>" + a + "</th>" + cols.map(function (c) {
        return '<td class="num">' + (par[a][c[0]] ? cellulePoint(par[a][c[0]]) : "") + "</td>";
      }).join("") + "</tr>";
    }).join("");
    var tbl = '<div class="table-wrap"><table class="serie"><thead><tr><th>Année</th>' + head + "</tr></thead><tbody>" + rows + "</tbody></table></div>";
    if (autres.length) {
      tbl += '<p class="table-note">Autres points : ' + autres.slice(0, 20).map(function (p) {
        return p.annee + " (" + (p.edition || p.millesime) + ") " + cellulePoint(p);
      }).join(", ") + (autres.length > 20 ? " (+" + (autres.length - 20) + ")" : "") + "</p>";
    }
    return graphique(par, annees, cols, unite) + tbl;
  }

  function pointsHtml(points) {
    if (!points.length) return '<p class="intro">Aucun point chiffré.</p>';
    var groupes = {}, ordre = [];
    points.forEach(function (p) {
      var g = p.grandeur || "";
      if (!(g in groupes)) { groupes[g] = []; ordre.push(g); }
      groupes[g].push(p);
    });
    if (ordre.length === 1) return tablePointsGroupe(groupes[ordre[0]]);
    return ordre.map(function (g) {
      return "<h3>" + esc(g ? capitale(g.replace(/-/g, " ")) : "Points") + "</h3>" + tablePointsGroupe(groupes[g]);
    }).join("");
  }

  function valOuLien(val) {
    if (val && typeof val === "object") {
      var lbl = ou(val.libelle, val.intitule, val.cle, "");
      return val.cle && index[val.cle] ? lienEntite(index[val.cle][0], val.cle, lbl) : esc(lbl);
    }
    if (typeof val === "string" && index[val]) return lienEntite(index[val][0], val, index[val][1]);
    return esc(val);
  }

  function historiqueHtml(e) {
    var items = (e.intitules || e.libelles || []).map(function (h) {
      return "<li>" + esc(h.intitule || h.libelle || "") + ' <span class="muted">' + esc(plages(h.editions || h.millesimes)) + "</span></li>";
    });
    (e.renommages || []).forEach(function (r) {
      items.push("<li>Renommage (" + esc(r.millesime) + ') : <span class="mono">' + esc(r.de) + '</span> → <span class="mono">' + esc(r.vers) + "</span></li>");
    });
    [["renumerotations", "Renumérotation"], ["ruptures", "Rupture"], ["fusions", "Fusion"], ["scissions", "Scission"],
     ["changements_perimetre", "Changement de périmètre"]].forEach(function (c) {
      (e[c[0]] || []).forEach(function (r) {
        var srcs = Array.isArray(r.source) ? r.source : (r.source ? [r.source] : []);
        var srcH = srcs.map(function (s) { return '<a class="mono" href="' + hrefSource(s) + '">' + esc(s) + "</a>"; }).join(" ");
        items.push("<li>" + c[1] + " (" + esc(r.millesime) + ") : " + esc(r.pourquoi || r.description || r.detail || "") + " " + srcH + "</li>");
      });
    });
    if (e.fusion) items.push("<li>Fusionnée dans " + valOuLien(e.fusion.dans) + " (" + esc(e.fusion.millesime) + ")</li>");
    (e.absorbe || []).forEach(function (a) { items.push("<li>Absorbe " + valOuLien(a.mission || a.cle) + " (" + esc(a.millesime) + ")</li>"); });
    return items.length ? '<h2>Intitulés et historique</h2><ul class="refs">' + items.join("") + "</ul>" : "";
  }

  function etatsHtml(etats) {
    if (!etats || !etats.length) return "";
    var cols = COLONNES_ETATS.filter(function (c) { return etats.some(function (st) { return !vide(st[c[0]]); }); }).slice(0, 7);
    var rows = trier(etats, function (st) { return [st.millesime || 0, st.edition || ""]; }).map(function (st) {
      var lbl = st.edition || String(st.millesime || "");
      var edH = st.source ? '<a href="' + hrefSource(st.source) + '">' + esc(lbl) + "</a>" : esc(lbl);
      return "<tr><th>" + edH + "</th>" + cols.map(function (c) {
        return "<td>" + (st[c[0]] != null ? valOuLien(st[c[0]]) : "") + "</td>";
      }).join("") + "</tr>";
    });
    return '<h2>Édition par édition</h2><div class="table-wrap"><table class="serie"><thead><tr><th>Édition</th>' +
      cols.map(function (c) { return "<th>" + esc(c[1]) + "</th>"; }).join("") + "</tr></thead><tbody>" + rows.join("") + "</tbody></table></div>";
  }

  function evaluationsHtml(evals) {
    if (!evals || !evals.length) return "";
    var rows = trier(evals, function (ev) { return [ev.millesime || 0, String(ev.numero || "")]; }).map(function (ev) {
      var src = ev.sources || {};
      var lbl = ((ev.article || "Article " + (ev.numero || "")) + " — " + (ev.intitule || "")).replace(/^[ —]+|[ —]+$/g, "");
      var artH = src.titre ? '<a href="' + hrefSource(src.titre) + '">' + esc(lbl) + "</a>" : esc(lbl);
      var passages = [["dispositif", "Dispositif"], ["incidences_budgetaires", "Incidences"]].filter(function (c) { return src[c[0]]; })
        .map(function (c) { return '<a href="' + hrefSource(src[c[0]]) + '">' + c[1] + "</a>"; });
      (src.tableaux_incidences || []).forEach(function (tid, i) { passages.push('<a href="' + hrefSource(tid) + '">Tableau ' + (i + 1) + "</a>"); });
      return "<tr><th>" + esc(ev.millesime) + "</th><td>" + artH + "</td><td>" + (passages.join(" · ") || VIDE) + "</td></tr>";
    });
    return '<h2>Évaluations préalables</h2><div class="table-wrap"><table class="serie"><thead><tr><th>Édition</th><th>Article</th>' +
      "<th>Passages</th></tr></thead><tbody>" + rows.join("") + "</tbody></table></div>";
  }

  function libelle(e) { return e.intitule_courant || e.libelle_courant || e.cle; }

  function pageEntite(serie, e) {
    var ed = e.editions || {}, faits = [["Clé", '<span class="mono">' + esc(e.cle) + "</span>"]];
    if (e.numeros && e.numeros.length) faits.push(["Numéros", esc(e.numeros.map(function (n) { return n.numero + " (" + n.de + "–" + n.a + ")"; }).join(", "))]);
    if (ed.presentes && ed.presentes.length) faits.push(["Éditions", esc(plages(ed.presentes))]);
    var absentes = ed.absentes && ed.absentes.length ? ed.absentes
      : (ed.trous || []).filter(function (t) { return "millesime" in t; }).map(function (t) { return t.millesime; });
    if (absentes.length) faits.push(["Absente", esc(plages(absentes))]);
    CHAMPS_META.forEach(function (c) { if (e[c[0]] !== undefined && e[c[0]] !== null && e[c[0]] !== "") faits.push([c[1], valOuLien(e[c[0]])]); });
    var s = esc(serie);
    return '<p class="kicker"><a href="' + UP + 's/index.html">Séries</a> · <a href="' + UP + "s/" + s + '/index.html">' + esc(titreSerie(serie)) + "</a></p>" +
      "<h1>" + esc(libelle(e)) + '</h1><dl class="champs">' + faits.map(function (f) { return "<dt>" + esc(f[0]) + "</dt><dd>" + f[1] + "</dd>"; }).join("") + "</dl>" +
      historiqueHtml(e) + "<h2>Chiffres</h2>" + pointsHtml(e.points || []) + evaluationsHtml(e.evaluations) + etatsHtml(e.etats) +
      '<p class="sources">Série <code>' + s + '</code> : <a href="' + UP + "series/" + s + '/serie.json">serie.json</a> · <a href="' +
      UP + "series/" + s + '/points.parquet">points.parquet</a> · <a href="' + UP + "series/" + s + "/entites/" +
      esc(encodeURIComponent(e.cle)) + '.json">entité (JSON)</a></p>';
  }

  function json(url) {
    return fetch(url).then(function (r) { if (!r.ok) throw new Error(url + " : " + r.status); return r.json(); });
  }
  function clesDe(serie) {
    if (!cles[serie]) {
      cles[serie] = json(UP + "series/" + encodeURIComponent(serie) + "/serie.json").then(function (m) {
        var out = {};
        (m.cles || []).forEach(function (c) { out[c.cle] = c.intitule || c.cle; });
        return out;
      }).catch(function () { return {}; });
    }
    return cles[serie];
  }
  // La série de chaque clé citée : la première (ordre alphabétique) qui la connaît, comme les liens de `site_series`.
  function resoudre(cle) {
    var cands = PREFIXES[cle.split(":")[0]] || [];
    return cands.reduce(function (prec, serie) {
      return prec.then(function (trouve) {
        return trouve || clesDe(serie).then(function (m) { return cle in m ? [serie, m[cle]] : null; });
      });
    }, Promise.resolve(null)).then(function (r) { if (r) index[cle] = r; });
  }
  function citees(e) {
    var out = [];
    function ajoute(v) { if (typeof v === "string" && v.indexOf(":") > 0) out.push(v); else if (v && typeof v === "object" && v.cle) out.push(v.cle); }
    CHAMPS_META.forEach(function (c) { ajoute(e[c[0]]); });
    (e.etats || []).forEach(function (st) { COLONNES_ETATS.forEach(function (c) { ajoute(st[c[0]]); }); });
    if (e.fusion) ajoute(e.fusion.dans);
    (e.absorbe || []).forEach(function (a) { ajoute(a.mission || a.cle); });
    return out.filter(function (c, i) { return out.indexOf(c) === i; });
  }

  var main = document.getElementById("entite");
  var m = location.pathname.match(/\/s\/([^/]+)\/([^/]+)\/(?:index\.html)?$/);
  if (!m) return;
  var serie = decodeURIComponent(m[1]), slug = decodeURIComponent(m[2]);
  clesDe(serie).then(function (connues) {
    var cle = Object.keys(connues).filter(function (c) { return slugCle(c) === slug; })[0];
    if (!cle) throw new Error("aucune entité « " + slug + " » dans la série " + serie);
    return json(UP + "series/" + encodeURIComponent(serie) + "/entites/" + encodeURIComponent(cle) + ".json");
  }).then(function (e) {
    return Promise.all(citees(e).map(resoudre)).then(function () {
      document.title = libelle(e) + " · Laissez-passer A38";
      main.innerHTML = pageEntite(serie, e);
    });
  }).catch(function (err) {
    main.querySelector(".intro").textContent = "Entité introuvable (" + err.message + ").";
  });
})();
