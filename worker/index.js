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
  const brut = new URL(request.url).pathname.replace(/^\/+/, "");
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
    const r = await ligne(env.BUCKET, ...m, request);
    if (r) return r;
  }
  return objet(env.BUCKET, key, request);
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
