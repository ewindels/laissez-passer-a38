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
    return rechercher(env.BUCKET, url.searchParams, request);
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
    const r = await ligne(env.BUCKET, ...m, request);
    if (r) return r;
  }
  return objet(env.BUCKET, key, request);
}

function formatKo(octets) {
  if (octets < 1000) return "< 1 Ko";
  return `${Math.round(octets / 1000).toString().replace(/\B(?=(\d{3})+(?!\d))/g, " ")} Ko`;
}

// Même mise en forme que `lpa38.markdown.rendre_vue_texte`.
function rendreVueTexte(vues, id, corps, borne) {
  const bloc = vues.blocs[id];
  const statut = vues.statut;
  const base = vues.base || "";
  const lignes = [`# ${bloc.titre}`, ""];
  const metaParts = [`Page : p. ${bloc.page}`];
  if (statut) metaParts.push(`Statut : \`${statut}\``);
  lignes.push(metaParts.join(" · "));
  if (bloc.fil && bloc.fil.length) lignes.push(`Fil d'Ariane : ${bloc.fil.join(" › ")}`);
  lignes.push("");
  if (statut === "brut") {
    lignes.push(
      "> **Avertissement :** ce document est en statut `brut` (au moins un contrôle dépasse son seuil ; " +
        "voir `document.json`). Vérifier les valeurs critiques sur le PDF source.",
      "",
    );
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

// Vue Markdown d'une section ou d'un tableau (`texte/<id>.md[?complet=1]`) avec en-tête minimal et
// taille bornée pour les sections parentes (> seuil). Renvoie null si `texte.vues.json` n'existe pas.
async function vueTexte(bucket, base, id, searchParams, request) {
  const index = await bucket.get(`${base}.vues.json`);
  if (index === null) return null;
  const vues = await index.json();
  const bloc = vues.blocs?.[id];
  if (!bloc) return null;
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
  const bytes = new TextEncoder().encode(rendreVueTexte(vues, id, corps, borne));
  const headers = new Headers({
    "Content-Type": TYPES.md,
    "Content-Length": String(bytes.byteLength),
    "Cache-Control": `public, max-age=${CACHE}`,
    "Access-Control-Allow-Origin": "*",
    ETag: `"${corpsEtag}-${index.etag}-${encodeURIComponent(id)}-${borne ? "b" : "c"}"`,
  });
  if (request.headers.get("If-None-Match") === headers.get("ETag")) {
    return new Response(null, { status: 304, headers });
  }
  return new Response(request.method === "HEAD" ? null : bytes, { headers });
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

// --- Endpoint `/recherche` (même contrat que `lpa38/recherche.py`) ---

const LIMITE_DEFAUT = 10;
const LIMITE_MAX = 50;
const PERIMETRES_VALIDES = new Set(["catalogue", "series", "texte", "tout"]);
const FORMATS_VALIDES = new Set(["md", "json"]);
const AVERTISSEMENT_BRUT =
  "> **Avertissement :** ce document est en statut `brut` (au moins un contrôle dépasse son seuil ; " +
  "voir `document.json`). Vérifier les valeurs critiques sur le PDF source.";
const AIDE_PARAMETRES =
  "Paramètre `q` requis (sauf recherche catalogue avec filtre `collection`, `statut` ou `annee`).\n" +
  "Exemples : `/recherche?q=allegements+generaux`, `/recherche?serie=indicateurs-performance&q=P157`, " +
  "`/recherche?doc=<doc-id>&q=...`, `&type=catalogue|series|texte`, `&statut=conforme,admis`, " +
  "`&limite=10`, `&format=json`.\n";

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
    const t = m[0];
    if (!vus.has(t)) {
      vus.add(t);
      out.push(t);
    }
  }
  return out;
}

function scoreChamps(termes, champs, exactVal = null, requeteNorm = "") {
  if (!termes.length) return [0, 0];
  const trouves = new Set();
  let score = 0;
  for (const [texteNorm, poids] of champs) {
    if (!texteNorm) continue;
    const mots = new Set(texteNorm.match(/[a-z0-9]+/g) || []);
    for (const t of termes) {
      if (mots.has(t)) {
        trouves.add(t);
        score += poids * 2;
      } else if (texteNorm.includes(t)) {
        trouves.add(t);
        score += poids;
      }
    }
  }
  if (exactVal && requeteNorm) {
    if (exactVal === requeteNorm) score += 20;
    else if (exactVal.includes(requeteNorm)) score += 6;
  }
  return [trouves.size, score];
}

function filtrerEtOuOr(candidats, nTermes) {
  if (nTermes === 0) return [candidats, false];
  const et = candidats.filter((c) => c.termes_trouves === nTermes);
  if (et.length) return [et, false];
  if (nTermes > 1) {
    const ou = candidats.filter((c) => c.termes_trouves > 0);
    if (ou.length) return [ou, true];
  }
  return [[], false];
}

async function lireJsonBucket(bucket, key) {
  const obj = await bucket.get(key);
  if (obj === null) return null;
  return obj.json();
}

async function listerSeriesBucket(bucket) {
  const noms = new Set();
  const etatObj = await bucket.get("etat-corpus.jsonl");
  if (etatObj !== null) {
    const txt = await etatObj.text();
    for (const line of txt.split("\n")) {
      if (!line.includes('"serie"')) continue;
      try {
        const row = JSON.parse(line);
        if (row.serie) noms.add(row.serie);
      } catch {}
    }
  }
  if (!noms.size && typeof bucket.list === "function") {
    const listed = await bucket.list({ prefix: "series/", delimiter: "/" });
    for (const p of listed.delimitedPrefixes || []) {
      const nom = p.replace(/^series\//, "").replace(/\/$/, "");
      if (nom) noms.add(nom);
    }
  }
  return [...noms].sort();
}

function plageEditionsSerie(serieData) {
  const eds = serieData?.editions;
  if (!Array.isArray(eds) || !eds.length) return null;
  const millesimes = eds.filter((e) => e && typeof e.millesime === "number").map((e) => e.millesime);
  if (!millesimes.length) return `${eds.length} édition${eds.length > 1 ? "s" : ""}`;
  const lo = Math.min(...millesimes);
  const hi = Math.max(...millesimes);
  return lo !== hi ? `${lo}–${hi}` : String(lo);
}

async function chercherCatalogueBucket(bucket, termes, requeteNorm, { statuts, collection, annee, limite }) {
  const cat = await lireJsonBucket(bucket, "catalogue.json");
  const docs = cat?.documents || [];
  const statutsSet = statuts ? new Set(statuts.map((s) => s.toLowerCase())) : null;
  const colNorm = collection ? collection.replace(/^\/+|\/+$/g, "").toLowerCase() : null;
  const candidats = [];
  for (const d of docs) {
    const st = (d.statut || "").toLowerCase();
    if (statutsSet && !statutsSet.has(st)) continue;
    const col = d.collection || "";
    if (colNorm && col.toLowerCase() !== colNorm && !col.toLowerCase().startsWith(`${colNorm}/`)) continue;
    if (annee !== null && d.millesime !== annee) continue;
    const docId = d.id || "";
    const idNorm = normaliser(docId);
    let nTrouves = 0;
    let score = 0;
    if (termes.length) {
      [nTrouves, score] = scoreChamps(
        termes,
        [
          [idNorm, 5],
          [normaliser(d.titre), 4],
          [normaliser(d.sous_titre), 2],
          [normaliser(col), 2],
          [normaliser(d.emetteur), 1],
          [String(d.millesime ?? ""), 1],
        ],
        idNorm,
        requeteNorm,
      );
      if (nTrouves === 0) continue;
    }
    candidats.push({
      id: docId,
      collection: col,
      titre: d.titre || docId,
      sous_titre: d.sous_titre || null,
      emetteur: d.emetteur || null,
      millesime: d.millesime ?? null,
      statut: d.statut || null,
      score: Math.round(score * 100) / 100,
      termes_trouves: nTrouves,
      lien: `/corpus/${col}/${docId}/sommaire/racine.md`,
    });
  }
  const [retenus, repliOr] = filtrerEtOuOr(candidats, termes.length);
  retenus.sort(
    (a, b) =>
      b.termes_trouves - a.termes_trouves ||
      b.score - a.score ||
      (b.millesime || 0) - (a.millesime || 0) ||
      a.id.localeCompare(b.id),
  );
  return { total: retenus.length, repli_or: repliOr, resultats: retenus.slice(0, limite) };
}

async function chercherSeriesBucket(bucket, termes, requeteNorm, { serie, limite }) {
  let cibles;
  if (serie) {
    const data = await lireJsonBucket(bucket, `series/${serie}/serie.json`);
    if (!data) {
      const dispos = await listerSeriesBucket(bucket);
      const liste = dispos.length ? dispos.join(", ") : "aucune";
      return [null, [404, `Série introuvable : \`${serie}\`. Séries disponibles : ${liste}.\n`]];
    }
    cibles = [[serie, data]];
  } else {
    const dispos = await listerSeriesBucket(bucket);
    const lues = await Promise.all(dispos.map(async (nom) => [nom, await lireJsonBucket(bucket, `series/${nom}/serie.json`)]));
    cibles = lues.filter(([, d]) => d !== null);
  }
  const candidats = [];
  for (const [nom, data] of cibles) {
    const editionsSerie = plageEditionsSerie(data);
    for (const ent of data.cles || []) {
      const cle = ent.cle || "";
      const intitule = ent.intitule || cle;
      const anciens = ent.anciens || ent.anciens_intitules || [];
      const cleNorm = normaliser(cle);
      const intNorm = normaliser(intitule);
      const champs = [
        [cleNorm, 5],
        [intNorm, 4],
      ];
      let meilleurAncien = null;
      let scoreAncMax = 0;
      for (const anc of anciens) {
        const ancNorm = normaliser(anc);
        champs.push([ancNorm, 2]);
        const [ntA, scA] = scoreChamps(termes, [[ancNorm, 2]]);
        if (ntA > 0 && scA > scoreAncMax) {
          scoreAncMax = scA;
          meilleurAncien = anc;
        }
      }
      const [nTrouves, score] = scoreChamps(termes, champs, cleNorm, requeteNorm);
      if (nTrouves === 0) continue;
      const [ntBase] = scoreChamps(termes, [
        [cleNorm, 5],
        [intNorm, 4],
      ]);
      const ancienAffiche = meilleurAncien && ntBase < nTrouves ? meilleurAncien : null;
      candidats.push({
        serie: nom,
        cle,
        intitule,
        ancien_intitule: ancienAffiche,
        editions: ent.editions || editionsSerie,
        score: Math.round(score * 100) / 100,
        termes_trouves: nTrouves,
        lien: `/series/${nom}/resume/${encodeURIComponent(cle)}.md`,
      });
    }
  }
  const [retenus, repliOr] = filtrerEtOuOr(candidats, termes.length);
  retenus.sort(
    (a, b) =>
      b.termes_trouves - a.termes_trouves ||
      b.score - a.score ||
      a.serie.localeCompare(b.serie) ||
      a.cle.localeCompare(b.cle),
  );
  return [{ total: retenus.length, repli_or: repliOr, resultats: retenus.slice(0, limite) }, null];
}

function construireExtrait(texte, termes, maxChars = 240) {
  const propre = texte.replace(/<!--\s*page\s+\d+\s*-->/g, "");
  const lignes = propre
    .split(/\r?\n/)
    .map((l) => l.trim().replace(/\s+/g, " "))
    .filter((l) => l && l !== "---");
  if (!lignes.length) return "";
  let meilleurI = 0;
  let meilleurSc = -1;
  for (let i = 0; i < lignes.length; i++) {
    const ln = normaliser(lignes[i]);
    let sc = 0;
    for (const t of termes) if (ln.includes(t)) sc += 1;
    if (sc > meilleurSc) {
      meilleurSc = sc;
      meilleurI = i;
    }
  }
  let choisies = lignes.slice(meilleurI, meilleurI + 2);
  if (choisies.length === 1 && meilleurI > 0) choisies = [lignes[meilleurI - 1], choisies[0]];
  let extrait = choisies.join("\n");
  if (extrait.length > maxChars) extrait = `${extrait.slice(0, maxChars - 1).trimEnd()}…`;
  return extrait;
}

async function chercherTexteBucket(bucket, docId, termes, requeteNorm, limite) {
  const cat = await lireJsonBucket(bucket, "catalogue.json");
  const entry = (cat?.documents || []).find((d) => d.id === docId);
  if (!entry) return [null, [404, `Document introuvable : \`${docId}\`.\n`]];
  const col = entry.collection || "";
  const base = `corpus/${col}/${docId}`;
  let titre = entry.titre || docId;
  let statut = entry.statut || null;
  const tranches = [];
  const dec = new TextDecoder("utf-8");

  const [mdObj, vues] = await Promise.all([bucket.get(`${base}/texte.md`), lireJsonBucket(bucket, `${base}/texte.vues.json`)]);
  if (mdObj && vues && vues.blocs) {
    const buf = new Uint8Array(await mdObj.arrayBuffer());
    statut = statut || vues.statut || null;
    titre = vues.titre || titre;
    for (const [bid, info] of Object.entries(vues.blocs)) {
      const [debut, fin] = info.chapeau || info.octets;
      tranches.push([bid, info.titre || bid, info.page || 1, dec.decode(buf.subarray(debut, fin))]);
    }
  } else if (mdObj) {
    const [octets, plan] = await Promise.all([
      lireJsonBucket(bucket, `${base}/texte.octets.json`),
      lireJsonBucket(bucket, `${base}/plan.json`),
    ]);
    if (octets) {
      const buf = new Uint8Array(await mdObj.arrayBuffer());
      const sections = plan?.sections || [];
      const tabsMeta = Object.fromEntries((plan?.tableaux || []).map((t) => [t.id, t]));
      const vus = new Set();
      for (let i = 0; i < sections.length; i++) {
        const s = sections[i];
        let [debut, fin] = s.octets;
        if (i + 1 < sections.length && sections[i + 1].octets[0] < fin) fin = sections[i + 1].octets[0];
        tranches.push([s.id, s.titre || s.id, s.page || 1, dec.decode(buf.subarray(debut, fin))]);
        vus.add(s.id);
      }
      for (const [bid, [debut, fin]] of Object.entries(octets)) {
        if (vus.has(bid)) continue;
        const corps = dec.decode(buf.subarray(debut, fin));
        const tm = tabsMeta[bid];
        let tTitre = bid;
        let tPage = 1;
        if (tm) {
          const dernier = (tm.nom || "").split(" › ").pop();
          tTitre = dernier ? dernier.replace(/\s+/g, " ").trim() : `Tableau ${bid}`;
          tPage = (tm.pages && tm.pages[0]) || 1;
        } else {
          const m = /^p(\d{3})-/.exec(bid);
          if (m) tPage = Number(m[1]);
          const prem = corps.split(/\r?\n/).find((l) => l.trim());
          if (prem) tTitre = prem.replace(/^#+\s*/, "").trim().slice(0, 120) || bid;
        }
        tranches.push([bid, tTitre, tPage, corps]);
      }
      if (plan?.titre) titre = plan.titre;
    }
  } else {
    const blocsObj = await bucket.get(`${base}/blocs.jsonl`);
    if (blocsObj) {
      const txt = await blocsObj.text();
      const groupes = new Map();
      let secId = null;
      let secTitre = null;
      let secPage = 1;
      for (const line of txt.split("\n")) {
        if (!line.trim()) continue;
        const b = JSON.parse(line);
        if (b.type === "entete-page" || b.type === "pied-page" || b.type === "sommaire") continue;
        if (b.type === "titre") {
          secId = b.id;
          secTitre = b.texte || b.id;
          secPage = b.page || 1;
        }
        const cle = secId || b.id;
        if (!groupes.has(cle)) groupes.set(cle, [secTitre || b.texte || cle, secId ? secPage : b.page || 1, []]);
        const t = b.texte || (Array.isArray(b.items) ? b.items.join("\n") : "");
        if (t) groupes.get(cle)[2].push(t);
      }
      for (const [bid, [t, p, parts]] of groupes.entries()) tranches.push([bid, t, p, parts.join("\n")]);
    }
  }

  if (!statut) {
    const docMeta = await lireJsonBucket(bucket, `${base}/document.json`);
    if (docMeta) {
      statut = docMeta.verification?.statut || null;
      titre = docMeta.titre || titre;
    }
  }

  const candidats = [];
  for (const [bid, secTitre, page, corps] of tranches) {
    const [nTrouves, score] = scoreChamps(
      termes,
      [
        [normaliser(secTitre), 4],
        [normaliser(corps), 1],
      ],
      normaliser(bid),
      requeteNorm,
    );
    if (nTrouves === 0) continue;
    candidats.push({
      bloc_id: bid,
      titre: secTitre,
      page,
      extrait: construireExtrait(corps, termes),
      score: Math.round(score * 100) / 100,
      termes_trouves: nTrouves,
      lien: `/corpus/${col}/${docId}/texte/${bid}.md`,
    });
  }
  const [retenus, repliOr] = filtrerEtOuOr(candidats, termes.length);
  retenus.sort(
    (a, b) =>
      b.termes_trouves - a.termes_trouves ||
      b.score - a.score ||
      a.page - b.page ||
      a.bloc_id.localeCompare(b.bloc_id),
  );
  return [
    {
      doc: docId,
      collection: col,
      titre,
      statut,
      avertissement_brut: statut === "brut",
      total: retenus.length,
      repli_or: repliOr,
      resultats: retenus.slice(0, limite),
    },
    null,
  ];
}

function rendreMarkdownRecherche(res) {
  const q = res.requete;
  const lignes = [];
  if (res.perimetre === "texte") {
    const tx = res.texte;
    lignes.push(`# Recherche dans \`${tx.doc}\` : \`${q}\``, "");
    const meta = [`Document : ${tx.titre}`, `Collection : \`${tx.collection}\``];
    if (tx.statut) meta.push(`Statut : \`${tx.statut}\``);
    meta.push(`Mode : ${tx.repli_or ? "repli OR (aucun résultat avec tous les termes)" : "ET strict"}`);
    meta.push(`${tx.total} résultat(s)`);
    lignes.push(meta.join(" · "), "");
    if (tx.avertissement_brut) lignes.push(AVERTISSEMENT_BRUT, "");
    if (!tx.resultats.length) lignes.push("_Aucun passage trouvé._");
    for (const r of tx.resultats) {
      lignes.push(`- **${r.titre}** · \`${r.bloc_id}\` · p. ${r.page} · \`${r.lien}\``);
      for (const el of (r.extrait || "").split("\n")) if (el) lignes.push(`  > ${el}`);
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
      if (r.statut) infos.push(`statut : \`${r.statut}\``);
      infos.push(`\`${r.lien}\``);
      lignes.push(`- **${r.titre}** · ${infos.join(" · ")}`);
    }
    lignes.push("");
  }
  if (res.series) {
    const ser = res.series;
    const note = ser.repli_or ? " (repli OR)" : "";
    lignes.push(`## Clés de séries (${ser.resultats.length} / ${ser.total}${note})`, "");
    if (!ser.resultats.length) lignes.push("_Aucune clé de série trouvée._");
    for (const r of ser.resultats) {
      const infos = [`\`${r.serie}\``, `\`${r.cle}\``];
      if (r.editions) infos.push(String(r.editions));
      infos.push(`\`${r.lien}\``);
      lignes.push(`- **${r.intitule}** · ${infos.join(" · ")}`);
      if (r.ancien_intitule) lignes.push(`  _ancien intitulé : ${r.ancien_intitule}_`);
    }
    lignes.push("");
  }
  return `${lignes.join("\n").trimEnd()}\n`;
}

function reponseRecherche(status, contentType, texte, request) {
  const bytes = new TextEncoder().encode(texte);
  const headers = new Headers({
    "Content-Type": contentType,
    "Content-Length": String(bytes.byteLength),
    "Access-Control-Allow-Origin": "*",
  });
  if (status === 200) headers.set("Cache-Control", `public, max-age=${CACHE}`);
  return new Response(request.method === "HEAD" ? null : bytes, { status, headers });
}

async function rechercher(bucket, params, request) {
  const p = (nom, defaut = "") => (params.get(nom) || defaut).trim();
  const q = p("q");
  const fmt = p("format", "md").toLowerCase();
  if (!FORMATS_VALIDES.has(fmt)) {
    return reponseRecherche(400, TYPES.md, `Format invalide : \`${fmt}\` (attendu : \`md\` ou \`json\`).\n`, request);
  }
  let limite = LIMITE_DEFAUT;
  const limS = p("limite");
  if (limS) {
    if (!/^-?\d+$/.test(limS)) {
      return reponseRecherche(400, TYPES.md, `Paramètre \`limite\` invalide : \`${limS}\`.\n`, request);
    }
    limite = Math.max(1, Math.min(LIMITE_MAX, Number(limS)));
  }
  const docId = p("doc");
  const serie = p("serie");
  const collection = p("collection");
  const statutRaw = p("statut");
  const statuts = statutRaw ? statutRaw.split(",").map((s) => s.trim()).filter(Boolean) : null;
  let annee = null;
  const anneeS = p("annee");
  if (anneeS) {
    if (!/^\d{4}$/.test(anneeS)) {
      return reponseRecherche(400, TYPES.md, `Paramètre \`annee\` invalide : \`${anneeS}\`.\n`, request);
    }
    annee = Number(anneeS);
  }
  const typeParam = p("type").toLowerCase();
  if (typeParam && !PERIMETRES_VALIDES.has(typeParam)) {
    return reponseRecherche(
      400,
      TYPES.md,
      `Paramètre \`type\` invalide : \`${typeParam}\` (attendu : \`catalogue\`, \`series\`, \`texte\` ou \`tout\`).\n`,
      request,
    );
  }
  let perimetre;
  if (!typeParam) {
    if (docId) perimetre = "texte";
    else if (serie) perimetre = "series";
    else if (collection || statuts || annee !== null) perimetre = "catalogue";
    else perimetre = "unifie";
  } else {
    perimetre = typeParam === "tout" ? "unifie" : typeParam;
  }

  const termes = extraireTermes(q);
  const requeteNorm = normaliser(q).trim();
  if (perimetre === "texte" && !docId) {
    return reponseRecherche(400, TYPES.md, "Paramètre `doc` requis pour `type=texte`.\n", request);
  }
  if (!termes.length && !(perimetre === "catalogue" && (collection || statuts || annee !== null))) {
    return reponseRecherche(400, TYPES.md, AIDE_PARAMETRES, request);
  }

  const filtres = {};
  if (docId) filtres.doc = docId;
  if (serie) filtres.serie = serie;
  if (collection) filtres.collection = collection;
  if (statuts) filtres.statut = statuts;
  if (annee !== null) filtres.annee = annee;

  const payload = { requete: q, termes, perimetre, limite, repli_or: false, filtres };
  if (perimetre === "texte") {
    const [resTx, err] = await chercherTexteBucket(bucket, docId, termes, requeteNorm, limite);
    if (err) return reponseRecherche(err[0], TYPES.md, err[1], request);
    payload.texte = resTx;
    payload.repli_or = resTx.repli_or;
  } else {
    if (perimetre === "catalogue" || perimetre === "unifie") {
      const resCat = await chercherCatalogueBucket(bucket, termes, requeteNorm, { statuts, collection, annee, limite });
      payload.catalogue = resCat;
      payload.repli_or = payload.repli_or || resCat.repli_or;
    }
    if (perimetre === "series" || perimetre === "unifie") {
      const [resSer, err] = await chercherSeriesBucket(bucket, termes, requeteNorm, { serie: serie || null, limite });
      if (err) return reponseRecherche(err[0], TYPES.md, err[1], request);
      payload.series = resSer;
      payload.repli_or = payload.repli_or || resSer.repli_or;
    }
  }
  if (fmt === "json") return reponseRecherche(200, TYPES.json, `${JSON.stringify(payload, null, 2)}\n`, request);
  return reponseRecherche(200, TYPES.md, rendreMarkdownRecherche(payload), request);
}
