# Orientation du projet (revue du 10 décembre 2026)

*Une trace de la revue d'orientation : ce qu'A38 apporte, ce qui existe déjà ailleurs, ce qu'on change. Les chantiers qui en découlent sont dans [projet.md](projet.md).*

## 1. L'intuition de départ

Les documents publics qui disent comment l'État dépense, prélève et évalue ses politiques sont dispersés : budget.gouv.fr, l'Assemblée, le Sénat, la Cour des comptes, les inspections, les services statistiques, les agences. Certains sites bloquent les robots. Presque tout est en PDF, et les tableaux, qui portent l'essentiel de l'information, s'y lisent mal. Un agent qui lit un PAP de 366 pages dépense environ 200 000 tokens sans pouvoir vérifier ce qu'il lit.

A38 veut être l'endroit où un humain ou un agent trouve vite la donnée qui répond à sa question : dans un format standard, facile à lire, avec la source à côté.

## 2. Ce qui existe déjà

- **Les crédits budgétaires** par mission, programme, action (et sous-action), prévus et exécutés, sont publiés en CSV sur data.gouv.fr pour une bonne partie des années (exemples : [PLF 2025 selon destination](https://www.data.gouv.fr/datasets/plf-2025-depenses-2025-selon-destination), [PLF 2020](https://www.data.gouv.fr/fr/datasets/5da901289ce2e7311252078d/), [LFI 2019](https://www.data.gouv.fr/datasets/loi-de-finances-initiale-pour-2019-lfi-2019-1)).
- **Les objectifs et indicateurs de performance** des PAP et RAP le sont aussi, au moins de 2015 à 2025 ([PLF 2025 (PAP)](https://www.data.gouv.fr/datasets/plf-2025-performance-de-la-depense-pap/informations), [RAP 2024](https://www.data.gouv.fr/datasets/performance-de-la-depense-rap-2024/informations), [PLF 2016](https://www.data.gouv.fr/fr/datasets/plf-2016-donnees-du-volet-performance/)).
- **Quelques annexes** existent en données : budget vert ([PLF 2026](https://www.data.gouv.fr/datasets/plf-2026-budget-vert)), jaune opérateurs ([PLF 2014](https://www.data.gouv.fr/datasets/projet-de-loi-de-finances-pour-2014-plf-2014-jaune-operateurs-de-letat-credits-verses-aux-operateurs)).
- **data.gouv.fr a un serveur MCP officiel**, expérimental, sans clé, qui ouvre plus de 74 000 jeux de données aux agents depuis février 2026 ([annonce](https://www.data.gouv.fr/posts/experimentation-autour-dun-serveur-mcp-pour-datagouv)).
- **Les modèles lisent de mieux en mieux les PDF**, seuls ou avec des outils comme Docling, Marker ou Mistral OCR.

Ces jeux ont des trous (surtout avant 2013) et des métadonnées inégales, à vérifier année par année. Mais en décembre 2026, environ 95 % du corpus (1 365 PAP et RAP sur 1 429 documents) sert surtout à produire `credits-budgetaires` et `indicateurs-performance`, dont l'État publie déjà la plupart des chiffres.

## 3. Ce qu'A38 apporte et que personne ne fait

1. **Les tableaux que personne ne publie en données** : justification au premier euro, emplois et masse salariale, opérateurs, échéanciers, fiches de dépenses fiscales, évaluations préalables, tableaux des rapports de la Cour des comptes et des inspections.
2. **Les documents hors du circuit de l'open data** : Cour des comptes, Sénat, Assemblée, CPO, France Stratégie, inspections, études des services statistiques. C'est là que la dispersion et les blocages sont les pires. L'archive en contient environ 965, que le corpus ne couvre pas encore.
3. **La preuve** : chaque chiffre renvoie à sa page et à sa cellule dans une source archivée avec son SHA-256, et les totaux sont vérifiés. Un CSV officiel ne dit pas d'où vient un chiffre.
4. **Le texte qui explique les chiffres** : pourquoi un écart, quelle méthode, quelle évaluation, relié aux chiffres et cherchable dans tout le corpus.
5. **Les séries longues** sur des intitulés stables malgré les renommages et les renumérotations.

**Conclusion.** Le projet a du sens. Sa valeur est dans ces cinq points, pas dans les crédits et les indicateurs des PAP, qu'on refait en partie à partir des PDF.

## 4. Les choix techniques

**À garder.**
- L'archive des sources avec SHA-256 et la provenance jusqu'au bloc ou à la cellule.
- Un parseur déterministe, pas un modèle à chaque lecture.
- Les contrôles de cohérence interne (totaux, identités) : ce sont eux qui rendent les chiffres fiables.
- La surcouche de corrections et les signalements.
- Les formats standards (Parquet, Frictionless, Markdown) et R2 en statique.

**À changer.**
1. **On ne mesure pas ce qui compte.** Les indicateurs du projet comptent des défauts d'extraction. Aucun ne dit si un citoyen ou un agent trouve la bonne réponse. Il faut un jeu de questions réelles, avec leur réponse vérifiée à la source, et mesurer de bout en bout : bonne réponse, tokens, temps.
2. **L'effort va surtout à la mise en page du texte** (frontières de blocs, intertitres, puces : environ 190 000 blocs). Les outils standards et les modèles font de mieux en mieux cette partie, et la perfection y rapporte le moins. Notre parseur doit garder les tableaux, les nombres et les contrôles. Pour le texte, il faut le comparer à un outil standard sur le jeu repère avant d'y investir davantage.
3. **Les données officielles sont une source, pas un concurrent.** Pour les crédits et les indicateurs, prendre les CSV officiels quand ils existent. Les PDF restent la preuve, la source des années manquantes et le moyen de les vérifier.
4. **Personne ne trouve ce qu'on publie.** Les pages sont dessinées en JavaScript : un moteur ou un agent de recherche web n'en voit que l'en-tête. Il n'y a pas de recherche, et la carte d'un document coûte environ 35 000 tokens. Le chantier « Accès des agents » ([projet.md](projet.md), issue #76) passe devant le parseur.
5. **Le corpus est profond mais étroit.** Les prochaines entrées visent la largeur : Cour des comptes, rapports parlementaires, inspections, annexes du PLFSS, jaunes, études statistiques. Une partie de ces sources est en HTML, CSV ou XLSX : le corpus doit les accepter.

## 5. Ordre des chantiers

1. **Jeu de questions** (`evaluation/questions.jsonl`) : les questions d'un citoyen ou d'un journaliste qui ne sait pas ce que couvre A38, chacune reliée à ses sources et à leur état (dans le corpus, dans l'archive, à acquérir). Il dit quoi ingérer et sert de mesure.
2. **Accès des agents** (#76), en commençant par donner un nom à chaque tableau et par des pages lisibles sans JavaScript.
3. **Comparaison du texte** : un outil standard contre notre parseur, sur le jeu repère.
4. **Données officielles** comme source pour les crédits et les indicateurs.
5. **Élargir le corpus** dans l'ordre que donne le jeu de questions, y compris les sources HTML, CSV et XLSX.

Les documents `brut` restent publiés, marqués comme tels. Leur revue (`totaux-tableaux`) passe après ces chantiers.

## 6. Le jeu de questions

`evaluation/questions.jsonl` contient 64 questions, écrites comme les poserait un citoyen (37) ou un journaliste (27) qui ne sait pas ce que couvre A38. Une ligne par question :

- `id`, `profil` (`citoyen`, `journaliste`), `theme`, `question` ;
- `attendu` : ce que doit contenir une bonne réponse ;
- `sources` : les documents qui y répondent, chacun avec son `etat` : `corpus` (sa `collection` est ingérée), `archive` (son chemin sous `archive/`, pas encore ingéré) ou `a-acquerir` (à trouver et à déposer) ;
- `couverture` : `corpus` (tout est ingéré), `partielle` (une partie est ingérée), `archive` (rien n'est ingéré mais tout ou partie est archivé) ou `a-acquerir` ;
- `reponse` et `preuves` : la réponse vérifiée à la source et ses adresses (`<doc-id>#<bloc>` ou chemin), vides tant que personne ne l'a vérifiée.

Au 10 décembre 2026 : 7 questions en `corpus`, 27 en `partielle`, 26 en `archive`, 4 en `a-acquerir` (q035 est passée en `partielle` à la première mesure : le compte de concours financiers de l'audiovisuel public manque). Le corpus actuel ne répond seul qu'à une question sur neuf.

**Comment s'en servir.**
- Il ordonne les entrées : on ingère d'abord ce qui fait passer le plus de questions en `corpus`.
- Il mesure : un agent qui ne connaît pas le site reçoit la question et l'adresse du site, sans autre aide ; on note s'il trouve la `reponse`, avec combien de tokens et en combien de temps.
- On ne l'adapte pas au corpus : une question sans réponse dans A38 est une information, pas une question à retirer. On ajoute une question quand un vrai lecteur la pose.

**Première mesure (10 décembre 2026).** Un agent neuf a reçu les 8 questions alors en `corpus` et l'adresse du site local, sans autre aide (curl seul, sans outil Parquet, 25 requêtes au plus par question). Il en a réussi 5 avec une confiance haute ou moyenne, 2 en partie, et a échoué sur 1. Coût de l'agent : 127 000 tokens et 3 min 17 pour les 8 questions.

| Question | Résultat | Requêtes | Téléchargé | Ce qui a gêné |
| --- | --- | ---: | ---: | --- |
| q003 charge de la dette | juste, 2010-2027 | 5 | 1,55 Mo | trouver la clé (P117) : `serie.json` pèse 639 Ko |
| q006 pouvoirs publics | juste | 3 | 123 Ko | les clés P501, P511, P521 venaient de sa mémoire |
| q009 niches fiscales | juste | 2 | 29 Ko | rien |
| q032 postes d'enseignants | échec : une seule année | 13 | 20 Ko | aucune série des emplois ; 3 à 4 requêtes par programme et par année |
| q035 audiovisuel public | partiel | 6 | 15 Ko | une seule édition ; compte de concours financiers absent |
| q049 prisons | juste, 2017-2025 | 3 | 3,0 Mo | `serie.json` des indicateurs pèse 2,95 Mo |
| q052 policiers et gendarmes | partiel : deux années | 9 | 29 Ko | aucune série des emplois |
| q056 demandeurs d'asile | juste pour l'action 303-02 | 1 | 364 Ko | clé venue de sa mémoire ; entité lourde (points en double) |

Ce qui marche : chaque chiffre remonte à sa cellule, `texte/<id>.md` et le sommaire en morceaux sont petits et clairs, une série répond en 1 à 3 requêtes quand on connaît la clé. Les trois manques, dans l'ordre (repris dans `docs/projet.md`) : passer d'un mot (« Élysée », « asile ») à une clé sans télécharger `serie.json` ; une série des emplois ; des entités allégées. Les trois sont faits depuis : `cles/` et `resume/` dans chaque série, et la série `emplois` (q032 et q052 y répondent).

