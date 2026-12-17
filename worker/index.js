// Sert le bucket R2 public de Laissez-passer A38 (docs/format.md, section 2, « Servir un tableau »).
//
// Tout chemin est un objet du bucket, servi tel quel (Range, en-têtes conditionnels), sauf deux règles.
// `s/<serie>/<slug>/index.html`, que rien ne stocke, reçoit le modèle `s/entite.html` (ENTITE). Et
// `<dossier>/<nom>/<id>.json` (ou `.md`), que rien ne stocke, est la plage de `<dossier>/<nom>.jsonl` (ou
// `.md`) dont `<dossier>/<nom>.octets.json` donne les octets. Elle sert les tableaux
// (`corpus/…/<doc-id>/tableaux/<id>.json`, lpa38/sortie.py), les entités des séries
// (`series/<serie>/entites/<clé>.json`, lpa38/series), une section ou un tableau du texte
// (`corpus/…/<doc-id>/texte/<id>.md`) et un morceau du sommaire (`corpus/…/<doc-id>/sommaire/<id>.md`,
// lpa38/build.py). L'id est encodé (`encodeURIComponent`) : une clé de série contient `:` et parfois `/`.
// Le Worker ne met rien en forme : la plage est déjà ce qu'on sert. `lpa38 servir` fait la même chose en local.
//
// Cache : une réponse entière (GET sans Range, statut 200) est gardée dans le cache de Cloudflare
// (`caches.default`) le temps de son `Cache-Control` ; une requête suivante ne lit plus R2. Une publication
// se voit donc au plus après CACHE secondes (une semaine pour `archive/`, dont un fichier ne change jamais).

// Sur le chemin encore encodé : un `/` de l'id reste `%2F`.
const LIGNE = /^(.+)\/([^/]+)\/([^/]+)\.(json|md)$/;

// L'extension demandée, celle du fichier où l'on lit la plage.
const SOURCE = { json: "jsonl", md: "md" };

// Une page d'entité de série, que rien ne stocke : on y sert le modèle `s/entite.html`, qui lit l'entité
// dans `series/` (lpa38/assets/entite.js).
const ENTITE = /^s\/[^/]+\/[^/]+\/index\.html$/;

const CACHE = 3600;
const CACHE_ARCHIVE = 7 * 24 * 3600;
const SEUIL_SECTION_BORNE = 8192;

// Pour un objet envoyé sans type (rclone le déduit de l'extension, sauf pour .jsonl et .md).
const TYPES = {
  json: "application/json; charset=utf-8",
  jsonl: "application/json; charset=utf-8",
  md: "text/plain; charset=utf-8",
  txt: "text/plain; charset=utf-8",
};

export default {
  async fetch(request, env, ctx) {
    if (request.method !== "GET" && request.method !== "HEAD") {
      return new Response("Méthode non permise\n", { status: 405, headers: { Allow: "GET, HEAD" } });
    }
    const gardable = request.method === "GET" && !request.headers.has("Range");
    if (gardable) {
      const garde = await caches.default.match(request);
      if (garde) return garde;
    }
    const r = await servir(request, env);
    if (gardable && r.status === 200) ctx.waitUntil(caches.default.put(request, r.clone()));
    return r;
  },
};

// Ce que sert une adresse, avant le cache.
async function servir(request, env) {
  const url = new URL(request.url);
  if (url.pathname.replace(/\/+$/, "") === "/recherche") {
    return rechercher(env.DB, env.BUCKET, url.searchParams, request);
  }
  const brut = url.pathname.replace(/^\/+/, "");
  let key, m;
  try {
    key = decodeURIComponent(brut);
    m = brut.match(LIGNE);
    if (m) m = [decodeURIComponent(`${m[1]}/${m[2]}`), decodeURIComponent(m[3]), m[4]];
  } catch {
    return new Response("Chemin mal encodé\n", { status: 400 });
  }
  if (key === "" || key.endsWith("/")) key += "index.html";
  if (m) {
    if (m[2] === "md" && m[0].endsWith("/texte")) {
      const r = await vueTexte(env.BUCKET, m[0], m[1], url.searchParams, request);
      if (r) return r;
    }
    if (m[2] === "md" && m[0].endsWith("/sommaire")) {
      const r = await vueSommaire(env.BUCKET, m[0], m[1], request);
      if (r) return r;
    }
    const r = await ligne(env.BUCKET, ...m, request);
    if (r) return r;
  }
  return objet(env.BUCKET, key, request);
}

function formatKo(octets) {
  if (octets < 1000) return "< 1 Ko";
  return `${Math.round(octets / 1000).toString().replace(/\B(?=(\d{3})+(?!\d))/g, " ")} Ko`;
}

// Même logique que `lpa38.markdown.trouver_bloc_parent`.
function trouverBlocParent(blocsText, id, vuesBlocs = null) {
  let dernierTitre = null;
  let pos = 0;
  const len = blocsText.length;
  while (pos < len) {
    let fin = blocsText.indexOf("\n", pos);
    if (fin === -1) fin = len;
    const ligneStr = blocsText.slice(pos, fin);
    pos = fin + 1;
    if (!ligneStr.includes('"titre"') && !ligneStr.includes(id)) continue;
    let b;
    try {
      b = JSON.parse(ligneStr);
    } catch {
      continue;
    }
    const bid = b?.id;
    if (b?.type === "titre" && (!vuesBlocs || Object.prototype.hasOwnProperty.call(vuesBlocs, bid))) {
      dernierTitre = bid;
    }
    if (bid === id) return { bloc: b, parentId: dernierTitre };
  }
  return null;
}

function plageIntroTexte(mdBytes, vues) {
  let debut = 0;
  if (mdBytes.length >= 4 && mdBytes[0] === 45 && mdBytes[1] === 45 && mdBytes[2] === 45 && mdBytes[3] === 10) {
    for (let i = 4; i <= mdBytes.length - 5; i++) {
      if (
        mdBytes[i] === 10 &&
        mdBytes[i + 1] === 45 &&
        mdBytes[i + 2] === 45 &&
        mdBytes[i + 3] === 45 &&
        mdBytes[i + 4] === 10
      ) {
        debut = i + 5;
        break;
      }
    }
  }
  const blocs = vues?.blocs || {};
  let fin = mdBytes.length;
  for (const b of Object.values(blocs)) {
    if (b.octets[0] < fin) fin = b.octets[0];
  }
  return [debut, Math.max(debut, fin)];
}

// Même mise en forme que `lpa38.markdown.rendre_vue_texte`.
function rendreVueTexte(vues, id, corps, borne, ancre = null) {
  const bloc = vues.blocs[id];
  const base = vues.base || "";
  const lignes = [`# ${bloc.titre}`, "", `Page : p. ${bloc.page}`];
  if (bloc.fil && bloc.fil.length) lignes.push(`Fil d'Ariane : ${bloc.fil.join(" › ")}`);
  if (ancre) {
    lignes.push(
      `Ancre demandée : \`${ancre.id}\` (bloc \`${ancre.type}\`, p. ${ancre.page}) ` +
        `→ section \`${id}\` (\`${base}/texte/${id}.md\`)`,
    );
  }
  lignes.push("");
  if (bloc.avertissements && bloc.avertissements.length) {
    for (const av of bloc.avertissements) lignes.push(`> ${av}`);
    lignes.push("");
  }
  lignes.push("---", "");
  const corpsPropre = corps.replace(/^\n+|\n+$/g, "");
  if (corpsPropre) lignes.push(corpsPropre, "");
  if (borne) {
    const enfants = bloc.enfants;
    const tailleTotale = bloc.octets[1] - bloc.octets[0];
    lignes.push("## Sous-sections", "");
    for (const [eid, etitre, epage, etaille] of enfants) {
      lignes.push(`- ${etitre} · \`${eid}\` · p. ${epage} · ${formatKo(etaille)} · \`${base}/texte/${eid}.md\``);
    }
    const n = enfants.length;
    lignes.push(
      "",
      `_Section bornée (${formatKo(tailleTotale)} au total, ${n} sous-section${n > 1 ? "s" : ""}). ` +
        `Texte complet : \`${base}/texte/${id}.md?complet=1\`._`,
      "",
    );
  }
  return lignes.join("\n");
}

function rendreVueIntro(vues, corps, ancre) {
  const lignes = [
    `# ${vues.titre || ancre.id}`,
    "",
    `Page : p. ${ancre.page}`,
    `Ancre demandée : \`${ancre.id}\` (bloc \`${ancre.type}\`, p. ${ancre.page})`,
    "",
    "---",
    "",
  ];
  const corpsPropre = corps.replace(/^\n+|\n+$/g, "");
  if (corpsPropre) lignes.push(corpsPropre, "");
  return lignes.join("\n");
}

function insererNoteSommaire(corps, id, raison, resolvedId, urlBase) {
  const note =
    `_Ancre demandée : \`${id}\` (${raison}) → sommaire parent \`${resolvedId}\` ` +
    `(\`${urlBase}/sommaire/${resolvedId}.md\`). Texte : \`${urlBase}/texte/${id}.md\`._`;
  if (corps.startsWith("# ")) {
    const idx = corps.indexOf("\n\n");
    if (idx !== -1) {
      return `${corps.slice(0, idx)}\n\n${note}\n\n${corps.slice(idx + 2)}`;
    }
  }
  return `${note}\n\n${corps}`;
}

function reponseMarkdown(bytes, etag, request) {
  const headers = new Headers({
    "Content-Type": TYPES.md,
    "Content-Length": String(bytes.byteLength),
    "Cache-Control": `public, max-age=${CACHE}`,
    "Access-Control-Allow-Origin": "*",
    ETag: etag,
  });
  if (request.headers.get("If-None-Match") === etag) {
    return new Response(null, { status: 304, headers });
  }
  return new Response(request.method === "HEAD" ? null : bytes, { headers });
}

// Vue Markdown d'une section ou d'un tableau (`texte/<id>.md[?complet=1]`) avec en-tête minimal et
// taille bornée pour les sections parentes (> seuil). Si `id` est un bloc feuille de `blocs.jsonl`, résout
// vers sa section parente (ou l'introduction). Renvoie null si `texte.vues.json` n'existe pas.
async function vueTexte(bucket, base, id, searchParams, request) {
  const index = await bucket.get(`${base}.vues.json`);
  if (index === null) return null;
  const vues = await index.json();
  let resolvedId = id;
  let ancre = null;
  let bloc = vues.blocs?.[id];
  if (!bloc) {
    const docBase = base.slice(0, -"/texte".length);
    const blocsObj = await bucket.get(`${docBase}/blocs.jsonl`);
    if (blocsObj === null) return null;
    const trouve = trouverBlocParent(await blocsObj.text(), id, vues.blocs || {});
    if (!trouve) return null;
    ancre = { id, type: trouve.bloc.type || "bloc", page: trouve.bloc.page || 1 };
    if (trouve.parentId === null) {
      const mdObj = await bucket.get(`${base}.md`);
      if (mdObj === null) return null;
      const mdBytes = new Uint8Array(await mdObj.arrayBuffer());
      const [debut, fin] = plageIntroTexte(mdBytes, vues);
      const corps = fin > debut ? new TextDecoder("utf-8").decode(mdBytes.subarray(debut, fin)) : "";
      const bytes = new TextEncoder().encode(rendreVueIntro(vues, corps, ancre));
      return reponseMarkdown(bytes, `"${mdObj.etag}-${index.etag}-${encodeURIComponent(id)}-intro"`, request);
    }
    resolvedId = trouve.parentId;
    bloc = vues.blocs?.[resolvedId];
    if (!bloc) return null;
  }
  const complet = searchParams.get("complet") === "1" || searchParams.get("complet") === "true";
  const seuil = vues.seuil ?? SEUIL_SECTION_BORNE;
  const taille = bloc.octets[1] - bloc.octets[0];
  const borne = !complet && Array.isArray(bloc.enfants) && bloc.enfants.length > 0 && taille > seuil;
  const [debut, fin] = borne && bloc.chapeau ? bloc.chapeau : bloc.octets;
  let corps = "";
  let corpsEtag = "0";
  if (fin > debut) {
    const obj = await bucket.get(`${base}.md`, { range: { offset: debut, length: fin - debut } });
    if (obj === null) return null;
    corps = await obj.text();
    corpsEtag = obj.etag;
  }
  const bytes = new TextEncoder().encode(rendreVueTexte(vues, resolvedId, corps, borne, ancre));
  return reponseMarkdown(
    bytes,
    `"${corpsEtag}-${index.etag}-${encodeURIComponent(id)}-${borne ? "b" : "c"}"`,
    request,
  );
}

// Morceau du sommaire (`sommaire/<id>.md`). Si `id` n'a pas son propre morceau (section feuille, tableau
// ou bloc feuille de `blocs.jsonl`), résout vers le sommaire parent le plus proche.
async function vueSommaire(bucket, base, id, request) {
  const idxObj = await bucket.get(`${base}.octets.json`);
  if (idxObj === null) return null;
  const somOctets = await idxObj.json();
  if (somOctets[id]) {
    const [debut, fin] = somOctets[id];
    const corps = await bucket.get(`${base}.md`, { range: { offset: debut, length: fin - debut } });
    if (corps === null) return null;
    const headers = new Headers({
      "Content-Type": TYPES.md,
      "Content-Length": String(fin - debut),
      "Cache-Control": `public, max-age=${CACHE}`,
      "Access-Control-Allow-Origin": "*",
      ETag: `"${corps.etag}-${encodeURIComponent(id)}"`,
    });
    if (request.headers.get("If-None-Match") === headers.get("ETag")) {
      return new Response(null, { status: 304, headers });
    }
    return new Response(request.method === "HEAD" ? null : corps.body, { headers });
  }

  const docBase = base.slice(0, -"/sommaire".length);
  const vuesObj = await bucket.get(`${docBase}/texte.vues.json`);
  const vues = vuesObj ? await vuesObj.json() : null;
  const vuesBlocs = vues?.blocs || {};
  const parentDe = {};
  for (const [pid, pinfo] of Object.entries(vuesBlocs)) {
    for (const e of pinfo.enfants || []) parentDe[e[0]] = pid;
  }
  const remonter = (secId) => {
    let cur = secId;
    const vus = new Set();
    while (cur && !somOctets[cur] && !vus.has(cur)) {
      vus.add(cur);
      cur = parentDe[cur] || null;
    }
    if (cur && somOctets[cur]) return cur;
    return somOctets.racine ? "racine" : null;
  };

  let resolvedId = null;
  let raison = null;
  if (Object.prototype.hasOwnProperty.call(vuesBlocs, id)) {
    const info = vuesBlocs[id];
    if (Object.prototype.hasOwnProperty.call(parentDe, id)) {
      resolvedId = remonter(parentDe[id]);
      raison = `section sans sous-section ni tableau, p. ${info.page}`;
    } else {
      const [deb, fin] = info.octets;
      let englobant = null;
      let tailleMin = Infinity;
      for (const [sid, sinfo] of Object.entries(vuesBlocs)) {
        if (sid === id) continue;
        const [sdeb, sfin] = sinfo.octets;
        if (sdeb <= deb && fin <= sfin && sfin - sdeb < tailleMin) {
          englobant = sid;
          tailleMin = sfin - sdeb;
        }
      }
      if (englobant) {
        resolvedId = remonter(englobant);
        raison = `tableau, p. ${info.page}`;
      } else {
        resolvedId = somOctets.racine ? "racine" : null;
        raison = `section sans sous-section ni tableau, p. ${info.page}`;
      }
    }
  } else {
    const blocsObj = await bucket.get(`${docBase}/blocs.jsonl`);
    if (blocsObj === null) return null;
    const trouve = trouverBlocParent(await blocsObj.text(), id, Object.keys(vuesBlocs).length ? vuesBlocs : null);
    if (!trouve) return null;
    resolvedId = trouve.parentId ? remonter(trouve.parentId) : (somOctets.racine ? "racine" : null);
    raison = `bloc \`${trouve.bloc.type || "bloc"}\`, p. ${trouve.bloc.page || 1}`;
  }
  if (!resolvedId || !somOctets[resolvedId]) return null;

  const [debut, fin] = somOctets[resolvedId];
  const somObj = await bucket.get(`${base}.md`, { range: { offset: debut, length: fin - debut } });
  if (somObj === null) return null;
  const corps = await somObj.text();
  const urlBase = vues?.base || `/${docBase}`;
  const bytes = new TextEncoder().encode(insererNoteSommaire(corps, id, raison, resolvedId, urlBase));
  return reponseMarkdown(
    bytes,
    `"${somObj.etag}-${idxObj.etag}-${encodeURIComponent(id)}-${encodeURIComponent(resolvedId)}"`,
    request,
  );
}

// La plage `id` de `<base>.jsonl` (ou `<base>.md`), ou null si `<base>.octets.json` n'existe pas (ce n'est
// pas une adresse de plage, ou une publication d'avant le Worker, où le fichier est stocké) ou ne connaît pas
// cet id.
async function ligne(bucket, base, id, ext, request) {
  const index = await bucket.get(`${base}.octets.json`);
  if (index === null) return null;
  const plage = (await index.json())[id];
  if (!plage) return null;
  const [debut, fin] = plage;
  const corps = await bucket.get(`${base}.${SOURCE[ext]}`, { range: { offset: debut, length: fin - debut } });
  if (corps === null) return null;
  const headers = new Headers({
    "Content-Type": TYPES[ext],
    "Content-Length": String(fin - debut),
    "Cache-Control": `public, max-age=${CACHE}`,
    "Access-Control-Allow-Origin": "*",
    ETag: `"${corps.etag}-${encodeURIComponent(id)}"`,
  });
  if (request.headers.get("If-None-Match") === headers.get("ETag")) {
    return new Response(null, { status: 304, headers });
  }
  return new Response(request.method === "HEAD" ? null : corps.body, { headers });
}

async function objet(bucket, key, request) {
  let obj = await bucket.get(key, { range: request.headers, onlyIf: request.headers });
  if (obj === null && !/\.[^/]+$/.test(key)) {
    key += "/index.html";
    obj = await bucket.get(key, { range: request.headers, onlyIf: request.headers });
  }
  if (obj === null && ENTITE.test(key)) {
    key = "s/entite.html";
    obj = await bucket.get(key, { range: request.headers, onlyIf: request.headers });
  }
  if (obj === null) return new Response("Introuvable\n", { status: 404 });
  const headers = new Headers();
  obj.writeHttpMetadata(headers);
  if (!headers.has("Content-Type") || headers.get("Content-Type") === "application/octet-stream") {
    const type = TYPES[key.split(".").pop()];
    if (type) headers.set("Content-Type", type);
  }
  headers.set("ETag", obj.httpEtag);
  headers.set("Cache-Control", `public, max-age=${key.startsWith("archive/") ? CACHE_ARCHIVE : CACHE}`);
  headers.set("Accept-Ranges", "bytes");
  headers.set("Access-Control-Allow-Origin", "*");
  if (!("body" in obj)) {
    // Condition non remplie : R2 rend l'objet sans son contenu.
    const status = request.headers.has("If-None-Match") || request.headers.has("If-Modified-Since") ? 304 : 412;
    return new Response(null, { status, headers });
  }
  let status = 200;
  let length = obj.size;
  if (obj.range && request.headers.has("Range")) {
    const offset = obj.range.offset ?? obj.size - obj.range.suffix;
    length = obj.range.length ?? obj.size - offset;
    headers.set("Content-Range", `bytes ${offset}-${offset + length - 1}/${obj.size}`);
    status = 206;
  }
  headers.set("Content-Length", String(length));
  return new Response(request.method === "HEAD" ? null : obj.body, { status, headers });
}

// --- Endpoint `/recherche` (Cloudflare D1 FTS5 BM25, même schéma que `lpa38/recherche.py`) ---

const LIMITE_DEFAUT = 10;
const LIMITE_MAX = 50;
const MAX_DOCS_COLLECTION_TEXTE = 50;
const EXTRAITS_PAR_DOC = 3;
const CONCURRENCE_R2 = 4;
const SEUIL_PETITE_SERIE = 500;
const SEUIL_PEU_RESULTATS = 3;
const PERIMETRES_VALIDES = new Set(["catalogue", "series", "texte", "tout"]);
const FORMATS_VALIDES = new Set(["md", "json"]);
const MOTS_VIDES = new Set([
  "a", "au", "aux", "avec", "ce", "ces", "cette", "d", "dans", "de", "des", "dont", "du",
  "en", "est", "et", "l", "la", "le", "les", "ou", "par", "pour", "que", "qui", "s",
  "sa", "sans", "ses", "son", "sont", "sous", "sur", "un", "une",
]);
const AIDE_PARAMETRES =
  "Paramètre `q` requis (sauf recherche catalogue avec filtre `collection` ou `annee`).\n" +
  "Exemples : `/recherche?q=allegements+generaux`, `/recherche?serie=indicateurs-performance&q=P157`, " +
  "`/recherche?doc=<doc-id>&q=...`, `/recherche?collection=<col>&type=texte&q=...`, `/recherche?type=texte&q=...`, " +
  "`&type=catalogue|series|texte|tout`, `&limite=10`, `&format=json`.\n";

function normaliser(texte) {
  if (texte == null || texte === "") return "";
  return String(texte)
    .normalize("NFKD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/[œŒ]/g, "oe")
    .replace(/[æÆ]/g, "ae")
    .toLowerCase();
}

function extraireTermes(requete) {
  const vus = new Set();
  const out = [];
  for (const m of normaliser(requete).matchAll(/[a-z0-9]+/g)) {
    if (!vus.has(m[0])) {
      vus.add(m[0]);
      out.push(m[0]);
    }
  }
  return out;
}

function termesSignificatifs(termes) {
  const sig = termes.filter((t) => !MOTS_VIDES.has(t));
  return sig.length ? sig : termes;
}

function variantesTerme(t) {
  const out = [t];
  if (t.length >= 5 && t.endsWith("aux")) out.push(`${t.slice(0, -3)}al`);
  else if (t.length >= 5 && t.endsWith("al")) out.push(`${t.slice(0, -2)}aux`);
  else if (t.length >= 5 && t.endsWith("s") && !/(?:us|as|os|ss)$/.test(t)) out.push(t.slice(0, -1));
  return out;
}

function clauseFts(t) {
  const varsT = variantesTerme(t);
  return varsT.length === 1 ? `${varsT[0]}*` : `(${varsT.map((v) => `${v}*`).join(" OR ")})`;
}

function extraireRadicaux(termes) {
  const vus = new Set();
  const out = [];
  for (const t of termesSignificatifs(termes)) {
    if (t.length >= 7) {
      const r = t.slice(0, Math.min(6, t.length - 2));
      if (!vus.has(r)) {
        vus.add(r);
        out.push(r);
      }
    }
  }
  return out;
}

function ftsQuery(termes, operateur = "AND") {
  const sig = termesSignificatifs(termes);
  if (!sig.length) return "";
  return sig.map(clauseFts).join(operateur === "OR" ? " OR " : " AND ");
}

function matchAncien(anciensStr, termes, radicaux = []) {
  if (!anciensStr) return null;
  const sondes = [...termesSignificatifs(termes).flatMap(variantesTerme), ...radicaux];
  for (const a of String(anciensStr).split(" | ")) {
    const an = normaliser(a);
    if (sondes.some((s) => an.includes(s))) return a;
  }
  return null;
}

async function execFts(db, sql, params, termes, limite) {
  const sig = termesSignificatifs(termes);
  const { results: rows } = await db.prepare(sql).bind(ftsQuery(sig, "AND"), ...params, limite).all();
  if (rows.length || sig.length <= 1) return [rows, false];
  const { results: rowsOr } = await db.prepare(sql).bind(ftsQuery(sig, "OR"), ...params, limite).all();
  return [rowsOr, rowsOr.length > 0];
}

async function chercherCatalogueD1(db, termes, { collection = "", annee = null, limite = LIMITE_DEFAUT } = {}) {
  const conds = [];
  const params = [];
  if (collection) {
    conds.push("(collection = ? OR collection LIKE ?)");
    params.push(collection, `${collection}%`);
  }
  if (annee !== null) {
    conds.push("millesime = ?");
    params.push(annee);
  }
  const whereExtra = conds.length ? ` AND ${conds.join(" AND ")}` : "";

  if (!termes.length) {
    const where = conds.length ? `WHERE ${conds.join(" AND ")}` : "";
    const totRow = await db.prepare(`SELECT COUNT(*) AS n FROM catalogue_fts ${where}`).bind(...params).first();
    const { results: rows } = await db
      .prepare(`SELECT id, collection, titre, emetteur, millesime, type, lien FROM catalogue_fts ${where} ORDER BY COALESCE(millesime, 0) DESC, id ASC LIMIT ?`)
      .bind(...params, limite)
      .all();
    return { total: totRow?.n ?? 0, repli_or: false, resultats: rows };
  }

  const sql =
    `SELECT id, collection, titre, emetteur, millesime, type, lien, ` +
    `bm25(catalogue_fts, 4.0, 2.0, 6.0, 3.0, 1.0) AS rank ` +
    `FROM catalogue_fts WHERE catalogue_fts MATCH ?${whereExtra} ` +
    `ORDER BY rank ASC, COALESCE(millesime, 0) DESC LIMIT ?`;
  const [rows, repliOr] = await execFts(db, sql, params, termes, limite);
  const qUsed = ftsQuery(termes, repliOr ? "OR" : "AND");
  const totRow = await db
    .prepare(`SELECT COUNT(*) AS n FROM catalogue_fts WHERE catalogue_fts MATCH ?${whereExtra}`)
    .bind(qUsed, ...params)
    .first();
  const resultats = rows.map(({ rank, ...r }) => ({ ...r, score: Math.round(-rank * 10000) / 10000 }));
  return { total: totRow?.n ?? 0, repli_or: repliOr, resultats };
}

async function chercherSeriesD1(db, termes, { serie = null, limite = LIMITE_DEFAUT } = {}) {
  let nbCles = null;
  if (serie) {
    const { results: meta } = await db.prepare("SELECT serie, nb_cles FROM series_meta ORDER BY serie").all();
    const metaMap = new Map(meta.map((r) => [r.serie, r.nb_cles ?? null]));
    if (!metaMap.has(serie)) {
      return [null, [404, `Série inconnue : \`${serie}\` (connues : ${[...metaMap.keys()].join(", ") || "aucune"}).\n`]];
    }
    nbCles = metaMap.get(serie);
  }
  const whereExtra = serie ? " AND serie = ?" : "";
  const params = serie ? [serie] : [];
  const sql =
    `SELECT cle, intitule, anciens, serie, editions, lien, ` +
    `bm25(series_fts, 5.0, 4.0, 2.5, 1.0) AS rank ` +
    `FROM series_fts WHERE series_fts MATCH ?${whereExtra} ` +
    `ORDER BY rank ASC, cle ASC LIMIT ?`;
  let [rows, repliOr] = await execFts(db, sql, params, termes, limite);
  let qUsed = ftsQuery(termes, repliOr ? "OR" : "AND");
  let repliRadical = false;
  let rads = [];
  if (!rows.length) {
    rads = extraireRadicaux(termes);
    if (rads.length) {
      const qRad = rads.map((r) => `${r}*`).join(" OR ");
      const { results: rowsRad } = await db.prepare(sql).bind(qRad, ...params, limite).all();
      if (rowsRad.length) {
        rows = rowsRad;
        qUsed = qRad;
        repliRadical = true;
      }
    }
  }
  const totRow = await db
    .prepare(`SELECT COUNT(*) AS n FROM series_fts WHERE series_fts MATCH ?${whereExtra}`)
    .bind(qUsed, ...params)
    .first();
  const total = totRow?.n ?? 0;
  const resultats = rows.map(({ rank, anciens, ...r }) => {
    const item = { ...r, score: Math.round(-rank * 10000) / 10000 };
    const anc = matchAncien(anciens, termes, repliRadical ? rads : []);
    if (anc && normaliser(anc) !== normaliser(r.intitule)) item.ancien_intitule = anc;
    return item;
  });
  const out = { total, repli_or: repliOr, resultats };
  if (repliRadical) out.repli_radical = true;
  if (serie && (total === 0 || (total <= SEUIL_PEU_RESULTATS && nbCles !== null && nbCles <= SEUIL_PETITE_SERIE))) {
    out.index_cles = `/series/${serie}/cles/racine.md`;
    if (nbCles !== null) out.nb_cles = nbCles;
  }
  return [out, null];
}

async function chercherTexteDocR2(bucket, docMeta, termes, limite) {
  const base = `corpus/${docMeta.collection}/${docMeta.id}`;
  const [vuesObj, mdObj] = await Promise.all([bucket.get(`${base}/texte.vues.json`), bucket.get(`${base}/texte.md`)]);
  const tranches = [];
  let docTitre = docMeta.titre;
  if (vuesObj && mdObj) {
    const vues = await vuesObj.json();
    const mdBytes = new Uint8Array(await mdObj.arrayBuffer());
    const dec = new TextDecoder("utf-8");
    docTitre = vues.titre || docTitre;
    for (const [bid, info] of Object.entries(vues.blocs || {})) {
      const [deb, fin] = info.chapeau || info.octets;
      tranches.push([bid, info.titre || bid, info.page || 1, dec.decode(mdBytes.subarray(deb, fin))]);
    }
  }
  const cands = [];
  for (const [bid, secTitre, page, corps] of tranches) {
    const nt = normaliser(secTitre);
    const nc = normaliser(corps);
    if (!termes.some((t) => nt.includes(t) || nc.includes(t))) continue;
    const motsT = new Set(nt.match(/[a-z0-9]+/g) || []);
    const motsC = new Set(nc.match(/[a-z0-9]+/g) || []);
    const trouves = new Set();
    let score = 0;
    for (const t of termes) {
      if (motsT.has(t) || [...motsT].some((m) => m.startsWith(t))) { trouves.add(t); score += 6; }
      else if (nt.includes(t)) { trouves.add(t); score += 3; }
      if (motsC.has(t) || [...motsC].some((m) => m.startsWith(t))) { trouves.add(t); score += 2; }
      else if (nc.includes(t)) { trouves.add(t); score += 1; }
    }
    if (trouves.size) {
      const lignes = corps.split(/\r?\n/).map((l) => l.trim()).filter((l) => l && !l.startsWith("<!--"));
      const idx = Math.max(0, lignes.findIndex((l) => termes.some((t) => normaliser(l).includes(t))));
      const extrait = lignes.slice(idx, idx + 2).map((l) => l.slice(0, 180)).join("\n");
      cands.push({
        doc: docMeta.id, collection: docMeta.collection, bloc_id: bid, titre: secTitre, page, extrait,
        score: Math.round(score * 100) / 100, _n: trouves.size, lien: `/${base}/texte/${bid}.md`,
      });
    }
  }
  const et = cands.filter((c) => c._n === termes.length);
  const repliOr = !et.length && termes.length > 1 && cands.length > 0;
  const retenus = (et.length ? et : repliOr ? cands : []).sort(
    (a, b) => b._n - a._n || b.score - a.score || a.page - b.page || a.bloc_id.localeCompare(b.bloc_id),
  );
  return {
    doc: docMeta.id, collection: docMeta.collection, titre: docTitre, total: retenus.length, repli_or: repliOr,
    resultats: retenus.slice(0, limite).map(({ _n, ...r }) => r),
  };
}

async function chercherTexteCollectionR2(db, bucket, collection, annee, termes, limite) {
  const conds = ["(collection = ? OR collection LIKE ?)"];
  const params = [collection, `${collection}%`];
  if (annee !== null) {
    conds.push("millesime = ?");
    params.push(annee);
  }
  const where = `WHERE ${conds.join(" AND ")}`;
  const totRow = await db.prepare(`SELECT COUNT(*) AS n FROM docs_meta ${where}`).bind(...params).first();
  const docsTotal = totRow?.n ?? 0;
  const { results: docs } = await db
    .prepare(
      `SELECT id, collection, titre, millesime FROM docs_meta ${where} ` +
      `ORDER BY COALESCE(millesime, 0) DESC, id ASC LIMIT ?`,
    )
    .bind(...params, MAX_DOCS_COLLECTION_TEXTE)
    .all();

  const bruts = [];
  for (let i = 0; i < docs.length; i += CONCURRENCE_R2) {
    const lot = docs.slice(i, i + CONCURRENCE_R2);
    const resLot = await Promise.all(lot.map((d) => chercherTexteDocR2(bucket, d, termes, limite)));
    for (let j = 0; j < lot.length; j++) {
      const resDoc = resLot[j];
      if (resDoc && resDoc.resultats.length) {
        bruts.push({ ...resDoc, millesime: lot[j].millesime ?? null });
      }
    }
  }

  const etDocs = bruts.filter((d) => !d.repli_or);
  const repliOr = !etDocs.length && bruts.length > 0;
  const trouves = (etDocs.length ? etDocs : bruts).sort(
    (a, b) => (b.millesime || 0) - (a.millesime || 0) || b.resultats[0].score - a.resultats[0].score || a.doc.localeCompare(b.doc),
  );

  const total = trouves.reduce((s, d) => s + d.total, 0);
  const retenus = trouves.slice(0, limite);
  const parDoc = retenus.length ? Math.min(limite, Math.max(EXTRAITS_PAR_DOC, Math.floor(limite / retenus.length))) : 0;
  const documents = [];
  const resultats = [];
  for (const d of retenus) {
    const extraits = d.resultats.slice(0, parDoc).map((r) => ({ ...r, ancre: `${d.doc}#${r.bloc_id}` }));
    documents.push({
      doc: d.doc, collection: d.collection, titre: d.titre,
      millesime: d.millesime, total: d.total, repli_or: d.repli_or,
      resultats: extraits,
    });
    resultats.push(...extraits);
  }
  return {
    collection, docs_parcourus: docs.length, docs_total: docsTotal,
    docs_trouves: trouves.length, total, repli_or: repliOr,
    documents, resultats,
  };
}

async function chercherTexteD1(db, bucket, termes, { docId = "", collection = "", annee = null, limite = LIMITE_DEFAUT } = {}) {
  if (docId) {
    const docMeta = await db.prepare("SELECT id, collection, titre FROM docs_meta WHERE id = ?").bind(docId).first();
    if (!docMeta) return [null, [404, `Document introuvable : \`${docId}\`.\n`]];
    return [await chercherTexteDocR2(bucket, docMeta, termes, limite), null];
  }
  if (collection) {
    return [await chercherTexteCollectionR2(db, bucket, collection, annee, termes, limite), null];
  }
  const conds = [];
  const params = [];
  if (annee !== null) {
    conds.push("d.millesime = ?");
    params.push(annee);
  }
  const whereExtra = conds.length ? ` AND ${conds.join(" AND ")}` : "";
  const sql =
    `SELECT d.id AS doc_id, t.bloc_id, t.titre, d.collection, d.titre AS doc_titre, t.page, ` +
    `bm25(texte_fts) AS rank ` +
    `FROM texte_fts t JOIN docs_meta d ON d.doc_num = t.doc_num ` +
    `WHERE texte_fts MATCH ?${whereExtra} ` +
    `ORDER BY rank ASC, t.page ASC, t.bloc_id ASC LIMIT ?`;
  const [rows, repliOr] = await execFts(db, sql, params, termes, limite);
  const qUsed = ftsQuery(termes, repliOr ? "OR" : "AND");
  const totRow = await db
    .prepare(`SELECT COUNT(*) AS n FROM texte_fts t JOIN docs_meta d ON d.doc_num = t.doc_num WHERE texte_fts MATCH ?${whereExtra}`)
    .bind(qUsed, ...params)
    .first();
  const resultats = rows.map((r) => ({
    doc: r.doc_id, collection: r.collection, doc_titre: r.doc_titre,
    bloc_id: r.bloc_id, titre: r.titre, page: r.page,
    score: Math.round(-r.rank * 10000) / 10000, lien: `/corpus/${r.collection}/${r.doc_id}/texte/${r.bloc_id}.md`,
  }));
  return [{ total: totRow?.n ?? 0, repli_or: repliOr, resultats }, null];
}

function rendreMarkdownRecherche(res) {
  const q = res.requete;
  const lignes = [];
  if (res.perimetre === "texte") {
    const tx = res.texte;
    const mode = tx.repli_or ? "repli OR (aucun résultat avec tous les termes)" : "ET strict";
    if (tx.doc) {
      lignes.push(`# Recherche dans \`${tx.doc}\` : \`${q}\``, "",
        `Document : ${tx.titre} · Collection : \`${tx.collection}\` · Mode : ${mode} · ${tx.total} résultat(s)`, "");
    } else if (Array.isArray(tx.documents)) {
      const meta = [`Collection : \`${tx.collection}\``];
      if (res.filtres?.annee != null) meta.push(`Année : ${res.filtres.annee}`);
      meta.push(`Mode : ${mode}`, `${tx.docs_trouves} document(s) (${tx.docs_parcourus} parcourus)`, `${tx.total} résultat(s)`);
      lignes.push(`# Recherche plein texte dans \`${tx.collection}\` : \`${q}\``, "", meta.join(" · "), "");
      if (tx.docs_parcourus < tx.docs_total) {
        lignes.push(`_Seuls les ${tx.docs_parcourus} documents les plus récents sur ${tx.docs_total} ont été parcourus ; préciser \`collection\` ou ajouter \`annee\`._`, "");
      }
      if (!tx.documents.length) lignes.push("_Aucun passage trouvé._");
      for (const doc of tx.documents) {
        const infos = [];
        if (doc.millesime) infos.push(String(doc.millesime));
        infos.push(`${doc.total} résultat(s)`);
        lignes.push(`## \`${doc.doc}\` — ${doc.titre} (${infos.join(" · ")})`, "");
        for (const r of doc.resultats) {
          lignes.push(`- **${r.titre}** · \`${r.ancre}\` · p. ${r.page} · \`${r.lien}\``);
          if (r.extrait) {
            for (const el of r.extrait.split(/\r?\n/)) {
              if (el) lignes.push(`  > ${el}`);
            }
          }
        }
        lignes.push("");
      }
      return `${lignes.join("\n").trimEnd()}\n`;
    } else {
      lignes.push(`# Recherche plein texte : \`${q}\``, "", `Mode : ${mode} · ${tx.total} résultat(s)`, "");
    }
    if (!tx.resultats.length) lignes.push("_Aucun passage trouvé._");
    for (const r of tx.resultats) {
      const prefix = tx.doc ? "" : `\`${r.doc}\` · `;
      lignes.push(`- ${prefix}**${r.titre}** · \`${r.bloc_id}\` · p. ${r.page} · \`${r.lien}\``);
      if (r.extrait) {
        for (const el of r.extrait.split(/\r?\n/)) {
          if (el) lignes.push(`  > ${el}`);
        }
      }
    }
    return `${lignes.join("\n")}\n`;
  }

  lignes.push(q ? `# Recherche : \`${q}\`` : "# Recherche catalogue", "");
  if (res.repli_or) lignes.push("_Repli OR utilisé (aucun résultat ne contient tous les termes)._", "");
  if (res.catalogue) {
    const cat = res.catalogue;
    const note = cat.repli_or ? " (repli OR)" : "";
    lignes.push(`## Catalogue (${cat.resultats.length} / ${cat.total}${note})`, "");
    if (!cat.resultats.length) lignes.push("_Aucun document trouvé._");
    for (const r of cat.resultats) {
      const infos = [`\`${r.id}\``, `\`${r.collection}\``];
      if (r.millesime) infos.push(String(r.millesime));
      lignes.push(`- **${r.titre}** · ${[...infos, `\`${r.lien}\``].join(" · ")}`);
    }
    lignes.push("");
  }
  if (res.series) {
    const ser = res.series;
    const note = ser.repli_or ? " (repli OR)" : ser.repli_radical ? " (correspondance élargie)" : "";
    lignes.push(`## Clés de séries (${ser.resultats.length} / ${ser.total}${note})`, "");
    if (!ser.resultats.length) lignes.push("_Aucune clé de série trouvée._");
    for (const r of ser.resultats) {
      const infos = [`\`${r.serie}\``, `\`${r.cle}\``];
      if (r.editions) infos.push(String(r.editions));
      lignes.push(`- **${r.intitule}** · ${[...infos, `\`${r.lien}\``].join(" · ")}`);
      if (r.ancien_intitule) lignes.push(`  _ancien intitulé : ${r.ancien_intitule}_`);
    }
    if (ser.index_cles) {
      const nb = ser.nb_cles != null ? ` (${ser.nb_cles} clés)` : "";
      if (ser.total === 0) {
        const qEnc = encodeURIComponent(q).replace(/%20/g, "+");
        lignes.push(
          "",
          `_Parcourir toutes les clés${nb} : \`${ser.index_cles}\` · ` +
            `ou chercher dans toutes les séries : \`/recherche?type=series&q=${qEnc}\`._`,
        );
      } else {
        lignes.push("", `_Index complet de la série${nb} : \`${ser.index_cles}\`._`);
      }
    }
    lignes.push("");
  }
  return `${lignes.join("\n").trimEnd()}\n`;
}

function reponseRecherche(status, contentType, body, request) {
  const bytes = new TextEncoder().encode(body);
  const headers = new Headers({
    "Content-Type": contentType,
    "Content-Length": String(bytes.byteLength),
    "Cache-Control": status === 200 ? `public, max-age=${CACHE}` : "no-store",
    "Access-Control-Allow-Origin": "*",
  });
  return new Response(request.method === "HEAD" ? null : bytes, { status, headers });
}

async function rechercher(db, bucket, params, request) {
  if (!db) return reponseRecherche(503, TYPES.md, "Base D1 (`DB`) non configurée sur le Worker.\n", request);
  const p = (nom, defaut = "") => (params.get(nom) ?? defaut).trim();
  const q = p("q");
  const fmt = p("format", "md").toLowerCase();
  if (!FORMATS_VALIDES.has(fmt)) return reponseRecherche(400, TYPES.md, `Format invalide : \`${fmt}\` (attendu : \`md\` ou \`json\`).\n`, request);
  let limite = LIMITE_DEFAUT;
  const limS = p("limite");
  if (limS) {
    if (!/^-?\d+$/.test(limS)) return reponseRecherche(400, TYPES.md, `Paramètre \`limite\` invalide : \`${limS}\`.\n`, request);
    limite = Math.max(1, Math.min(LIMITE_MAX, Number.parseInt(limS, 10)));
  }
  const docId = p("doc");
  const serie = p("serie");
  const collection = p("collection");
  let annee = null;
  const anneeS = p("annee");
  if (anneeS) {
    if (!/^-?\d+$/.test(anneeS)) return reponseRecherche(400, TYPES.md, `Paramètre \`annee\` invalide : \`${anneeS}\`.\n`, request);
    annee = Number.parseInt(anneeS, 10);
  }
  const typeParam = p("type").toLowerCase();
  if (typeParam && !PERIMETRES_VALIDES.has(typeParam)) {
    return reponseRecherche(400, TYPES.md, `Paramètre \`type\` invalide : \`${typeParam}\` (attendu : \`catalogue\`, \`series\`, \`texte\` ou \`tout\`).\n`, request);
  }
  const perimetre = !typeParam
    ? (docId ? "texte" : serie ? "series" : (collection || annee !== null) ? "catalogue" : "unifie")
    : (typeParam === "tout" ? "unifie" : typeParam);
  const termes = extraireTermes(q);
  if (!termes.length && !(perimetre === "catalogue" && (collection || annee !== null))) {
    return reponseRecherche(400, TYPES.md, AIDE_PARAMETRES, request);
  }

  const filtres = {};
  if (docId) filtres.doc = docId;
  if (serie) filtres.serie = serie;
  if (collection) filtres.collection = collection;
  if (annee !== null) filtres.annee = annee;

  const payload = { requete: q, termes, perimetre, limite, repli_or: false, filtres };
  if (perimetre === "texte") {
    const [resTx, err] = await chercherTexteD1(db, bucket, termes, { docId, collection, annee, limite });
    if (err) return reponseRecherche(err[0], TYPES.md, err[1], request);
    payload.texte = resTx;
    payload.repli_or = resTx.repli_or;
  } else {
    if (perimetre === "catalogue" || perimetre === "unifie") {
      const resCat = await chercherCatalogueD1(db, termes, { collection, annee, limite });
      payload.catalogue = resCat;
      payload.repli_or = payload.repli_or || resCat.repli_or;
    }
    if (perimetre === "series" || perimetre === "unifie") {
      const [resSer, err] = await chercherSeriesD1(db, termes, { serie: serie || null, limite });
      if (err) return reponseRecherche(err[0], TYPES.md, err[1], request);
      payload.series = resSer;
      payload.repli_or = payload.repli_or || resSer.repli_or;
    }
  }
  if (fmt === "json") return reponseRecherche(200, TYPES.json, `${JSON.stringify(payload, null, 2)}\n`, request);
  return reponseRecherche(200, TYPES.md, rendreMarkdownRecherche(payload), request);
}
