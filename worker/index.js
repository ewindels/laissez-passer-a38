// Sert le bucket R2 public de Laissez-passer A38 (docs/format.md, section 2, « Servir un tableau »).
//
// Tout chemin est un objet du bucket, servi tel quel (Range, en-têtes conditionnels), sauf un :
// `corpus/…/<doc-id>/tableaux/<id>.json`, que rien ne stocke. C'est la ligne du tableau dans
// `tableaux.jsonl`, trouvée par ses octets dans `tableaux.octets.json` (lpa38/sortie.py). Le Worker ne
// met rien en forme : la ligne est déjà ce qu'on sert. `lpa38 servir` fait la même chose en local.

const TABLEAU = /^(corpus\/.+)\/tableaux\/([^/]+)\.json$/;

// Pour un objet envoyé sans type (rclone le déduit de l'extension, sauf pour .jsonl et .md).
const TYPES = {
  json: "application/json; charset=utf-8",
  jsonl: "application/json; charset=utf-8",
  md: "text/plain; charset=utf-8",
  txt: "text/plain; charset=utf-8",
};

export default {
  async fetch(request, env) {
    if (request.method !== "GET" && request.method !== "HEAD") {
      return new Response("Méthode non permise\n", { status: 405, headers: { Allow: "GET, HEAD" } });
    }
    let key = decodeURIComponent(new URL(request.url).pathname).replace(/^\/+/, "");
    if (key === "" || key.endsWith("/")) key += "index.html";
    const m = key.match(TABLEAU);
    if (m) {
      const r = await tableau(env.BUCKET, m[1], m[2], request);
      if (r) return r;
    }
    return objet(env.BUCKET, key, request);
  },
};

// La ligne d'un tableau, ou null si le document n'a pas de `tableaux.octets.json` (publication d'avant
// le Worker, où le fichier du tableau est stocké) ou ne connaît pas ce tableau.
async function tableau(bucket, doc, id, request) {
  const index = await bucket.get(`${doc}/tableaux.octets.json`);
  if (index === null) return null;
  const plage = (await index.json())[id];
  if (!plage) return null;
  const [debut, fin] = plage;
  const ligne = await bucket.get(`${doc}/tableaux.jsonl`, { range: { offset: debut, length: fin - debut } });
  if (ligne === null) return null;
  const headers = new Headers({
    "Content-Type": TYPES.json,
    "Content-Length": String(fin - debut),
    "Cache-Control": "public, max-age=300",
    "Access-Control-Allow-Origin": "*",
    ETag: `"${ligne.etag}-${id}"`,
  });
  if (request.headers.get("If-None-Match") === headers.get("ETag")) {
    return new Response(null, { status: 304, headers });
  }
  return new Response(request.method === "HEAD" ? null : ligne.body, { headers });
}

async function objet(bucket, key, request) {
  let obj = await bucket.get(key, { range: request.headers, onlyIf: request.headers });
  if (obj === null && !/\.[^/]+$/.test(key)) {
    key += "/index.html";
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
