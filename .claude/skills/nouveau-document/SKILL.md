---
name: nouveau-document
description: Faire entrer un nouveau document public (PDF) dans le corpus Laissez-passer A38 : retrouver sa source officielle, l'inscrire au catalogue, puis confier la construction et le parseur à l'agent metteur-au-point, et la fin du travail (coquilles, constats, attentes) à l'agent finisseur. À utiliser dès qu'on demande d'ajouter, d'intégrer ou de traiter un document dans laissez-passer-a38.
---

# Faire entrer un document dans le corpus

**Un document par session.** Tu touches à son entrée dans `catalogue.json`, à `corrections/<doc-id>.jsonl`, `attentes/<doc-id>.json`, `revues/<doc-id>.jsonl`, `signalements/<doc-id>.jsonl` et à sa sortie dans `corpus/`. Une exception, voulue : **un défaut trouvé ici qui existait déjà ailleurs se règle partout.** Les agents changent alors aussi la sortie et les fichiers des autres documents. **Pas de commit** : l'humain relit et commite.

**Tu orchestres, tu ne fais pas le gros du travail.** Ton contexte porte toutes les consignes de l'application (outils, connecteurs, skills) : chaque tour le relit en entier. Le travail long se fait donc dans deux agents au contexte léger, qui lisent leurs consignes eux-mêmes :

| Étape | Qui | Modèle |
| --- | --- | --- |
| 1. Source et provenance | toi | — |
| 2. Catalogue | toi | — |
| 3. Construction, règles du parseur, relecture | agent `metteur-au-point` | Opus |
| 4. Coquilles, constats, attentes | agent `finisseur` | Sonnet |
| 5. Rapport | toi | — |

Ne lis ni `docs/format.md`, ni `docs/parseur.md`, ni le code : les agents le font. Toutes les commandes se lancent depuis la racine du dépôt, avec `.venv/bin/python` (à créer au besoin : `python3.11 -m venv .venv && .venv/bin/pip install -r requirements.txt`).

## 1. Retrouver le document et sa source officielle

- **Le PDF.** Cherche-le d'abord dans `archive/` (`find archive -iname '*mot-clé*'`). Sinon, télécharge-le depuis sa page officielle, dans `archive/sources/_communes/<famille>/` ou `archive/sources/<sujet>/`.
- **La provenance**, pour `catalogue.json` : `page_publication` (la page HTML officielle), `url_pdf` (le lien direct), `recupere_le` et `date_publication`. **Ne reconstruis jamais une URL de mémoire.** Vérifie-la : `curl -sIL <url>` doit répondre 200 avec le bon contenu. Si tu télécharges le PDF, son SHA-256 doit être celui du fichier local.
- **Si un site bloque** (anti-robots, certificat ; budget.gouv.fr est derrière Incapsula), ne le contourne pas : ni archive web, ni miroir, ni navigateur pour forcer. **Demande tout de suite** à l'humain, en une question, ce qui manque : le fichier (s'il n'est pas dans `archive/`), ou l'URL de la page de publication et la date. Donne le titre exact du document. Si le PDF est déjà là, ne l'attends pas : continue, et reporte sa réponse au catalogue quand elle arrive. Ce qui reste inconnu va dans `a_completer`.
- **Réutilisation** : un document d'administration est une `information-publique` (Licence Ouverte). Pour une étude universitaire ou de think tank sans licence libre, `cite-seulement` : signale-le, car il ne doit pas être publié en entier.

## 2. Inscrire le document au catalogue

**Une autre édition de la même série est déjà au catalogue ?** Pars d'elle :

```bash
.venv/bin/python -m lpa38 catalogue-ajouter <nouvel-id> --depuis <doc-id>
```

La commande recopie l'entrée, décale le millésime et les liens, vide la provenance (dans `a_completer`), vérifie que le PDF existe et donne son SHA-256. Complète ensuite la provenance vérifiée.

Sinon, ajoute l'entrée à la main sur le modèle de `plf-2026-vm-t2`. Pour l'identifiant et la collection, lis `docs/format.md`, section 3 : l'identifiant est de la forme `<emetteur>-<millésime>-<sujet>` (`plf-2025-vm-t2`, `ccomptes-2025-dpe`) ; pour un PLF, le millésime est celui du texte.

| Document | `parseur` |
| --- | --- |
| *Voies et moyens* tome 2, PLF 2021 à 2027 | `voies-et-moyens-t2@2021` |
| Tout le reste | rien (parseur générique) |

Renseigne `liens` (`edition-precedente`, `edition-suivante`) pour une série annuelle. Une série de fiches sans parseur dédié se construit d'abord en générique : propose à l'humain d'écrire le parseur dans une session à part.

## 3. Confier la construction et le parseur au `metteur-au-point`

Lance **un** agent, outil Agent, `subagent_type: "metteur-au-point"`, au premier plan. Son message, en quelques lignes :

> Document : `<doc-id>`. Édition voisine : `<doc-id>` (ou aucune). Ce que je sais déjà : … (rien, en général).

Il construit le document, lit les contrôles, écrit les règles du parseur, fait relire un échantillon par des agents Haiku et tranche les constats. Il règle aussi les défauts déjà connus (signalements `defaut-extraction`, défauts des éditions voisines) au lieu de les reconduire. Il écrit un **relais** pour le finisseur dans `dist/revue/<doc-id>/relais.md` : les règles ajoutées et l'attente de chacune, les constats confirmés à transformer en corrections, ce qui est à signaler, l'effet sur les autres documents. Son dernier message en donne le résumé en quelques lignes.

Si le résumé laisse un défaut « comme dans l'édition précédente » sans raison solide, renvoie-le avec SendMessage : il doit le régler, ou dire pourquoi c'est hors de portée.

S'il s'arrête sur une question qui revient à l'humain (une source, un choix de format), pose-la, puis reprends-le avec SendMessage : il garde son contexte.

## 4. Confier la fin au `finisseur`

Lance **un** agent, `subagent_type: "finisseur"`, au premier plan. Ne recopie pas le relais : il le lit lui-même. Son message :

> Document : `<doc-id>`. Édition voisine : `<doc-id>`. Relais : `dist/revue/<doc-id>/relais.md`.

S'il signale un défaut qui demande une règle du parseur, renvoie-le au metteur-au-point avec SendMessage (il a encore tout en tête et complète le relais), puis dis au finisseur, avec SendMessage aussi, de relire la fin du relais. Ne corrige rien toi-même.

## 5. Rendre compte

Reconstruis une dernière fois (`.venv/bin/python -m lpa38 build`) et vérifie que tous les documents sont au statut `controle`. Ton rapport, à partir de ceux des deux agents :

- le statut et les contrôles du document ; les nombres : pages, blocs, tableaux, enregistrements ;
- ce qui reste dans `a_completer` ;
- les règles du parseur ajoutées, et leur effet sur les autres documents ;
- les corrections, par nature ;
- la relecture : pages relues, constats, confirmés, faux positifs ;
- les signalements ajoutés et retirés, par nature (`.venv/bin/python -m lpa38 signalements <doc-id>`). Les défauts non réglés sont dedans, avec leur raison : aucun ne doit figurer seulement dans ton rapport ;
- les étiquettes qui reviennent dans plusieurs documents (`lpa38 signalements`) : propose de les reclasser en règle, en contrôle ou en champ du format (`docs/format.md`, section 12) ;
- les fichiers à relire avant le commit.

Ne commite pas.
