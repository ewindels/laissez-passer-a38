---
id: dge-2020-evaluation-jei
titre: 'Évaluation du dispositif Jeune entreprise innovante (JEI) : rapport final'
sous_titre: Direction générale des entreprises, octobre 2020
emetteur: dge
millesime: 2020
type: rapport-evaluation
date_publication: null
langue: fr
source:
  sha256: 15f2d0618d0c084f6a7654e0bc4e416575a8e74544702a5f9fcaef346be9566c
  octets: 803653
  pages: 66
reutilisation:
  regime: information-publique
  licence: etalab-2.0
errata: []
---

<!-- p. 1 -->
<!-- pied-page: 1 -->

# ´Evaluation du dispositif Jeune entreprise innovante (JEI) Un exemple d’application du mod`ele d’analyse de sensibilit´e

# de Rosenbaum

## Simon Quantin ∗ Simon Bunel † Cl´emence Lenoir ‡

R´esum´e

Mis en place en 2004, le dispositif « Jeune Entreprise Innovante » (JEI) permet aux entreprises nouvellement cr´e´ees et dont les d´epenses de recherche et d´eveloppement sont suffisamment importantes de b´en´eficier d’all´egements sociaux et fiscaux, notamment d’exon´erations de cotisations sociales patronales pour les emplois d´edi´es `a la recherche. Cette ´etude propose ainsi une ´evaluation ex post des effets de ce dispositif sur l’emploi salari´e (total ou d´edi´e `a la recherche) et sur les salaires.

Pour cela, nous nous appuyons sur un appariement des JEI avec des entreprises non b´en´eficiaires pr´esentant des caract´eristiques socio´economiques « similaires », afin de contrˆoler du biais de s´election dans le recours `a ce dispositif. L’identification d’un effet causal avec une telle approche repose cependant sur le respect de l’hypoth`ese, forte, d’ind´ependance conditionnelle, qui n’est plus valide d`es lors qu’il existe une caract´eris-tique non observ´ee. Le mod`ele d’analyse de sensibilit´e propos´e par Rosenbaum (2010, 2007, 2002c) que nous impl´ementons ici consiste justement `a ´evaluer l’impact d’un relˆa-chement de cette hypoth`ese d’ind´ependance conditionnelle en consid´erant par exemple qu’apr`es appariement l’une des deux entreprises (pas n´ecessairement l’entreprise b´en´e-ficiaire) a encore deux fois plus de chances recourir au dispositif JEI. Plus pr´ecis´ement, l’approche mise en œuvre ici teste l’hypoth`ese de l’existence d’un effet sur l’emploi (ou le salaire) des all`egements sociaux et fiscaux dont b´en´eficient les JEI et quantifie l’ampleur du biais de s´election inobserv´ee qui conduirait `a disqualifier toute causa-lit´e dans la corr´elation mise en ´evidence sous l’hypoth`ese d’ind´ependance conditionnelle.

En supposant qu’apr`es appariement, l’une des deux entreprises pr´esentent toujours (au plus) deux fois plus de chance de recourir au dispositif qu’une entreprise similaire, nos r´esultats mettent en ´evidence qu’il existerait, pour une proportion potentiellement faible mais significative des entreprises b´en´eficiaires ´evalu´ees, un effet du recours au dispositif JEI sur l’emploi salari´e total et d´edi´e `a la R&D, qui ne s’accompagne pas d’un effet sur la r´emun´eration vers´ee aux salari´es.

∗Auteur correspondant, Insee, simon.quantin@insee.fr †Insee ‡Crest-Ensae

<!-- p. 2 -->
<!-- pied-page: 2 -->

# Table des mati`eres

<!-- sommaire -->
- 1 Introduction — p. 3
- 2 Le dispositif Jeune entreprise innovante et les aides `a l’innovation — p. 5
    - 2.1 Le dispositif Jeune entreprise innovante (JEI) . . . . . . . . . . . . . . . . . — p. 5
    - 2.2 Les autres aides `a la R&D et `a l’innovation en France . . . . . . . . . . . . — p. 6
- 3 Donn´ees utilis´ees — p. 7
- 4 Description des Jeunes Entreprises Innovantes — p. 8
    - 4.1 Montant des aides re¸cues et dur´ee de recours au dispositif . . . . . . . . . . — p. 8
    - 4.2 Cumul du Cr´edit Impˆot Recherche et des aides Bpifrance . . . . . . . . . . — p. 10
  - 4.3 Les jeunes entreprises innovantes en comparaison des autres entreprises cr´e´ees en France . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . — p. 11
- 5 Appariement sur caract´eristiques observ´ees — p. 17
    - 5.1 Entreprises JEI et groupe de contrˆole . . . . . . . . . . . . . . . . . . . . . . — p. 17
    - 5.2 Appariement optimal sur observables . . . . . . . . . . . . . . . . . . . . . . — p. 18
- 6 L’analyse de sensibilit´e sur donn´ees appari´ees — p. 22
    - 6.1 Notations . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . — p. 22
    - 6.2 Cas de l’hypoth`ese d’ind´ependance conditionnelle . . . . . . . . . . . . . . . — p. 23
    - 6.3 Mod`ele d’analyse de sensibilit´e . . . . . . . . . . . . . . . . . . . . . . . . . — p. 23
    - 6.4 Tester l’hypoth`ese d’un effet nul ou constant . . . . . . . . . . . . . . . . . — p. 24
    - 6.5 Estimation Hodges-Lehmann de l’effet et intervalle de confiance . . . . . . . — p. 25
- 7 R´esultats — p. 28
    - 7.1 Effet, `a diff´erents ˆages, de l’entr´ee dans le dispositif sur l’emploi salari´e ETP — p. 28
    - 7.2 Quelle grandeur de Γ retenir pour l’interpr´etation des estimations ? . . . . . — p. 30
    - 7.3 Effet sur l’emploi salari´e d´edi´e `a la R&D, le salaire horaire, la masse salariale et le nombre d’heures salari´ees . . . . . . . . . . . . . . . . . . . . . . . . . — p. 33
    - 7.4 L’importance d’un recours continu aux aides et du cumul avec le Cir et les aides Bpifrance . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . — p. 38
- 8 Robustesse des r´esultats — p. 40
    - 8.1 Un autre groupe de contrˆole : les entreprises b´en´eficiaires tardivement . . . — p. 41
    - 8.2 Effet attribuable au traitement . . . . . . . . . . . . . . . . . . . . . . . . . — p. 43
      - 8.2.1 Proportion d’entreprises Jei qui connaissent une hausse de leur emploi salari´e imputable au traitement . . . . . . . . . . . . . . . . . . . . . — p. 44
      - 8.2.2 Existence d’un effet diff´erenci´e du dispositif JEI sur l’emploi salari´e — p. 48
- 9 Conclusion — p. 52
<!-- /sommaire -->

<!-- p. 3 -->
<!-- pied-page: 3 -->

1 Introduction

Les entreprises nouvellement cr´e´ees sont souvent per¸cues comme des contributeurs majeurs `a la dynamique de la productivit´e et de l’emploi dans les ´economies d´evelopp´ees (Haltiwanger et al., 2013; Adelino et al., 2017). Aux ´Etats-Unis, la contribution des jeunes entreprises `a la cr´eation d’emplois provient d’une petite proportion d’entreprises qui sont innovantes et connaissent une forte croissance (Haltiwanger et al., 2017; Decker et al., 2014). En France, Bignon et Simon (2018) ont soulign´e le rˆole de ces entreprises en « forte croissance » dans la cr´eation d’emplois entre 2012 et 2015, et notamment des entreprises nouvelles dont le nombre d’effectifs a doubl´e sur cette p´eriode. De mˆeme, Brun et Chai (2012), dans leur ´etude sur la p´eriode 2002-2005, rappellent que les PME ind´ependantes « en forte croissance » qui ne repr´esentent que 7 % des PME sont `a l’origine de plus de la moiti´e des emplois nets g´en´er´es par les PME ind´ependantes. Ces PME particuli`erement dynamiques sont jeunes, souvent tourn´ees vers l’international, investissent fortement et sont pour beaucoup des entreprises innovantes.

Cependant, ces nouvelles PME connaissent aussi des difficult´es pour conduire des projets de recherche et d’innovation. Tout d’abord, les jeunes entreprises font face `a des contraintes financi`eres en raison de la nature plus risqu´ee de leurs projets de R&D (Hall et Lerner, 2010; Mancusi et Vezzulli, 2014), contrairement aux autres entreprises 1. En effet, la relation de long terme qui s’´etablit entre les entreprises matures et leur banque permet de diminuer les asym´etries d’information et facilite, relativement aux jeunes entreprises, le financement bancaire de leur projets d’innovation. Au-del`a des difficult´es de financement, de nombreuses barri`eres `a l’innovation impactent plus les jeunes entreprises (Blanchard et al., 2012; Pellegrino et Savona, 2017). Par exemple, elles connaissent plus de difficult´es de recrutement de personnel qualifi´e pour mener leurs projets de recherche. En effet, l’in-certitude li´ee `a leur d´eveloppement ´economique, leur faible visibilit´e r´eduit leur attractivit´e sur le march´e du travail. Pour pallier ce manque d’attractivit´e, elles se voient contraintes de proposer des salaires plus ´elev´es (Burton et al., 2016), d’autant plus que le transfert de connaissance par le recrutement d’expertises externes (chercheurs d´ej`a salari´es) est un facteur d´ecisif de la r´eussite d’un projet d’innovation et des gains de productivit´e d’une entreprise (Parrotta et Pozzoli, 2012; Song et al., 2003).

Afin de r´eduire leurs contraintes de financement et leur difficult´e `a recruter, le statut « Jeune entreprise innovante », cr´e´e en 2004, permet aux jeunes PME ind´ependantes dont les d´epenses de recherche et d’innovation sont suffisamment importantes de b´en´eficier d’all`egements fiscaux et surtout d’exon´erations de cotisations sociales patronales sur les emplois d´edi´es aux activit´es de recherche pendant leurs huit premi`eres d’existence. Ces aides peuvent ˆetre tout d’abord cumul´ees avec le Cr´edit impˆot recherche (Cir) et innovation (CII), dont les montants reposent sur le volume des d´epenses de recherche et d’innovation engag´ees. Une JEI peut aussi recourir aux aides `a l’innovation distribu´ees par Bpifrance ou b´en´eficier des avantages li´es `a l’appartenance `a un pˆole de comp´etitivit´e. En 2015, le dispositif JEI a b´en´efici´e `a 3 500 entreprises dont pr`es de 90 % exercent leur activit´e dans le secteur de l’information et la communication, ou dans les activit´es sp´ecialis´ees, scientifiques et techniques (Moutaabbid, 2016). Une large majorit´e (80 %) emploient moins de 10 salari´es, une taille nettement inf´erieure au seuil limite de 250 salari´es, dont la plupart sont affect´es `a la recherche et `a l’innovation. Leur recours aux all`egements fiscaux et sociaux est rapide - depuis la cr´eation du dispositif, 60 % des b´en´eficiaires ont moins de deux ans `a leur entr´ee dans le dispositif - et souvent cumul´e avec le Cir ou les aides Bpifrance.

\1. voir Kerr et Nanda (2015) pour une revue de litt´erature sur le financement de l’innovation avec une distinction entre entreprises matures et nouvellement cr´e´ees.

<!-- p. 4 -->
<!-- pied-page: 4 -->

Les effets du dispositif JEI, essentiellement sur l’emploi et les salaires, ont ´et´e question-n´es `a plusieurs reprises depuis sa mise en place en 2004. En se restreignant aux entreprises cr´e´ees avant l’entr´ee en vigueur du dispositif JEI dans le secteur des services aux entre-prises 2, Lelarge (2008), en s’appuyant sur une m´ethode de diff´erence de diff´erences apr`es appariement sur plusieurs grandeurs socio´economiques, met en ´evidence que b´en´eficier des aides JEI acrroˆıtrait la dynamique de l’emploi, la croissance du salaire par tˆete et ainsi celle de la masse salariale (hors cotisations sociales patronales). Ces conclusions seront en partie contredites dans sa th`ese, o`u sur un champ similaire mais en adoptant une approche ´econom´etrique diff´erente, Lelarge (2009) ne conclut plus `a un ´eventuel effet du dispositif `a tr`es court terme sur l’emploi. Ces deux travaux d’´evaluation s’accordent cependant sur un effet positif `a court terme sur le salaire moyen au sein des entreprises b´en´eficiaires sans augmentation du coˆut du travail pour l’entreprise. Hall´ep´ee et Houlou-Garcia (2012) s’int´eressent aussi aux effets sur la dynamique de l’emploi des entreprises b´en´eficiaires qui entrent dans le dispositif en 2004 ou en 2005, mais `a moyen terme. En s’appuyant sur une d´emarche m´ethodologique identique aux premiers travaux de Lelarge, ils concluent `a un effet important du dispositif JEI, apr`es cinq ans de recours, sur la masse salariale qui r´esulterait `a la fois d’une augmentation de l’emploi et des salaires.

L’´etude r´ecente de Gautier et Wolff(2019) qui ´evalue trois dispositifs d’aides `a l’inno-vation (Cir, aides Bpifrance et JEI) est, `a notre connaissance, la seule portant en partie sur les b´en´eficiaires cr´e´ees apr`es 2004 3. En s’appuyant sur l’h´et´erog´en´eit´e du recours aux diff´erentes aides, d’une ann´ee sur l’autre, elle confirme que les aides octroy´ees induiraient une augmentation importante des heures travaill´ees (et donc de l’emploi en ´equivalent temps-plein) mais n’auraient pas d’effet sur la croissance des salaires. Les auteurs soulignent qu’une interpr´etation causale de leurs r´esultats ne peut ˆetre r´ealis´ee que sur les entreprises b´en´eficiaires entre 2004 et 2006. La possible endog´en´eit´e du recours aux aides est en effet moindre lors de l’entr´ee en vigueur du dispositif, mˆeme si l’on peut souligner que des corr´elations aux conclusions similaires sont mises en ´evidence sur l’´echantillon complet 4. Au-del`a, parce qu’ils comparent les JEI entre elles, les auteurs rappellent aussi que l’effet estim´e est celui d’un recours diff´erenci´e dans le temps aux aides `a l’innovation, et qu’il conviendrait de compl´eter leur analyse en comparant des entreprises b´en´eficiaires `a des firmes qui ne recourront jamais aux all`egements fiscaux et sociaux octroy´es par le dispositif.

Notre ´etude se propose d’apporter une r´eponse `a ces diff´erentes remarques de Gautier et Wolff. Elle se concentre, elle aussi, sur les effets du dispositif JEI sur l’emploi et les salaires des entreprises b´en´eficiaires cr´e´ees apr`es 2004. Notre approche m´ethodologique s’appuie sur un appariement des JEI avec des entreprises non b´en´eficiaires de ces aides mais « simi-laires ». Il est usuel de critiquer les r´esultats obtenus avec cette approche ´econom´etrique en questionnant l’existence possible d’un biais de s´election persistant li´e `a une caract´eristique inobserv´ee qui empˆecherait une interpr´etation causale des corr´elations ´eventuellement mises en ´evidence. Pour r´epondre `a cette critique l´egitime, nous mettons en œuvre une analyse de sensibilit´e telle qu’explicit´ee par Rosenbaum (2010, 2007, 2002c). Ce mod`ele vise `a ´evaluer l’impact de l’existence d’une caract´eristique inobserv´ee, en consid´erant par exemple qu’apr`es appariement, l’entreprise b´en´eficiaire a encore deux fois plus de chances de recourir au dispositif JEI que l’entreprise similaire `a laquelle elle est appari´ee. Plus pr´ecis´ement, parce que la d´emarche repose sur le test d’hypoth`eses, elle cherche `a quantifier l’ampleur

\2. dans lequel exercent 80 % des JEI cr´e´ees avant 2004. 3. Les entreprises ´evalu´ees ont toutes b´en´efici´e au moins une fois du dispositif entre 2004 et 2012. 4. L’effet sur le salaire moyen dans l’entreprise observ´e sur l’´echantillon complet serait, d’apr`es les auteurs, dˆu `a un effet de composition : les exon´erations de cotisations sociales patronales permettraient d’accroˆıtre les heures travaill´ees des emplois qualifi´es plus rapidement que celles des autres postes, ce qui expliquerait la hausse du salaire moyen au sein de l’entreprise. En effet, ils ne mettent en ´evidence aucune corr´elation positive sur les salaires moyens de chaque cat´egorie.

<!-- p. 5 -->
<!-- pied-page: 5 -->

du biais de s´election inobserv´ee qu’il faudrait pour disqualifier toute causalit´e dans les corr´elations mise en ´evidence en supposant son absence.

Notre article est organis´e comme suit. Apr`es avoir pr´esent´e le dispositif « Jeune entreprise innovante », les autres aides `a l’innovation (Cir, aides Bpifrance), et les donn´ees utilis´ees, nous d´ecrivons les JEI cr´e´ees apr`es 2004. Puis nous d´etaillons l’appariement effectu´e et le mod`ele th´eorique d’analyse de sensibilit´e sur donn´ees appari´ees. Dans une derni`ere partie, nous pr´esentons les r´esultats obtenus en supposant dans un premier temps un effet identique pour toutes les entreprises b´en´eficiaires. Cette hypoth`ese forte nous permet d’illustrer dans un cadre simple l’interpr´etation des estimations du mod`ele d’analyse de sensibilit´e. Elle offre au-del`a l’avantage d’une communication simplifi´ee des effets du dispositif. Toutefois, dans un deuxi`eme temps, cette hypoth`ese n’est pas maintenue pour prendre en compte une possible h´et´erog´en´eit´e des effets. Pour cela nous recourrons `a la notion d’« effets attribuables au traitement » propos´ee par Rosenbaum (2001).

2 Le dispositif Jeune entreprise innovante et les aides `a l’in-novation

## 2.1 Le dispositif Jeune entreprise innovante (JEI)

Mis en place en 2004, le dispositif JEI vise `a soutenir les jeunes entreprises innovantes par des all`egements fiscaux et des exon´erations de cotisations sociales patronales, principa-lement pour les emplois affect´es `a des travaux de R&D et d’innovation. Les entreprises ´eligibles sont les nouvelles 5 PME 6 ind´ependantes, de moins de huit ans qui r´ealisent chaque ann´ee des d´epenses de recherche repr´esentant 15 % de leurs charges fiscales d´eductibles. Les entreprises doivent se d´eclarer dans les 9 premiers mois de leur activit´e aupr`es des services fiscaux dont elles d´ependent. En outre, celles-ci d´eclarent elles-mˆemes mensuellement leurs exon´erations. ˆEtre jeune entreprise innovante d´ecoule donc d’une d´emarche volontaire de l’entrepreneur.

Les JEI peuvent ensuite b´en´eficier d’exon´erations sociales patronales et d’all`egements fiscaux jusqu’au terme de la 7e ann´ee qui suit celle de leur cr´eation. Plus pr´ecis´ement, sont exon´er´es de cotisations les emplois d’ing´enieurs-chercheurs, de techniciens, de gestionnaires de projet de recherche et d´eveloppement, de juristes charg´es de la protection industrielle et des accords de technologie li´es au projet, les personnels charg´es des tests pr´e-concurrentiels et les mandataires sociaux. `A l’origine du dispositif, cette exon´eration ´etait applicable `a toute la r´emun´eration mais depuis 2011, seule la part de r´emun´eration vers´ee au salari´e inf´erieure `a 4,5 SMIC est exon´er´ee, dans la limite d’un montant maximum, applicable par ´etablissement et par ann´ee civile, ´egal `a cinq fois le plafond annuel de la S´ecurit´e sociale. Par ailleurs, on notera que sur la p´eriode 2011-2013, l’exon´eration applicable n’´etait pas `a taux plein, mais d´egressive entre la 4e et la 7e ann´ee (voir tableau 1 et les r´eformes successives pr´esent´ees en Annexe B).

Les all`egements fiscaux correspondent `a un all`egement d’impˆot sur les soci´et´es, et `a une exon´eration de contribution ´economique territoriale (CET) et de taxes fonci`eres. Ainsi, l’entreprise est exon´er´ee de CET et de taxe fonci`ere pendant les 7 ann´ees qui suivent sa cr´eation. Jusqu’en 2012, elle b´en´eficiait aussi d’all`egements d’impˆot sur les soci´et´es pour ses

\5. leur cr´eation ne peut r´esulter d’une concentration, restructuration, extension ou reprise d’activit´e. 6. Petites et moyennes entreprises, c’est-`a-dire des entreprises qui emploient moins de 250 personnes (nombre de salari´es moyens annuels) et ont un chiffre d’affaires inf´erieur `a 50 millions d’euros ou un total de bilan inf´erieur `a 43 millions d’euros.

<!-- p. 6 -->
<!-- pied-page: 6 -->

<!-- tableau id=p006-t096 pages=6 -->
Tableau 1 – All`egements fiscaux et exon´erations de cotisations sociales patronales du dispositif JEI

| 2004-2010 | 2011 | 2012-2013 2014-2017 |
| --- | --- | --- |
| E´xon´eration de cotisations sociales patronales |  |  |
| › 0 `a 3 ans 100% 4 ans 100% 5 ans 100% 6 ans 100% 7 ans 100% | 100% 75% 50% 30% 10% | 100% 100% 80% 100% 70% 100% 60% 100% 50% 100% |
| ›› Plafonnement - par emploi Aucun | 4,5 SMIC | 4,5 SMIC 4,5 SMIC |
| ›› - par ´etablissement Aucun | 3 fois plafond annuel de la S´ecurit´e Sociale | 5 fois plafond annuel de la S´ecurit´e Sociale |
| All`egement d’impˆot sur les b´en´efices |  |  |
| › 1er exercice b´en´eficiaire 100% 2e exercice b´en´eficiaire 100% 3e exercice b´en´eficiaire 100% 4e exercice b´en´eficiaire 50% 5e exercice b´en´eficiaire 50% | 100% 100% 100% 50% 50% | 100% 100% 50% 50% |
<!-- /tableau -->

Source :

5 premiers exercices b´en´eficiaires 7 (voir tableau 1). Depuis 2012, seuls les deux premiers exercices comptables (ou b´en´eficiaires 8) sont concern´es : l’exon´eration est totale pour le premier et de 50 % pour la p´eriode ou l’exercice suivant.

## 2.2 Les autres aides `a la R&D et `a l’innovation en France

Les aides du dispositif JEI sont cumulables avec le cr´edit d’impˆot recherche et les aides de Bpifrance. Nous pr´esentons donc ici ces deux dispositifs.

Le cr´edit d’impˆot recherche (et son extension, le cr´edit d’impˆot innovation) Le cr´edit d’impˆot recherche est le principal instrument de soutien `a la recherche et au d´eveloppement en France, repr´esentant environ 60% des aides publiques `a la RDI pour atteindre 6,3 milliards d’euros de d´epenses fiscales en 2017. Toutes les entreprises fran¸caises effectuant de la R&D sont ´eligibles au CIR. Elles peuvent b´en´eficier d’un cr´edit d’impˆot correspondant `a 30 % des d´epenses de recherche engag´ees 9. On notera d’ailleurs que les d´epenses de recherche mentionn´ees dans les conditions d’´eligibilit´e au statut de JEI sont les d´epenses de recherche 10 ´eligibles pour le Cir.

`A la cr´eation du dispositif JEI en 2004, le Cir consistait d’une part en un cr´edit d’impˆot de 45 % des d´epenses incr´ementales de recherche et d’autre part en un cr´edit d’impˆot de 5 % du volume des d´epenses ´eligibles de recherche. Ces taux ont ´evolu´e sur la p´eriode 2004 `a 2008. En 2008, le dispositif est mont´e en charge. La partie incr´ementale a disparu de l’assiette du dispositif et l’assiette du cr´edit d’impˆot repose d´esormais uniquement sur le volume de d´epenses engag´ees. Le tableau A.1 pr´esent´e en annexe rappelle les diff´erentes

\7. au cours de ses 7 premi`eres ann´ees d’activit´e. 8. selon que l’entreprise est soumise `a l’impˆot sur le revenu ou sur les soci´et´es 9. jusqu’`a 100 millions d’euros d’assiette de d´epense 10. dont la nature est pr´esent´ee en Annexe A.

<!-- p. 7 -->
<!-- pied-page: 7 -->

modalit´es de calcul du Cir sur la p´eriode de l’´etude 2004-2017.

Encadr´e : Un exemple de cumul des aides CIR et JEI sur le coˆut d’un emploi R&D

Pour un salaire brut d’un employ´e affect´e `a une mission de recherche de 50 000 euros, une jeune entreprise innovante est exon´er´ee des cotisations patronales d’assurances sociales et d’allocations familiales pour un montant d’environ 13 700 euros a. Le montant de cr´edit d’impˆot per¸cu pour ce salari´e est de 30 % du salaire brut charg´e (ici autour de 58 700 euros du fait des exon´erations JEI) augment´e d’un coˆut d’environnement li´e aux d´epenses de fonctionnement pour cet emploi ´equivalent `a 50 % du salaire brut charg´e. Ainsi l’entreprise per¸coit environ 26 500 euros au titre du Cir. Si les d´epenses de recherche ´eligibles au Cir effectu´ees par les JEI sont principalement des d´epenses de personnel, alors les montants de cr´edits d’impˆot li´es au Cir ´equivalent au double du montant des exon´erations au titre de JEI.

a. A titre indicatif et sans exhaustivit´e, l’employeur reste redevable des cotisations salariales de s´ecurit´e sociales, des contributions CSG, CRDS, de la contribution de solidarit´e pour l’autonomie, de l’adh´esion `a un service de m´edecine du travail, si l’employ´e est un cadre de la pr´evoyance pour les cadres, pour la retraite des contributions d’´equilibre technique et des contributions d’´equilibre g´en´eral, ainsi que de la retraite compl´ementaire, des cotisations patronales d’assurances chˆomage, des cotisations accidents du travail-maladies professionnelles, de la contribution au fond national d’aide au logement, de la contribution au dialogue social, de la taxe d’apprentissage et de formation professionnelle.

Par ailleurs, le cr´edit impˆot innovation (CII), instaur´e en 2013, est une extension du Cir qui vise `a favoriser l’innovation chez les PME. Le CII a pour assiette des d´epenses d’innovation dont la d´efinition est sensiblement diff´erente des d´epenses de recherche ´eligibles pour le Cir. Elles incluent notamment les d´epenses li´ees aux op´erations de conception de prototypes ou aux installations pilotes de nouveaux produits. Ce cr´edit d’impˆot s’´el`eve `a 20 % des d´epenses d’innovation dans la limite de 400 000 euros. En 2014, le CII correspond `a un montant total de d´epenses fiscales de 120 millions d’euros (Bunel et Hadjibeyli, 2019).

### Les aides `a l’innovation distribu´ees par Bpifrance

Les JEI peuvent aussi solliciter les aides `a l’innovation de Bpifrance. En effet, ces aides ciblent les PME et ETI 11 qui conduisent des activit´es de R&D et d’innovation. Plus pr´ecis´ement, les JEI peuvent ˆetre b´en´eficiaires de cinq dispositifs : les aides individuelles, les bourses French Tech, le concours mondial d’innovation, le concours i-lab et le FSN-SAR. Les aides individuelles constituent le dispositif le plus ancien mis en place par Bpifrance et les institutions l’ayant pr´ec´ed´e (Os´eo, Anvar) pour soutenir l’innovation mais aussi le plus important en termes de montants engag´es et de nombre de b´en´eficiaires, avec respectivement 400 millions d’euros d’engagements et 2 600 b´en´eficiaires annuels en moyenne sur les 10 derni`eres ann´ees. Plus pr´ecis´ement, ces aides visent des projets ayant pour objectif le d´eve-loppement de produits, proc´ed´es ou services innovants pr´esentant des perspectives concr`etes d’industrialisation et de commercialisation. Les quatre autres dispositifs repr´esentent quant `a eux pr`es de 250 millions d’euros par an 12.

3 Donn´ees utilis´ees

Pour chaque entreprise b´en´eficiaire du dispositif JEI, nous disposons tout d’abord des montants annuels totaux d’exon´erations de cotisations sociales patronales obtenus entre

\11. entreprises de taille interm´ediaire, c’est-`a-dire des entreprises n’´etant pas des PME et qui emploient moins de 5 000 salari´es et ont un chiffre d’affaires annuel n’exc´edant pas 1,5 milliard d’euros et un total du bilan n’exc´edant pas 2 milliards d’euros.

\12. Au total, 3600 entreprises par an touchent au moins une des aides `a l’innovation Bpifrance mentionn´ees ci-dessus.

<!-- p. 8 -->
<!-- pied-page: 8 -->

2004 (date d’entr´ee en vigueur de la mesure) et 2016 13. Cependant, comme nous l’avons soulign´e, plusieurs dispositifs d’aides `a la RDI peuvent ˆetre cumul´es par les entreprises qu’elles soient ou non JEI. L’exhaustivit´e des montants annuels au titre du CIR, re¸cus par chaque entreprise entre 2000 et 2016 (auxquels s’ajoutent ceux vers´es au titre du cr´edit d’impˆot innovation `a partir de 2013), nous est fournie par la base MVC-CIR 14. Pour chaque entreprise, nous disposons ´egalement du montant des aides vers´ees, entre 2000 et 2016, par Bpifrance. Ainsi, pour toutes les entreprises, les montants annuels d’aide `a l’innovation de ces diff´erents dispositifs nous sont connus.

Au-del`a de la date de cr´eation et du secteur d’activit´e, les r´esultats comptables annuels de chaque entreprise (chiffre d’affaires, total du bilan, valeur ajout´ee, etc.) issus des liasses fiscales 15 appari´ees avec les enquˆetes des Liaisons financi`eres entre soci´et´es (Lifi) nous per-mettent d’identifier chaque ann´ee les jeunes PME ind´ependantes et de connaˆıtre l’´evolution de leur activit´e ´economique au regard de plusieurs agr´egats comptables.

Enfin, ces donn´ees sont enrichies avec les informations issues des D´eclarations annuelles de donn´ees sociales (DADS) qui recensent notamment pour chaque entreprise, l’emploi en ´equivalent temps plein et la r´emun´eration salariale brute totale. Ces bases de donn´ees administratives pr´ecisent ´egalement la cat´egorie socioprofessionnelle de chaque poste occup´e. Nous distinguons ainsi pour chaque entreprise la part de l’emploi en ´equivalent temps-plein occup´e par les ing´enieurs et cadres techniques d’entreprises, les techniciens (sauf techniciens du tertiaire) et les professeurs 16 (ou profession scientifique) dans l’emploi total. Cette mesure vise, en effet, `a quantifier, autant que faire se peut, les emplois ´eligibles `a l’exon´eration des cotisations sociales patronales, que nous d´esignerons par la suite comme « emploi d´edi´e `a la R&D ».

4 Description des Jeunes Entreprises Innovantes

## 4.1 Montant des aides re¸cues et dur´ee de recours au dispositif

Entre 2004 et 2015, 8 868 entreprises ont b´en´efici´e au moins une fois du dispositif JEI pour un montant total d’exon´erations de cotisations sociales patronales de 1 505 Me. Leur nombre est en augmentation continue depuis la cr´eation du dispositif, passant de 1 130 JEI en 2004 `a 3 487 en 2015 (cf. graphique 1). La d´egressivit´e des all`egements de cotisations sociales patronales a r´eduit le coˆut du dispositif entre 2011 et 2013 (cf. section 2.1), le retour `a une exon´eration totale en 2014 engendrant une hausse des montants annuels d’exon´erations JEI.

\13. Les montants correspondant aux all`egements fiscaux dont b´en´eficie chaque entreprise ne nous sont pas connus. Ainsi, les JEI identifi´ees dans cette ´etude ne correspondent qu’`a celles qui recourent (avec ou sans exon´erations fiscales) aux exon´erations de cotisations sociales patronales. On notera cependant que les exon´erations fiscales ne repr´esentent que 10 % des montants totaux touch´es par les entreprises b´en´eficiaires entre 2004 et 2015. En effet, sur cette p´eriode, les exon´erations de cotisations sociales patronales accord´ees aux JEI atteignent 1 355 Me d’exon´erations de cotisations sociales patronales, les exon´erations fiscales 150 Me (Moutaabbid, 2016). Au-del`a, le b´en´efice d’une exon´eration fiscale suppose un exercice b´en´eficiaire. Il nous apparaˆıt donc raisonnable de penser que le nombre d’entreprises nouvellement cr´e´ees pouvant en b´en´eficier sans avoir recours de mani`ere concomitante aux exon´erations de cotisations sociales patronales est r´eduit.

\14. Constitu´ee par la Direction G´en´erale des Finances Publiques. 15. Les fichiers Fare de l’Insee utilis´es ici rassemblent l’ensemble des d´eclarations fiscales des entreprises soumises `a l’impˆot sur les soci´et´es (bilan, compte de r´esultat, immobilisations, etc.).

\16. afin d’int´egrer les emplois d´edi´es `a la recherche dans les Jeunes Entreprises Universitaires qui b´en´eficient aussi des aides du dispositif JEI. Les Jeunes Entreprises Universitaires sont, comme les JEI, des jeunes PME ind´ependantes, mais dont les dirigeants sont des ´etudiants ou des personnes ayant des activit´es d’enseignement ou de recherche, et dont l’activit´e principale vise la valorisation de travaux de recherche men´es au sein d’un ´etablissement d’enseignement sup´erieur.

<!-- p. 9 -->
<!-- pied-page: 9 -->

Graphique 1 – Mont´ee en charge du dispositif JEI

1000 1500 2000 2500 3000 3500 Nombre de JEI

3487

60 80 100 120 140 160 Exonérations en millions d'euros

3334

3148

2870 2993

2691

2402

2142

1954

1746

1543

1130

2004

2005

2006

2007

2008

2009

2010

2011

2012

2013

2014

2015

Nombre de JEI Exonérations

Notes : En 2009, les exon´erations de cotisation sociales patronales associ´ees au 2 402 JEI repr´esentaient environ 120 millions d’euros. Source : Acoss Champ : Entreprises b´en´eficiaires du dispositif JEI.

<!-- tableau id=p009-t364 pages=9 -->
Tableau 2 – Dur´ee de recours au dispositif JEI (en %)

| Aˆge `a l’entr´ee | Moins de 5 ans | Aˆge `a la sortie du dispositif › Au moins 5 ans dont ˆage limite | Ensemble |
| --- | --- | --- | --- |
| Moins de deux ans | 17,8 | 34,2 25,0 | 52,0 |
| dont `a la cr´eation | 9,3 | 15,1 10,6 | 24,4 |
| Entre 2 et 5 ans | 7,5 | 35,5 25,8 | 43,1 |
| Apr`es 5 ans |  | 5,0 4,2 | 4,9 |
| Ensemble | 25,3 | 74,7 55,1 | 100 |
<!-- /tableau -->

Lecture : 17,6 % des entreprises b´en´eficient pour la premi`ere fois d’exon´erations de cotisations sociales l’ann´ee (civile) de leur cr´eation ou l’ann´ee suivante et pour la derni`ere fois avant leur 5e ann´ee d’activit´e.

Source : Acoss Champ : Entreprises JEI cr´e´ees entre 2004 et 2008.

Les JEI exercent principalement leur activit´e dans le secteur des services : 41 % d’entre elles sont dans le secteur de la programmation informatique, 34 % dans le secteur de la recherche et du d´eveloppement, et 11 % appartiennent au secteur des services aux entreprises. Une faible proportion des JEI, environ 5%, appartient au secteur manufacturier.

De plus, les jeunes entreprises innovantes ont recours tr`es tˆot au dispositif JEI ; 60 % ont d´ej`a b´en´efici´e d’exon´erations de cotisations sociales patronales au cours de leur premi`ere ann´ee d’activit´e. Si l’on se restreint aux entreprises cr´e´ees entre 2004 et 2008 17, 52 % b´en´eficient d’exon´erations de cotisations sociales patronales l’ann´ee de leur cr´eation ou l’ann´ee suivante (cf. tableau 2), et 95 % auront recours au dispositif JEI avant leur 5e ann´ee. Par ailleurs, quel que soit leur ˆage `a l’entr´ee du dispositif, plus de la moiti´e l’utiliseront jusqu’`a l’ˆage maximum l´egal, et 75 % n’en sortiront pas avant d’avoir atteint leur 5e ann´ee.

D’autres explications qu’un recours tardif impactent cependant le nombre d’ann´ees de b´en´efices d’exon´erations de cotisations. Une entreprise peut en effet cesser son activit´e avant

\17. c’est-`a-dire pour les entreprises b´en´eficiaires pour lesquelles nous disposons d’un suivi sur les sept ann´ees suivant leur cr´eation.

<!-- p. 10 -->
<!-- pied-page: 10 -->

<!-- tableau id=p010-t082 pages=10 -->
Tableau 3 – R´epartition des motifs de sortie du dispositif JEI (en %)

| Motifs de sortie | Sorties pr´ecoces | Sorties ˆage limite | Toutes sorties |
| --- | --- | --- | --- |
| Cessation d’activit´e1 | 9,9 | 1,3 | 11.17 |
| Rachat1 | 5,6 | 7,6 | 13,15 |
| Limite d’ˆage atteinte |  | 46,2 | 46,2 |
| Sans motif connu | 29,4 |  | 29,4 |
| Ensemble | 44,9 | 55,1 | 100 |
<!-- /tableau -->

1 la mˆeme ann´ee ou l’ann´ee qui suit. Lecture : 55,1 % des JEI cr´e´ees entre 2004 et 2008 ne cesseront de b´en´eficier d’exon´erations de cotisations sociales que lorsqu’elles auront atteint la limite d’ˆage, 7,6 % ´etant rachet´ees `a ce moment-l`a ou l’ann´ee suivante. `A l’inverse, 5,6 % des JEI seront rachet´ees avant leur 7e ann´ee et quitteront donc pr´ecocement le dispositif. Pour 29,4 % des JEI, le motif de sortie du dispositif avant la 7e ann´ee ne nous est pas connu.

Source : Acoss, Insee (fichiers Lifi, Sirene, Fare) Champ : Entreprises JEI cr´e´ees entre 2004 et 2008.

sa 8e ann´ee. Elle peut aussi ne plus ˆetre ´eligible par exemple apr`es avoir ´et´e rachet´ee, ou parce qu’elle n’emploie plus assez de salari´es pouvant b´en´eficier des exon´erations. Le tableau 3 documente les causes de sortie du dispositif JEI pour les entreprises cr´e´ees entre 2004 et 2008. Ainsi, parmi les b´en´eficiaires qui utiliseront le dispositif jusqu’`a l’ˆage limite, 8 % sont rachet´ees au moment de leur sortie du dispositif. `A l’inverse, 6 % des JEI seront rachet´ees avant d’avoir atteint l’ˆage l´egal. De mˆeme, 10 % des entreprises cesseront leur activit´e avant d’avoir atteint leur 7e ann´ee et sortiront donc pr´ecocement du dispositif. Enfin, pr`es de 30 % des b´en´eficiaires sortent du dispositif sans motif identifi´e, et donc en particulier pos-siblement en cas de non-respect du seuil minimal de d´epenses de recherche pour ˆetre ´eligible.

## 4.2 Cumul du Cr´edit Impˆot Recherche et des aides Bpifrance

La plupart des JEI ont recours fr´equemment au Cir et/ou aux aides Bpifrance au cours de leurs 7 premi`eres ann´ees d’activit´e. Ainsi, 59 % des JEI cr´e´ees `a partir de 2004 ont utilis´e les deux autres dispositifs au moins une fois et seules 10 % n’ont eu recours qu’aux aides JEI (cf. tableau 4). Les b´en´eficiaires qui cumulent les trois dispositifs per¸coivent en moyenne par an un montant d’exon´erations de cotisations sociales patronales au titre du dispositif JEI nettement sup´erieur aux autres b´en´eficiaires, les d´epenses de recherche engag´ees ´eligibles au CIR et aux exon´erations JEI y sont donc en moyenne plus ´elev´ees.

<!-- tableau id=p010-t602 pages=10 -->
Tableau 4 – Recours aux aides RDI et exon´erations de cotisations sociales au titre du dispositif JEI

|  | Recours ( %) | Montant de l’exon´eration (en ke) › Moyenne | Montant de l’exon´eration (en ke) › M´ediane | Montant de l’exon´eration (en ke) › P25 P75 |
| --- | --- | --- | --- | --- |
| JEI | 9,6 | 12,5 | 6,3 | 2,9 13,7 |
| JEI+Cir | 25,8 | 30,8 | 18,2 | 9,0 36,8 |
| JEI+Bpi | 5,5 | 16,5 | 10,0 | 5,4 19,5 |
| JEI+Cir+Bpi | 59,0 | 40,6 | 29,1 | 15,9 51,7 |
| Ensemble | 100 | 34,0 | 22,1 | 10,4 43,6 |
<!-- /tableau -->

Note : Distribution du montant annuel moyen d’exon´erations de cotisations sociales au titre du dispositif JEI.

Source : MESRI, Acoss, Bpifrance Champ : Entreprises JEI cr´e´ees `a partir de 2004.

<!-- p. 11 -->
<!-- pied-page: 11 -->

## 4.3 Les jeunes entreprises innovantes en comparaison des autres entre-prises cr´e´ees en France

Les entreprises cr´e´ees qui b´en´eficient des aides JEI ont une activit´e de recherche, de d´eveloppement et d’innovation importante au cours de leurs premi`eres ann´ees d’activit´e. Elles se rapprochent en cela des autres entreprises cr´e´ees qui solliciteront les aides Bpi-france ou qui b´en´eficieront du Cir, sans toutefois recourir au dispositif JEI. Mais, comme nous l’avons mentionn´e, ˆetre JEI est `a l’initiative de l’entrepreneur et ce choix pourrait donc ˆetre li´e par exemple aux motivations du porteur de projet, au mode de financement, etc.

Les enquˆetes du Syst`eme d’information sur les nouvelles entreprises 18 (SINE) visent explicitement `a documenter les motivations et objectifs de l’entrepreneur, les difficult´es rencontr´ees `a la cr´eation de l’entreprise, etc. Leur exploitation vise `a comparer les futures JEI (enquˆet´ees) `a des PME ind´ependantes, cr´e´ees dans les mˆemes secteurs d’activit´e que les futures b´en´eficiaires, en distinguant parmi les non JEI celles qui seront de futures b´en´eficiaires des aides Bpifrance ou du Cir. Si seules 4 % des JEI font effectivement l’objet d’une enquˆete, cette analyse reste malgr´e tout riche en enseignements.

### Caract´eristiques du cr´eateur d’entreprise

Les cr´eateurs de Jeunes entreprises innovantes, essentiellement des hommes de nationalit´e fran¸caise, souvent jeunes, sont plus diplˆom´es que les autres cr´eateurs d’entreprises, qu’ils recourent ou non aux aides `a l’innovation (cf. tableau 5). Par exemple, 69 % des cr´eateurs de JEI ont obtenu un doctorat, un diplˆome d’ing´enieur ou d’une grande ´ecole, contre 45 % des cr´eateurs d’entreprises sollicitant le Cir ou les aides Bpifrance et seulement 35 % des cr´eateurs d’entreprises dans les mˆemes secteurs qui ne solliciteront aucune aide `a l’innovation.

Ce sont donc plus fr´equemment d’anciens cadres ou profession intellectuelle sup´erieure. `A l’inverse il s’agit moins souvent d’anciens ind´ependants ou de chefs d’entreprise que les entrepreneurs qui b´en´eficieront d’aides `a la RDI autres que les JEI (21 % contre 3 5 %). Les fondateurs de JEI cr´eent donc plus souvent leur entreprise pour la premi`ere fois (62 % contre 56 %).

Comme attendu, la majorit´e des cr´eateurs de JEI (66 %) d´eclarent avoir cr´e´e leur entreprise parce qu’ils avaient une id´ee nouvelle de produit ou de march´e (cf. tableau 6), alors qu’ils ne sont que 47 % parmi les cr´eateurs d’entreprises qui solliciteront le Cir ou les aides Bpifrance et seulement 22 % pour les entreprises nouvelles qui ne b´en´eficieront pas d’aides `a l’innovation. Le goˆut d’entreprendre (66 %) est aussi plus souvent ´evoqu´e que le souhait d’ˆetre ind´ependant (46 %). D`es lors, l’objectif principal des cr´eateurs de JEI - tout comme celui des b´en´eficiaires du Cir ou des aides Bpifrance - est de d´evelopper fortement leur entreprise plutˆot qu’assurer leur propre emploi (83 %), contrairement aux entrepreneurs des mˆemes secteurs qui ne b´en´eficieront pas d’aides RDI.

### Difficult´es rencontr´ees par les JEI `a leur cr´eation

Avoir une activit´e de recherche et d’innovation semble poser aux futurs b´en´eficiaires d’aides RDI (JEI, Cir ou aides Bpifrance) plusieurs probl`emes au d´emarrage de leur acti-vit´e 19. Ainsi, 41 % des JEI et 28 % des futurs b´en´eficiaires du Cir ou des aides Bpifrance ont pein´e `a obtenir le financement de leur activit´e, contre 19 % des autres entrepreneurs. Cela

\18. Cette enquˆete, conduite par l’INSEE, a lieu tous les quatre ans et interroge 25 % des entreprises cr´e´ees en France l’ann´ee consid´er´ee. Elle suit les entreprises enquˆet´ees les 5 premi`eres ann´ees de leur d´eveloppement et comporte de nombreuses informations sur le cr´eateur de l’entreprise.

\19. Seulement 13% des JEI d´eclarent n’avoir rencontr´e aucune difficult´e particuli`ere `a la cr´eation, contre 18% des b´en´eficiaires d’autres aides `a la RDI, et 24% des non b´en´eficiaires d’aides `a la RDI.

<!-- p. 12 -->
<!-- pied-page: 12 -->

<!-- tableau id=p012-t221 pages=12 -->
Tableau 5 – Caract´eristiques sociod´emographiques des cr´eateurs d’entreprise (en %)

|  | JEI | Non JEI B´en´eficiaires RDI | Secteurs |
| --- | --- | --- | --- |
| Aˆge |  |  |  |
| › Moins de 35 ans | 35 | 32 | 28 |
| › Entre 35 et 44 ans | 35 | 32 | 32 |
| › 45 ans ou plus | 35 | 36 | 40 |
| › Sexe (homme) | 86 | 85 | 80 |
| › Nationalit´e franc¸aise | 97 | 95 | 94 |
| Situation imm´ediatement avant la cr´eation |  |  |  |
| › Ind´ependant ou `a son compte | 10 | 16 | 10 |
| › Chef d’entreprise salari´e, PDG ou g´erant minoritaire de | 11 | 19 | 10 |
| › SARL Cadre ou profession intellectuelle sup´erieure | 27 | 19 | 23 |
| › Autre profession | 7 | 11 | 13 |
| › Chˆomeur depuis moins d’un an | 21 | 17 | 21 |
| › Chˆomeur depuis plus d’un an | 13 | 10 | 14 |
| › Sans activit´e professionnelle (retrait´e, ´etudiant, etc.) | 11 | 8 | 9 |
| Diplˆome le plus ´elev´e obtenu |  |  |  |
| › Diplˆome d’ing´enieur ou d’une grande ´ecole | 37 | 24 | 17 |
| › Diplˆome universitaire de 3e cycle | 32 | 19 | 18 |
| › Autre diplˆome | 31 | 57 | 65 |
| › Premi`ere cr´eation d’entreprise | 62 | 56 | 68 |
| › Existence de chefs d’entreprises dans l’entourage | 73 | 77 | 71 |
| › Nombre d’entreprises | 311 | 809 | 9 992 |
<!-- /tableau -->

Lecture : 85 % des entreprises cr´e´ees en France qui ne sont pas des JEI mais qui percevront une aide `a la RDI (CIR et/ou aides Bpifrance) sont cr´e´ees par des hommes. Parmi les entreprises cr´e´ees dans les mˆemes secteurs d’activit´e que les JEI et qui ne b´en´eficieront d’aucune aide RDI, ils sont 80 %.

Source : Acoss, MESRI, Bpifrance, Enquˆetes Sine Champ : Entreprises cr´e´ees en 2002, 2006, 2010 et 2014 de l’enquˆete Sine, b´en´eficiaires d’aides `a l’innovation ou appartenant aux secteurs des JEI.

<!-- p. 13 -->
<!-- pied-page: 13 -->

<!-- tableau id=p013-t248 pages=13 -->
Tableau 6 – Motivations et objectif (en %)

|  | JEI Non JEI B´en´eficiaires RDI | Secteurs |
| --- | --- | --- |
| Principales motivations ´evoqu´ees pour cr´eer son entreprise |  |  |
| Id´ee nouvelle de produit ou de march´e | 66 47 | 22 |
| Gouˆt d’entreprendre | 66 60 | 47 |
| Eˆtre ind´ependant | 46 44 | 57 |
| Opportunit´e de cr´eation | 21 26 | 21 |
| Exemples r´eussis de cr´eation dans l’entourage | 6 8 | 8 |
| Sans emploi, choix de cr´eer | 12 14 | 21 |
| Sans emploi, contraint de cr´eer | 2 2 | 5 |
| Seule possibilit´e pour exercer sa profession | 3 4 | 7 |
| Objectifs du porteur de projet |  |  |
| Envisage d’ˆetre `a son compte de fa¸con durable (plus de 5 ans) | 91 92 | 82 |
| Objectif principal : Plutˆot d´evelopper fortement son entreprise (emploi et in-vestissement) | 83 71 | 33 |
| Plutˆot assurer son emploi | 17 29 | 67 |
| Nombre d’entreprises | 311 809 | 9 992 |
<!-- /tableau -->

Lecture : 47 % des cr´eateurs d’ entreprises dans les secteurs repr´esentatifs des JEI d´eclarent avoir cr´e´e leur entreprise par goˆut d’entreprendre. Ils sont 60% si l’on consid`ere les cr´eateurs d’entreprises qui ne recourront pas au dispositif JEI, mais b´en´eficieront d’aides RDI et 66 % parmi les b´en´eficiaires du dispositif JEI.

Source : Acoss, MESRI, Bpifrance, Enquˆetes Sine Champ : Entreprises cr´e´ees en 2002, 2006, 2010 et 2014 de l’enquˆete Sine, b´en´eficiaires d’aides `a l’innovation ou appartenant aux secteurs des JEI.

<!-- p. 14 -->
<!-- pied-page: 14 -->

peut ˆetre dˆu aux besoins de financement souvent importants des entreprises b´en´eficiaires d’aides `a l’innovation. En effet, 32 % des JEI n´ecessitent plus de 80 000 e pour d´emarrer leur activit´e. C’est le cas pour 26 % des b´en´eficiaires d’autres aides `a l’innovation, `a la recherche et au d´eveloppement mais de seulement 4 % des autres cr´eateurs d’entreprises. Par ailleurs, 22 % des fondateurs de JEI et 16 % des cr´eateurs d’entreprises b´en´eficiaires d’autres aides RDI d´eclarent avoir eu des difficult´es `a embaucher du personnel qualifi´e contre 9 % des entrepreneurs des mˆemes secteurs (cf. tableau 7).

<!-- tableau id=p014-t200 pages=14 -->
Tableau 7 – Difficult´es rencontr´ees et financement `a leur cr´eation (en %)

|  | JEI | Non JEI B´en´eficiaires RDI | Secteurs |
| --- | --- | --- | --- |
| Principales difficult´es rencontr´ees `a la cr´eation1 |  |  |  |
| Embaucher du personnel qualifi´e | 22 | 16 | 9 |
| Obtenir un financement | 41 | 28 | 19 |
| Obtenir l’autorisation d’un d´ecouvert bancaire | 20 | 19 | 7 |
| Aucune difficult´e particuli`ere | 13 | 18 | 24 |
| Moyens financiers n´ecessaire pour d´emarrer |  |  |  |
| Moins de 2 000 e | 6 | 6 | 29 |
| De 2 000 e `a moins de 4 000 e | 4 | 6 | 17 |
| De 4 000 e `a moins de 40 000 e | 40 | 48 | 46 |
| De 40 000 e `a moins de 80 000 e | 18 | 14 | 4 |
| Plus de 80 000 e | 32 | 26 | 4 |
| Nombre d’entreprises | 311 | 809 | 9 992 |
| dont cohorte 2006, 2010 ou 2014 | 265 | 601 | 8 346 |
<!-- /tableau -->

1 Uniquement pour les cohortes 2006, 2010 et 2014 Lecture : 22 % des JEI d´eclarent avoir rencontr´e des difficult´es `a embaucher du personnel qualifi´e `a leur cr´eation. C’est aussi le cas pour 16 % des entreprises cr´e´ees en France qui ne sont pas des JEI mais qui percevront une aide `a la RDI, et de 9 % des nouvelles entreprises cr´e´ees dans les mˆemes secteurs que les JEI mais qui ne b´en´eficieront d’aucune `a la RDI.

Source : MESRI, Bpifrance, Enquˆetes Sine Champ : Entreprises cr´e´ees en 2002, 2006, 2010 et 2014 b´en´eficiaires d’aides `a l’innovation ou appartenant aux secteurs des JEI.

Toutefois, les entreprises b´en´eficiaires d’aides `a la RDI ont plus fr´equemment un emploi non nul (hors chef d’entreprise salari´e), que les autres entreprises (28 % des JEI, 29 % des b´en´eficiaires d’autres aides `a la RDI, contre 10 % pour les autres entreprises cr´e´ees, voir tableau 8).

Les futurs b´en´eficiaires du dispositif JEI, du Cir ou des aides Bpifrance, ont aussi un nombre de dirigeants plus important `a la cr´eation que les entreprises de secteurs similaires non b´en´eficiaires de ces aides. En effet, quand 33 % des JEI et 29 % des b´en´eficiaires d’autres aides `a la RDI ont plus d’un chef d’entreprise ou associ´e, elles ne sont que 9 % chez les non b´en´eficiaires d’aides `a l’innovation.

<!-- p. 15 -->
<!-- pied-page: 15 -->

<!-- tableau id=p015-t082 pages=15 -->
Tableau 8 – L’emploi des entreprises `a leur cr´eation (en %)

|  | JEI | Non JEI B´en´eficiaires RDI | Secteurs |
| --- | --- | --- | --- |
| Nombre de chef(s) d’entreprise ou associ´e(s) |  |  |  |
| › Un seul | 67 | 71 | 91 |
| › Deux | 25 | 20 | 7 |
| › Plus de deux | 8 | 9 | 2 |
| › Salari´es1 en CDI ou CDD Sans emploi | 72 | 71 | 90 |
| › Un seul emploi | 16 | 12 | 6 |
| › Plus d’un emploi salari´e | 12 | 17 | 4 |
| › Nombre d’entreprises | 311 | 809 | 9 992 |
<!-- /tableau -->

1 Hors chef d’entreprise salari´e. Lecture : 67% des JEI n’ont qu’un seul chef d’entreprise. C’est le cas pour 91 % de entreprises nouvellement cr´e´ees dans les secteurs repr´esentatifs des JEI qui ne b´en´eficieront d’aucune aide `a la RDI.

Source : Acoss,MESRI, Bpifrance, Enquˆetes Sine Champ : Entreprises cr´e´ees en 2002, 2006, 2010 et 2014 de l’enquˆete Sine, b´en´eficiaires d’aides `a l’innovation ou appartenant aux secteurs des JEI.

L’enquˆete Sine interroge aussi les entrepreneurs sur leurs r´ealisations, leur client`ele, etc. `a l’issue de leur premi`ere ann´ee d’activit´e. Les entreprises JEI d´eclarent ainsi plus fr´equem-ment avoir d´ej`a r´ealis´e une innovation de produits ou de services que les b´en´eficiaires d’autres aides `a la RDI, et les non b´en´eficiaires d’aides. Ainsi, 40 % des JEI d´eclarent une innovation dans ce domaine au cours de la premi`ere ann´ee, contre 34 % des b´en´eficiaires d’autres aides `a la RDI et seulement 23 % des autres entreprises cr´e´ees dans les mˆemes secteurs mais non aid´ees (cf. tableau 9). `A premi`ere vue, la structure de la client`ele au cours de la premi`ere ann´ee d’activit´e peut sembler similaire entre les 3 groupes, puisque dans 70 % des cas, les entreprises repr´esentent la part majoritaire de la client`ele (activit´e BtoB). Toutefois, si on consid`ere l’origine g´eographique des clients, on remarque que celle-ci est majoritairement consid´er´ee comme nationale ou internationale pour les JEI (67 % des cas) et les b´en´eficiaires d’autres aides `a la RDI (57 % des cas) alors qu’elle est principalement consid´er´ee comme locale ou de proximit´e ou r´egionale pour les non b´en´eficiaires d’aides (52 % des cas). Enfin, le chiffre d’affaires r´ealis´e au cours de la premi`ere ann´ee d’activit´e semble davantage r´eparti entre plusieurs clients dans le cas des entreprises JEI ou b´en´eficiaires d’autres aides `a la RDI, puisque respectivement 40 % et 50 % d´eclarent que l’essentiel de leur chiffre d’affaire se r´epartit entre plus de 10 clients, contre 30 % pour les non b´en´eficiaires d’aides `a l’innovation.

Finalement, pour la tr`es grande majorit´e des caract´eristiques `a la cr´eation pr´esent´ees au sein de cette section, les entreprises b´en´eficiaires du dispositif JEI ressemblent fortement aux entreprises b´en´eficiant d’autres aides `a la RDI (Cir ou aides Bpifrance). En revanche, elles se distinguent assez nettement d’entreprises op´erant dans les mˆemes secteurs d’activit´e, mais ne b´en´eficiant pas d’aides `a la R&D ou l’innovation.

<!-- p. 16 -->
<!-- pied-page: 16 -->

<!-- tableau id=p016-t225 pages=16 -->
Tableau 9 – Client`ele et innovation r´ealis´ee au cours de la premi`ere ann´ee d’activit´e (en %)

| Innovation |  | JEI d´ej`a r´ealis´ee1 | Non JEI B´en´eficiaires RDI | Secteurs |
| --- | --- | --- | --- | --- |
| Produits ou services nouveaux |  | 40 | 34 | 23 |
| M´ethodes ou proc´ed´es de production |  | 13 | 8 | 4 |
| En marketing |  | 13 | 9 | 5 |
|  | Client`ele |  |  |  |
| La plus importante |  |  |  |  |
| › Entreprises |  | 69 | 65 | 69 |
| › Particuliers |  | 22 | 27 | 22 |
| › Administrations, organismes publics ou parapublics 9 |  |  | 8 | 9 |
| Origine g´eographique de la principale client`ele |  |  |  |  |
| › Locale ou de proximit´e |  | 20 | 24 | 32 |
| › R´egionale |  | 13 | 19 | 26 |
| › Nationale |  | 39 | 39 | 30 |
| › Internationale R´epartition de l’essentiel du entre : | chiffre | 28 d’affaires | 18 | 12 |
| › 1 ou 2 clients |  | 24 | 16 | 32 |
| › 3 `a 10 clients |  | 36 | 34 | 38 |
| › Un plus grand nombre de clients |  | 30 | 36 | 23 |
| › Un grand nombre mais avec quelques | clients importants 10 |  | 14 | 7 |
| › Nombre d’entreprises |  | 311 | 809 | 9 992 |
| › dont cohorte 2006, 2010 ou 2014 |  | 265 | 601 | 8 346 |
<!-- /tableau -->

Source : Acoss, MESRI, Bpifrance, Enquˆetes SINE Champ : Entreprises cr´e´ees en 2002, 2006, 2010 et 2014 de l’enquˆete SINE, b´en´eficiaires d’aides `a l’innovation ou appartenant aux secteurs repr´esentatifs des JEI.

[^1]: 1 Uniquement pour les cohortes 2006, 2010 et 2014 Lecture : 18 % des entreprises cr´e´ees en France qui ne sont pas des JEI mais qui percevront une aide `a la RDI d´eclarent avoir une client`ele principalement internationale. C’est le cas pour 28 % des JEI et 12 % des entreprises nouvelles des mˆemes secteurs mais qui ne recourent `a aucune aide RDI.

<!-- p. 17 -->
<!-- pied-page: 17 -->

5 Appariement sur caract´eristiques observ´ees

## 5.1 Entreprises JEI et groupe de contrˆole

L’estimation d’un effet causal repose sur la comparaison de la situation du b´en´eficiaire avec celle que l’on aurait observ´ee en l’absence du dispositif. Par d´efinition, cette situation contrefactuelle ne peut ˆetre observ´ee et doit donc ˆetre estim´ee. Pour cela, dans cette ´etude, nous nous appuyons sur un appariement des entreprises JEI avec des entreprises non b´en´eficiaires pr´esentant des caract´eristiques semblables. Une fois l’appariement effectu´e, les performances ´economiques (emploi salari´e, recrutement de chercheurs, etc.) des entreprises b´en´eficiaires sont compar´ees `a celles des entreprises qui n’ont pas eu recours au disposi-tif. La pertinence de la m´ethode repose sur celle de l’appariement. Plus pr´ecis´ement, la d´emarche permet d’estimer un effet causal si les caract´eristiques observ´ees utilis´ees pour l’appariement captent `a elles seules l’ensemble des d´eterminants du biais de s´election des entreprises b´en´eficiaires (Conditional Independence Assumption). Pour cela, la constitution d’un groupe de contrˆole (entreprises non b´en´eficiaires pouvant ˆetre appari´ees aux JEI) pertinent est un ´el´ement important.

Comme nous l’avons soulign´e (cf. section 4.3), les JEI pr´esentent souvent des ca-ract´eristiques diff´erentes des autres entreprises nouvellement cr´e´ees. Ce sont des PME, ind´ependantes, dont la cr´eation vise `a l’´elaboration d’un nouveau produit. Elles ont donc une activit´e de recherche importante et cumulent le plus souvent les aides publiques `a la recherche et `a l’innovation. L’importance de l’activit´e innovante et de recherche dans les premi`eres ann´ees d’activit´e de l’entreprise est un ´el´ement primordial dans le recours au dispositif. Il aurait ´et´e utile de disposer d’information sur le montant des d´epenses de recherche engag´ees par chaque entreprise 20 ; celles-ci doivent, en effet, repr´esenter au minimum 15 % des charges fiscalement d´eductibles. Afin, d’en tenir compte au mieux dans notre appariement, notre groupe de contrˆole est constitu´e d’entreprises nouvellement cr´e´ees dans les mˆemes secteurs d’activit´e que le JEI et qui auront recours, au moins une fois, au CIR-CII ou aux aides Bpifrance entre 2004 et 2016. Dit autrement, il correspond `a des jeunes entreprises qui m`eneront sur la p´eriode d’´etude une activit´e de R&D, dans les mˆemes secteurs d’activit´e que les jeunes entreprises innovantes, sans solliciter les aides associ´ees au dispositif JEI.

Une fois le groupe de contrˆole form´e, il convient ensuite d’apparier les JEI `a une ou des entreprise(s) non b´en´eficiaire(s) similaires en plusieurs caract´eristiques socio´economiques. Or, si le secteur d’activit´e est d´eclar´e d`es la cr´eation de l’entreprise (et donc renseign´e dans les fichiers administratifs de cr´eation d’entreprise SIRENE de l’Insee), le chiffre d’affaires, l’emploi salari´e, les salaires horaires, par exemple, ne sont disponibles qu’`a l’issue de la premi`ere ann´ee d’activit´e, lors des d´eclarations fiscales et sociales effectu´ees en fin d’exercice. La plupart des JEI ont recours au dispositif d`es leur cr´eation 21, de telle sorte que ces informations refl`etent d´ej`a potentiellement les effets des aides octroy´ees 22. D`es lors, un appariement n’est possible que pour les entreprises qui ne rentrent dans le dispositif JEI qu’apr`es leur deuxi`eme ann´ee (civile) d’activit´e afin de disposer de caract´eristiques observ´ees avant l’entr´ee dans le dispositif, notamment sur l’emploi et l’activit´e ´economique.

Au final, notre ´evaluation porte sur les b´en´eficiaires du dispositif JEI cr´e´ees entre 2004

\20. les enquˆetes sur les moyens consacr´es au financement de la recherche et du d´eveloppement du Minist`ere de l’Enseignement Sup´erieur et de la Recherche ne couvrent pas suffisamment le champ des PME, et en particulier les entreprises nouvellement cr´e´ees.

\21. ou au cours de leur premi`ere ann´ee 22. Les cotisations sociales patronales d´eclar´ees int`egrent par exemple les exon´erations JEI pour les entreprises b´en´eficiaires.

<!-- p. 18 -->
<!-- pied-page: 18 -->

<!-- tableau id=p018-t082 pages=18 -->
Tableau 10 – R´epartition des JEI cr´e´ees entre 2004 et 2010 (en %)

| Caract´eristiques |  |  |
| --- | --- | --- |
| JEI avant 2 ans |  | 53,3 |
| dont sans activit´e continue sur les 5 premi`eres ann´ees |  | 9,4 |
| dont en activit´e continue sur les 5 premi`eres ann´ees |  | 43,9 |
| JEI `a partir de 2 ans |  | 46,7 |
| dont sans activit´e continue sur les 5 premi`eres ann´ees |  | 4,8 |
| dont en activit´e continue sur les 5 premi`eres ann´ees et JEI avant leur 5 ann´ee |  | 38,9 |
|  | avec emploi ETP ≥ 3 | 7,2 |
|  | avec emploi ETP < 3 | 31,7 |
<!-- /tableau -->

Source : MESRI, Acoss, Bpifrance, DADS, calcul des auteurs Champ : Entreprises b´en´eficiaires du dispositif JEI cr´e´ees entre 2004 et 2010.

et 2010, qui ne b´en´eficieront du dispositif qu’`a partir de leur 2e ann´ee (civile) d’activit´e. Le choix de 2004 comme premi`ere ann´ee r´esulte de notre volont´e de ne retenir que les entreprises cr´e´ees apr`es la mise en place du dispositif JEI, tandis que l’´etude des effets du dispositif `a moyen terme (c’est-`a-dire sur les r´esultats observ´es au cours des 5 premi`eres ann´ees d’activit´e) impose 2010 comme derni`ere ann´ee. Les JEI ´evalu´ees devront par ailleurs exercer continˆument leur activit´e pendant 5 ans et avoir un emploi salari´e en ETP inf´erieur `a 3 au cours de leur premi`ere ann´ee d’exercice. Le tableau 10 d´etaille la r´epartition des entreprises b´en´eficiaires du dispositif JEI cr´e´ees entre 2004 et 2010 selon ces diff´erents crit`eres. Il apparaˆıt que se limiter aux entreprises qui ne recourent au dispositif JEI qu’apr`es leur deuxi`eme ann´ee (civile) d’activit´e r´eduit d’un peu plus de la moiti´e le nombre d’entreprises ´evalu´ees. Cette condition est la plus restrictive parmi celles adopt´ees. En tenant compte aussi des autres crit`eres, nous ´evaluons au total le dispositif JEI sur pr`es d’un tiers des b´en´eficiaires cr´e´es entre 2004 et 2010.

## 5.2 Appariement optimal sur observables

Il existe des diff´erences marqu´ees, avant appariement, sur les caract´eristiques observ´ees entre les entreprises JEI et celles qui appartiennent au groupe de contrˆole. Ainsi, par exemple, 36 % des JEI retenues dans notre ´echantillon exercent leur activit´e principale dans le secteur de la programmation informatique, alors qu’elles ne sont que 20 % dans le groupe de contrˆole (cf. tableau 11). De mˆeme, 43 % des JEI ont d´ej`a eu recours au cr´edit impˆot recherche ou aux aides Bpifrance avant leur 2e ann´ee d’activit´e, contre 29 % pour le groupe de contrˆole. Au-del`a, les JEI ont aussi plus souvent d´ej`a des emplois salari´es d´edi´es `a la R&D mais un chiffre d’affaires la premi`ere ann´ee d’activit´e en moyenne plus faible (cf. tableau 12).

Afin de contrˆoler de ces diff´erences de caract´eristiques et donc de r´eduire le biais de s´election, chaque JEI est appari´ee avec une entreprise non b´en´eficiaire, pr´esente dans le groupe de contrˆole et ayant des caract´eristiques observ´ees similaires. Plus pr´ecis´ement, cet appariement est effectu´e s´epar´ement sur chaque cohorte d’entreprises b´en´eficiaires, d´efinie par l’ˆage auquel elle recourt pour la premi`ere fois aux exon´erations sociales et fiscales du dispositif JEI 23. Cette approche nous permettra d’estimer un effet diff´erenci´e en fonction de l’ˆage de recours.

\23. Les appariements et les estimations sont men´ees successivement et s´epar´ement par cohorte ; en cela nous autorisons une mˆeme entreprise non b´en´eficiaire `a ˆetre possiblement appari´ee avec plusieurs entreprises b´en´eficiaires, si celles-ci n’appartiennent pas `a la mˆeme cohorte.

<!-- p. 19 -->
<!-- pied-page: 19 -->

<!-- tableau id=p019-t101 pages=19 -->
Tableau 11 – Description des entreprises retenues

|  | Non b´en´eficiaires | JEI |
| --- | --- | --- |
| Nombre | 4 834 | 1 118 |
| Secteur (%) Services aux entreprises | 26.4 | 19.1 |
| › Programmation informatique | 19.6 | 36.3 |
| › Industrie manufacturi`ere `a haute ou moyenne technologie | 3.7 | 2.9 |
| › Recherche et d´eveloppement | 21.0 | 25.6 |
| › Autres | 29.4 | 16.1 |
| Caract´eristiques socio-´economiques Recours aux aides R&D avant leur 2e ann´ee au moins une fois du Cir (%) | 20.7 | 31.4 |
| au moins une fois des aides Bpifrance (%) | 10.2 | 20.6 |
| au moins une fois du Cir ou des aides Bpifrance (%) | 28.7 | 42.9 |
| › EBE > 0 (%) | 59.6 | 51.5 |
| › Sans emploi salari´e la premi`ere ann´ee (%) | 51.3 | 44.2 |
| Ann´ee de cr´eation (%) |  |  |
| 2004 | 13.9 | 9.7 |
| 2005 | 13.8 | 10.8 |
| 2006 | 13.3 | 12.7 |
| 2007 | 14.4 | 14.4 |
| 2008 | 13.8 | 14.9 |
| 2009 | 15.7 | 19.0 |
| 2010 | 15.1 | 18.4 |
<!-- /tableau -->

Source : MESRI, Bpifrance, DADS, calcul des auteurs Champ : Entreprises cr´e´ees entre 2004 et 2010 et v´erifiant les crit`eres ´enonc´es `a la section 5.1.

<!-- tableau id=p019-t521 pages=19 -->
Tableau 12 – Description des entreprises retenues

|  | Non b´en´eficiaires | JEI | Diff´erence de moyennes standardis´ee |
| --- | --- | --- | --- |
| Nombre | 4 834 | 1 118 |  |
| Emploi salari´e ETP | 0.53 (0.74) | 0.60 (0.73) | 0.096 |
| Emploi salari´e ETP R&D | 0.16 (0.40) | 0.25 (0.47) | 0.191 |
| Salaire horaire moyen | 9.40 (13.47) | 9.54 (10.67) | 0.012 |
| Salaire horaire moyen R&D | 4.12 (9.36) | 5.95 (9.69) | 0.191 |
| Chiffre d’affaires (en log) | 4.05 (1.94) | 3.45 (1.98) | 0.304 |
| Part du chiffre d’affaires `a l’export | 0.06 (0.19) | 0.05 (0.17) | 0.056 |
| (en %) Cr´edits impˆot recherche | 11.80 (71.24) | 14.32 (42.12) | 0.043 |
| Aides Bpifrance | 7.78 (46.40) | 21.02 (70.24) | 0.222 |
<!-- /tableau -->

Note : Pour chaque caract´eristique, les colonnes 1 et 2 renseigne la moyenne et l’´ecart-type (entre parenth`eses). Le chiffre d’affaires, les montants de Cir et d’aides Bpifrance sont mesur´es en ke.

Source : MESRI, Bpifrance, DADS, calcul des auteurs Champ : Entreprises cr´e´ees entre 2004 et 2010. Toutes les entreprises v´erifient les crit`eres ´enonc´es `a la section 5.1.

<!-- p. 20 -->
<!-- pied-page: 20 -->

Plusieurs caract´eristiques ´economiques sont retenues pour l’appariement. Tout d’abord, l’entreprise du groupe de contrˆole s´electionn´ee doit exercer dans le mˆeme secteur d’activit´e, avoir elle aussi recouru (ou non) aux autres aides R&D avant sa 2e ann´ee d’activit´e, et pr´esenter un emploi strictement positif (ou non) au cours de la premi`ere ann´ee. Sur ces ´el´ements, l’appariement doit donc ˆetre exact. Puis, parmi les entreprises du groupe de contrˆole qui v´erifient ces caract´eristiques, l’entreprise non b´en´eficiaire qui est s´electionn´ee doit aussi avoir un chiffre d’affaire, un montant d’aides (Cir et/ou aides Bpifrance), un volume d’emploi salari´e total et d´edi´e `a la R&D en ´equivalent temps-plein, un salaire horaire moyen, une intensit´e capitalistique, un r´esultat d’exploitation 24 et une rentabilit´e 25 la premi`ere ann´ee d’activit´e et l’ann´ee qui pr´ec`ede son entr´ee dans le dispositif, similaires

`a ceux de l’entreprise JEI avec laquelle elle est appari´ee. Utiliser les grandeurs observ´ees la premi`ere ann´ee d’activit´e et l’ann´ee qui pr´ec`ede l’entr´ee dans le dispositif vise `a nous assurer que les entreprises appari´ees pr´esentent une ´evolution similaire sur ces caract´eristiques ´economiques avant que l’entreprise b´en´eficiaire n’entre dans le dispositif JEI.

Formellement, nous proc´edons `a un appariement optimal sans remise, en utilisant la distance de Mahalanobis bas´ee sur le rang (sur cette distance, voir Rosenbaum, 2010). L’appariement optimal assure que la distance totale au sein des paires ainsi constitu´ees apr`es appariement soit minimale 26. L’utilisation de la distance de Mahalanobis bas´ee sur le rang est ici privil´egi´ee car la plupart des caract´eristiques continues pr´esentent une distribution asym´etrique ; cette distance permet ainsi de ne pas affecter un poids trop faible aux variables qui ont des valeurs extrˆemes ou une longue queue de distribution. Elle assure aussi que les variables qualitatives de fr´equence faible ne se voient pas attribuer un poids trop important. Enfin, nous imposons un appariement sans remise afin d’assurer l’ind´ependance des paires ainsi constitu´ees (au sein de chaque cohorte) afin de mener l’analyse de sensibilit´e d´etaill´ee dans la section 6.

V´erifier la qualit´e de l’appariement est une ´etape primordiale dans la d´emarche adop-t´ee ici. Il convient en effet de s’assurer qu’apr`es appariement, les entreprises JEI et les entreprises non b´en´eficiaires sont effectivement similaires sur les caract´eristiques observ´ees. Pour cela, nous comparons les distributions de plusieurs caract´eristiques ´economiques, apr`es appariement, entre les groupes des entreprises b´en´eficiaires et non b´en´eficiaires. Les graphiques 2a `a 2d repr´esentent les distributions de plusieurs caract´eristiques ´economiques dans le groupe des entreprises b´en´eficiaires 27 et dans le groupe des entreprises non b´en´efi-ciaires : l’emploi salari´e en ´equivalent temps plein, total et d´edi´e `a la R&D 28, et les salaires horaires moyens correspondant pour les entreprises qui emploient au moins un salari´e au cours de leur seconde ann´ee (civile) d’activit´e. Des graphiques similaires sont aussi r´ealis´es pour les montants totaux de cr´edit impˆot recherche et d’aides Bpifrance re¸cus lors des deux premi`eres ann´ees d’activit´e, pour les seules entreprises qui en ont effectivement b´en´efici´e au moins une fois (cf. graphique 2e et 2f). Il apparaˆıt qu’apr`es appariement, le groupe des entreprises b´en´eficiaires du dispositif et celui des entreprises non b´en´eficiaires retenues pour estimer le contrefactuel pr´esentent des distributions similaires.

\24. entendu ici comme le ratio du r´esultat d’exploitation rapport´e au chiffre d’affaires. 25. mesur´ee ici par une indicatrice pr´ecisant si l’entreprise a un exc´edent brut d’exploitation positif. 26. au contraire des m´ethodes d’appariement qui s’appuient sur l’algorithme greedy ou best first qui n’impliquent pas que l’appariement soit optimal. D´eterminer l’appariement optimal est aussi connu sous le nom de « probl`eme d’affectation », r´esolu par Kuhn (1955). Un des algorithmes les plus rapides a ´et´e propos´e par Bertsekas (1991) et impl´ement´e sous R par le package optmatch de Hansen et Klopfer (2006).

\27. qui entrent dans le dispositif au cours de leur 2e ann´ee d’activit´e. Les r´esultats sur les autres cohortes sont similaires et disponibles sur demande aupr`es des auteurs.

\28. tel que d´efini `a la section 3.

<!-- p. 21 -->
<!-- pied-page: 21 -->

Graphique 2 – Comparaison des distributions apr`es appariement

50

<!-- tableau id=p021-t163 pages=21 -->
|  |  |
| --- | --- |
| 0.0 0.5 1.0 1.5 2.0 Contrôles Traités (a) Emploi salari´e ETP | 2.5 |
| 0 |  |
| › 0 25 50 75 Contrôles Traités (c) Salaire horaire moyen (en e) | 100 |
| › 0 2 4 6 | 8 |
<!-- /tableau -->

40

200

30

20

100

10

0

0

0 1 2

Contrôles Traités

(b) Emploi salari´e ETP R&D

100

200

50

100

0

0

0 20 40 60 80

Contrôles Traités

(d) Salaire horaire moyen R&D (en e)

50

30

40

30

20

20

10

10

0

0

2 3 4 5 6 7

Contrôles Traités

Contrôles Traités

(e) Cr´edit Impˆot Recherche (en ke)

(f) Aides Bpifrance (en ke)

Note : Chaque graphique repr´esente la distribution de la variable consid´er´ee, la 1re ann´ee, dans le groupe des JEI (entrant dans le dispositif au cours de leur 2e ann´ee d’activit´e) et dans le groupe des entreprises non b´en´eficiaires auxquelles elles sont appari´ees. La distribution des variables d’emploi salari´e et de salaire horaire moyen est restreinte `a celle des seules entreprises employeuses. De mˆeme, la distribution du Cr´edit Impˆot Recherche et des aides Bpifrance est restreinte `a celle des seules entreprises ayant recouru au moins une fois `a l’une des deux aides.

<!-- p. 22 -->
<!-- pied-page: 22 -->

6 L’analyse de sensibilit´e sur donn´ees appari´ees

Trouver des entreprises « similaires » vise `a contrˆoler du biais de s´election (les entreprises qui recourent au dispositif JEI sont diff´erentes des autres entreprises nouvellement cr´e´ees). La similarit´e des entreprises non b´en´eficiaires utilis´ees pour estimer le contrefactuel est alors essentielle pour identifier un effet causal moyen. L’hypoth`ese classique pour l’identification, dite d’ind´ependance conditionnelle, pose que « conditionnellement aux caract´eristiques ob-servables retenues, recourir au dispositif JEI est seulement li´e au hasard ». Cette hypoth`ese forte se heurte cependant `a l’existence d’un biais de s´election non pris en compte si une caract´eristique n’est pas observ´ee (par exemple, « ˆetre fond´e par un enseignant-chercheur »).

L’analyse de sensibilit´e, telle qu’explicit´ee par Rosenbaum (2010, 2007, 2002c) et dont nous pr´esentons ici l’intuition `a partir de ses explications, consiste `a ´evaluer l’impact d’un relˆachement de l’hypoth`ese d’ind´ependance conditionnelle sur nos estimations et leur significativit´e, en consid´erant par exemple qu’apr`es appariement l’une des deux entreprises, et pas n´ecessairement l’entreprise b´en´eficiaire, a encore deux fois plus de chances de recourir au dispositif JEI. Sch´ematiquement, l’approche s’appuie sur les donn´ees pour quantifier l’incertitude li´ee `a une caract´eristique inobserv´ee 29 sur nos estimations, comme un intervalle de confiance tient compte de l’incertitude li´e `a l’´echantillonnage. `A la critique usuelle « corr´elation n’est pas causalit´e » que soul`eve `a raison l’existence ´eventuelle d’une caract´eristique inobserv´ee, l’analyse de sensibilit´e propose une r´eponse que l’on pourrait formuler par « pour disqualifier toute causalit´e dans la corr´elation mise en ´evidence sous l’hypoth`ese d’ind´ependance conditionnelle, le biais de s´election inobserv´ee doit ˆetre de telle amplitude ».

## 6.1 Notations

Apr`es appariement, nous disposons de S paires comportant chacune deux entreprises i = 1,2, dont l’une est b´en´eficiaire du dispositif JEI (Zsi = 1), et l’autre non (Zsi = 0). Au sein de chaque paire, les deux entreprises ont les mˆemes caract´eristiques x, de telle sorte que xs1 = xs2. Nous supposons cependant l’existence d’une caract´eristique inobserv´ee usi, dont la valeur peut ´eventuellement diff´erer entre les deux entreprises appari´ees (us1̸ = us2). Comment tenir compte dans nos estimations de l’effet du traitement Z sur, par exemple, l’emploi salari´e d’une entreprise, R, de cette caract´eristique u non retenue dans l’apparie-ment ?

Comme explicit´e par le mod`ele causal de Neyman (1923); Rubin (1974), chaque en-treprise i de la paire s a deux valeurs potentielles d’emploi salari´e ; rTsi si elle b´en´eficie du dispositif JEI, et rCsi le cas ´ech´eant. La valeur observ´ee de l’emploi salari´e s’exprime simplement en fonction de ces deux valeurs potentielles, Rsi = ZsirTsi + (1 −Zsi)rCsi, tout comme l’effet du traitement pour cette entreprise, τsi = rTsi −rCsi. Cependant, par d´efinition, celui-ci ne peut ˆetre observ´e puisque chaque entreprise se trouve uniquement dans l’une ou l’autre des situations.

Contrairement aux exp´eriences al´eatoires contrˆol´ees, le recours au dispositif JEI n’est pas le r´esultat d’un tirage `a pile ou face. Ainsi, chaque entreprise i de la paire s pr´esente une probabilit´e πsi de recourir au dispositif qui d´epend par exemple des caract´eristiques observ´ees x ou inobserv´ee u. Celle-ci varie d’une entreprise `a l’autre, et n’est pas connue. Plus pr´ecis´ement,

πsi = P (Zsi = 1 | rTsi,rCsi, xsi, usi) = P(Zsi = 1 | Fsi)

\29. et donc sans r´efuter son existence.

<!-- p. 23 -->
<!-- pied-page: 23 -->

Chaque paire compte cependant au moins une entreprise trait´ee (Z = {Zs1 + Zs2 = 1}). D`es lors, la probabilit´e pour que l’entreprise 1 de la paire s soit la b´en´eficiaire du dispositif JEI correspond `a :

P(Zs1 = 1, Zs2 = 0 | Fs1, Fs2, Z) = πs1 πs1 + πs2

Afin d’all´eger les notations, nous noterons d´esormais P(Zs1 = 1, Zs2 = 0) cette probabilit´e conditionnelle.

## 6.2 Cas de l’hypoth`ese d’ind´ependance conditionnelle

Dans le cas de l’hypoth`ese d’ind´ependance conditionnelle, recourir au dispositif JEI peut d´ependre des caract´eristiques observ´ees xsi, mais pas des valeurs potentielles de l’emploi salari´e (rTsi, rCsi) ou de la caract´eristique inobserv´ee usi 30. Au sein de chaque paire, apr`es appariement, les entreprises ont des caract´eristiques identiques (xs1 = xs2). Ainsi, leurs probabilit´es d’assignations au traitement sont ´egales, πs1 = πs2. Celles-ci sont toujours inconnues, diff`erent d’une paire `a l’autre, mais quelle que soit la paire :

P(Zs1 = 1, Zs2 = 0) = 1

2

Il y a donc 50 % de chances que l’entreprise 1 soit la b´en´eficiaire, et autant pour que ce soit l’entreprise 2, quelque soit la paire consid´er´ee.

## 6.3 Mod`ele d’analyse de sensibilit´e

Le mod`ele d’analyse de sensibilit´e s’int´eresse aussi aux probabilit´es de recourir au dispositif JEI, mais autorisent celles-ci `a diff´erer entre les entreprises d’une mˆeme paire, pr´ecis´ement car sur une caract´eristique inobserv´ee u, les deux entreprises sont ´eventuellement diff´erentes. N´eanmoins, dans le mod`ele d’analyse de sensibilit´e, l’ampleur de cette diff´erence est suppos´ee born´ee par un param`etre Γ qui v´erifie :

1 Γ ≤πsi/(1 −πsi)

πsj/(1 −πsj) ≤Γ (1)

Cette in´egalit´e implique que pour chaque paire s,

1 1 + Γ ≤P(Zs1 = 1, Zs2 = 0) ≤ Γ 1 + Γ

Explicitons l’interpr´etation de Γ. Sch´ematiquement, par exemple, Γ = 4 peut corres-pondre au fait qu’« une entreprise fond´ee par un enseignant-chercheur (caract´eristique non observ´ee) serait quatre fois plus susceptible de recourir au dispositif » qu’une entreprise similaire, `a laquelle elle est appari´ee. Dans ce cas, cela implique que dans une paire, apr`es appariement, on peut avoir 80% (4/5) de chances que l’entreprise 1 soit l’entreprise qui recoure au dispositif JEI, et donc seulement 20 % pour que ce soit l’entreprise 2, alors

\30. `A ces ´el´ements, il convient d’ajouter 0 < πsi < 1, c’est-`a-dire que chaque entreprise a une chance d’ˆetre b´en´eficiaire du dispositif JEI. Ce point n’est pas compl`etement anodin. En effet, la non connaissance du dispositif JEI pourrait expliquer, de mani`ere certaine, le non recours aux aides octroy´ees par les entreprises de notre groupe de contrˆole. `A cette critique l´egitime, nous proposons deux r´eponses indirectes par notre m´ethodologie. La premi`ere s’appuie sur le fait que toutes les entreprises du groupe de contrˆole recourront au moins une fois au Cir ou aux aides Bpifrance, ce qui nous semble sugg´erer une connaissance des dispositifs publiques de soutien `a l’innovation. On notera par ailleurs que le formulaire du Cr´edit impˆot recherche comporte notamment une case demandant explicitement de pr´eciser si l’entreprise est aussi JEI. La deuxi`eme r´eponse est apport´ee par l’un de nos tests de robustesse o`u nous utilisons cette fois comme groupe de contrˆole pour une entreprise b´en´eficiaire une ann´ee donn´ee, les JEI dont le premier recours aux aides est plus tardif.

<!-- p. 24 -->
<!-- pied-page: 24 -->

mˆeme qu’elles sont similaires sur plusieurs caract´eristiques. La situation inverse est tout aussi envisageable (80 % de chances pour l’entreprise 2 et 20 % pour l’entreprise 1). Enfin, le mod`ele d’analyse de sensibilit´e autorise aussi des ´ecarts moins importants (60 % pour l’entreprise 1 et 40 % pour l’entreprise 2) mais jamais plus grands que ceux ´enonc´es pr´ec´edemment. `A l’inverse, on notera que lorsque Γ = 1, les probabilit´es d’assignation de chaque entreprise sont identiques et que l’on se ram`ene ainsi au cas de l’ind´ependance conditionnelle, o`u chaque entreprise au sein d’une paire a 50 % de chances d’ˆetre l’entreprise b´en´eficiaire.

## 6.4 Tester l’hypoth`ese d’un effet nul ou constant

Supposons maintenant, dans un premier temps, que l’on souhaite tester l’hypoth`ese d’un effet nul sur l’emploi salari´e du recours au dispositif JEI, soit formellement :

H0 : τsi = 0, pour tout s = 1, . . . ,S, et toute entreprise i = 1,2

v.s. H1 : τsi̸ = 0,

Pour cela, classiquement, nous allons utiliser la diff´erence (observ´ee) Ds entre l’emploi salari´e de l’entreprise trait´ee et celui de l’entreprise non b´en´eficiaire, dans chaque paire s. Celle-ci s’´ecrit :

Ds = (Zs1 −Zs2)(Rs1 −Rs2) = ±(Rs1 −Rs2)

selon l’entreprise trait´ee dans la paire (Zs1 −Zs2 = ±1) 31.

Zs1 = 1, Zs2 = 0

Dans le cas de l’hypoth`ese d’ind´ependance conditionnelle, P

Zs1 −Zs2 = 1

= P

= 1

2, et Ds peut donc prendre deux valeurs ±(Rs1 −Rs2), chacune avec la probabilit´e 1

2.

Pour tester ensuite l’hypoth`ese d’absence d’effet du traitement, on peut par exemple consid´erer la statistique de Wilcoxon sign´ee de rang T associ´ee `a la diff´erence de revenus. Celle-ci correspond `a :

X

T =

sgn {(Zs1 −Zs2)(rCs1 −rCs2)} qs

s

o`u sgn(a) = 1 si a > 0, sgn(a) = 0 si a ≤0 et qs correspond au rang de |rCs1 −rCs2|.

La distribution de cette statistique de test est connue. En effet, elle correspond `a la distribution de la somme de S variables al´eatoires Ds, qui prennent chacune des valeurs avec une probabilit´e connue (1/2). Il est d`es lors possible d’en d´eduire la P-value associ´ee pour conclure `a la validit´e ou non de l’hypoth`ese test´ee.

Zs1 −Zs2 = 1

Dans le cadre du mod`ele d’analyse de sensibilit´e, cette fois, la probabilit´e P

n’est pas connue, et donc la probabilit´e d’observer la diff´erence d’emploi salari´e Ds. La distribution de la statistique de test T ne peut pas ˆetre d´etermin´ee. Cependant, comme le montre Rosenbaum (2007), celle-ci peut n´eanmoins ˆetre encadr´ee pour chaque Γ ≥1, par celles de deux statistiques de test qui correspondent au cas o`u les probabilit´es d’assignation au traitement dans chaque paire sont celles aux « bornes » du mod`ele d’analyse de sensibilit´e.

\31. Si H0 est vraie, cette diff´erence s’exprime en fonction de l’emploi salari´e potentiel en l’absence de recours au dispositif JEI :

Ds = (Zs1 −Zs2)(rCs1 −rCs2)

<!-- p. 25 -->
<!-- pied-page: 25 -->

`A chaque « borne » du mod`ele d’analyse de sensibilit´e, la diff´erence d’emploi salari´e observ´ee Ds peut prendre deux valeurs possibles lorsque H0 est v´erifi´ee, ±(Rs1 −Rs2), avec des probabilit´es connues, 1 (1+Γ) et Γ (1+Γ) selon l’´egalit´e v´erifi´ee.

Au final, la statistique de test T v´erifie donc :

P(T min ≥k) ≤P(T ≥k) ≤P(T max ≥k), pour tout k (2)

o`u :

— T min « s’apparente » `a la somme de S variables al´eatoires ind´ependantes qui prend

les valeurs (Rs1 −Rs2) avec la probabilit´e 1 (1+Γ), et −(Rs1 −Rs2) avec la probabilit´e

Γ (1+Γ) si Rs1̸ = Rs2,

— T max est d´efinie en invertissant les rˆoles jou´es par 1 (1+Γ) et Γ (1+Γ).

Il est donc possible d’encadrer la P-value du test en pr´esence d’h´et´erog´en´eit´e inobserv´ee par celles de deux autres statistiques dont les distributions sont connues alors mˆeme que l’on suppose l’existence d’une caract´eristique inobserv´ee corr´el´ee au traitement. L’intervalle des valeurs possible de la P-value refl`ete l’incertitude li´ee au biais d’h´et´erog´en´eit´e inobserv´ee et permet de rejeter ou non l’hypoth`ese test´ee.

Tester l’hypoth`ese d’un effet additif et constant τsi = τ0 pour tout s = 1, . . . ,S, et toute entreprise i = 1,2 se d´eduit de la d´emarche pr´ec´edente en consid´erant les diff´erences ajust´ees Ds −τ0.

## 6.5 Estimation Hodges-Lehmann de l’effet et intervalle de confiance

Le mod`ele d’analyse de sensibilit´e d´ecrit pr´ec´edemment permet donc de questionner l’impact de l’h´et´erog´en´eit´e inobserv´ee sur la conclusion d’un test de significativit´e de l’effet via la P-value. Comme le montre Rosenbaum (2010), il est aussi possible `a partir de ce mˆeme mod`ele d’estimer un intervalle des valeurs possibles d’un effet constant du traitement (τ = τ0 avec τ = [τsi]) lorsque l’on relˆache d’une ampleur Γ l’hypoth`ese d’ind´ependance conditionnelle. Pour cela la d´emarche s’appuie sur les estimateurs d’Hodges-Lehmann (Hodges et Lehmann, 1963; Lehmann, 1975). Nous en explicitons dans cette partie l’intui- tion.

Comme nous l’avons pr´ecis´e dans la partie pr´ec´edente, tester l’hypoth`ese d’un effet (additif) du traitement constant H0 : τsi = τ0, pour tout s = 1, . . . ,S, s’effectue en d´eterminant la statistique de test T associ´ee `a la diff´erence de revenus ajust´ee, c’est-`a-dire en consid´erant Ds −τ0 32. Hodges et Lehmann se proposent de d´eterminer la valeur τ0 pour laquelle la statistique de test T associ´ee `a Ds −τ0 a la distribution « attendue ». Dans le cas de l’hypoth`ese d’ind´ependance conditionnelle, en effet, l’esp´erance (et la variance) de la statistique de Wilcoxon sign´ee du rang, par exemple, est connue 33. Intuitivement, la d´emarche consiste donc `a d´eterminer la valeur ˆτ pour laquelle la statistique de Wilcoxon T de la diff´erence ajust´ee est ´egale `a son esp´erance. Dans le cadre du mod`ele d’analyse de sensibilit´e, une d´emarche analogue peut ˆetre effectu´ee pour chacune des statistiques T min

et T max (associ´ees `a la diff´erence ajust´ee) qui bornent la distribution de la statistique T (cf. ´equation 2). On obtient alors un intervalle des valeurs possibles de l’effet estim´e traduisant l’incertitude li´ee `a l’existence d’une caract´eristique inobserv´ee.

En pratique, dans le cas de la statistique de test de Wilcoxon sign´ee du rang, nous utilisons dans cette ´etude l’approximation asymptotique de sa loi par une loi normale.

\32. qui est alors ´egale, sous H0 `a (Zs1 −Zs2)(rCs1 −rCs2) 33. qui plus est, elles ne d´ependent pas des valeurs de Ds mais de leur rang.

<!-- p. 26 -->
<!-- pied-page: 26 -->

Nous donnons ci-dessous l’esp´erance et la variance, d´etermin´ees par Rosenbaum (2010), des statistiques T min et T max :

E (T max) = Γ 1 + Γ

X

µsqs

s

= 1 1 + Γ

E

T min

X

µsqs

s

o`u qs correspond au rang de |rCs1 −rCs2| et µs = 0 si |rCs1 −rCs2| = 0 et 1 sinon 34. On notera que les esp´erances sont ´egales si Γ = 1.

Les variances de T min et T max sont identiques et donn´ees par :

= var (T max) = Γ (1 + Γ)2

T min

X

(µsqs)2

var

s

Le graphique 3 illustre ainsi dans le cas Γ = 1, c’est-`a-dire dans le cas de l’ind´ependance conditionnelle la d´emarche effectu´ee. Pour chaque valeur τ0 test´ee, le graphique repr´esente l’´ecart entre la statistique (centr´ee et r´eduite) de test de Wilcoxon sign´ee du rang associ´ee et la valeur nulle (correspondant `a l’esp´erance de la loi N(0,1)). L’effet du traitement estim´e correspond `a la valeur ˆτ pour laquelle cet ´ecart est nul. Comme le montre aussi le graphique 3, la d´emarche peut ˆetre ´etendue pour d´eterminer un intervalle de confiance `a 95% de l’effet estim´e.

Lorsque l’on relˆache l’hypoth`ese d’ind´ependance conditionnelle, c’est-`a-dire pour chaque valeur de Γ, on obtient donc (i) un intervalle des valeurs possibles de l’effet estim´e et (ii) un intervalle de confiance ayant comme borne inf´erieure (respectivement sup´erieure), la borne inf´erieure (respectivement sup´erieur) de l’intervalle de confiance ˆτ min (respectivement ˆτ max) comme l’illustre le graphique 4. On notera comme attendu que lorsque Γ = 1, l’intervalle des valeurs possibles de l’effet estim´e se r´eduit `a un point car T min = T max (cf. section 6.3). Le graphique illustre que l’intervalle des valeurs possibles s’accroˆıt avec Γ. Il existe d’ailleurs une valeur Γ pour laquelle l’intervalle de confiance obtenu inclus la valeur nulle, c’est-`a-dire un relˆachement de l’hypoth`ese d’ind´ependance conditionnelle d’une ampleur telle qu’il n’est plus possible de rejeter l’hypoth`ese H0 d’absence d’effet du traitement 35.

s µsqs = S(S+1)

\34. On notera que l’esp´erance ne d´epend pas des valeurs observ´ees mais de leur rang. De plus, P

2 en l’absence de paires pour lesquelles la diff´erence observ´ee est ´egale (pas de jumeaux) 35. La totalit´e de cette d´emarche pour la statistique de Wilcoxon sign´ee du rang peut ˆetre impl´ement´ee par le package DOS de Rosenbaum (2018).

<!-- p. 27 -->
<!-- pied-page: 27 -->

Graphique 3 – Une illustration de l’estimateur d’Hodges-Lehmann de l’effet du traitement et de l’intervalle de confiance correspondant

20

10

déviance

0 1.96

−1.96

−10

−20

0 1.005 2 3 τ

Note : Pour chaque valeur de τ, effet additif constant du traitement consid´er´e sous H0, le graphique (en rouge) repr´esente l’´ecart entre la statistique (centr´ee et r´eduite) de test de Wilcoxon sign´ee du rang correspondante avec la valeur nulle (correspondant `a l’esp´erance de la loi N(0,1)). On d´etermine ainsi la valeur τ qui annule cet ´ecart (segment vertical noir) et les bornes de l’intervalle de confiance `a 95% correspondant (segments verticaux bleus).

Graphique 4 – Un exemple des valeurs possibles de l’effet du traitement pour diff´erents Γ (avec IC `a 95%)

4

3

2

1

0

1.0 1.2 1.4 1.6 1.8 2.0 2.2 2.4 2.6 2.8 3.0 3.2 3.4 3.6 3.8 4.0 Γ

Note : Intervalles des valeurs possibles de l’effet du traitement (segments verticaux noirs) sur l’emploi salari´e ETP `a trois ans estim´e pour diff´erentes valeurs de Γ, pour les JEI qui b´en´eficient du dispositif `a partir de leur 2e ann´ee d’activit´e. Pour Γ = 1, cet intervalle se r´eduit `a un point car les bornes sup´erieures et inf´erieures sont ´egales. En gris, l’intervalle de confiance `a 95% correspondant. Estimation `a partir de la statistique de test de Wilcoxon sign´ee du rang. Les r´esultats obtenus ne sont sensibles qu’`a un biais de grande amplitude, par exemple Γ = 3.4, puisque ce n’est qu’`a partir de cette valeur que l’intervalle de confiance inclut un effet nul.

<!-- p. 28 -->
<!-- pied-page: 28 -->

7 R´esultats

Dans cette partie, nous pr´esentons les r´esultats de nos estimations de l’effet de l’entr´ee dans le dispositif JEI `a diff´erents ˆages sur l’emploi salari´e en ´equivalent temps plein (total et d´edi´e `a la R&D) et le salaire horaire moyen correspondant, au cours des cinq premi`eres ann´ees d’activit´e. Pour chaque caract´eristique ´economique, une analyse de sensibilit´e est mise en œuvre. Dans un premier temps, nous d´etaillons les r´esultats obtenus sur l’emploi salari´e total en ´equivalent temps plein, en supposant d’abord valide l’hypoth`ese d’ind´ependance conditionnelle, puis en fixant Γ = 2 afin de clarifier l’interpr´etation des conclusions du mod`ele d’analyse de sensibilit´e. Par d´efinition, le mod`ele d’analyse de sensibilit´e n’impose pas de valeur « r´ealiste » du param`etre Γ sur laquelle asseoir nos conclusions. Dans cette partie, nous essaierons donc aussi de justifier empiriquement la grandeur Γ = 2 retenue, avant de pr´esenter plus succinctement les r´esultats obtenus sur les autres grandeurs ´economiques ´etudi´ees avec cette mˆeme valeur. Enfin, dans un dernier temps, nous questionnerons l’ampleur des effets sur l’emploi salari´e total si le recours au dispositif JEI est continu dans le temps, tout en ´eclairant l’importance du cumul des aides avec le cr´edit impˆot recherche et les aides Bpifrance.

## 7.1 Effet, `a diff´erents ˆages, de l’entr´ee dans le dispositif sur l’emploi salari´e ETP

La d´emarche ´econom´etrique d´etaill´ee dans les parties pr´ec´edentes est appliqu´ee en distinguant les entreprises b´en´eficiaires en fonction de leur ˆage lors de leur premier re-cours au dispositif JEI. Ainsi, l’´etude est tout d’abord men´ee sur les seules entreprises qui commencent `a b´en´eficier du dispositif JEI d`es leur 2e ann´ee, puis sur les entreprises qui y recourent uniquement `a partir de leur 3e ann´ee, etc. (cf. partie 5.2). Au sein de chaque cohorte ainsi d´efinie, une entreprise b´en´eficiaire est appari´ee avec une entreprise non b´en´eficiaire, et l’effet du dispositif sur l’emploi salari´e ETP est estim´e chaque ann´ee, au cours des cinq premi`eres ann´ees d’activit´e. Plus pr´ecis´ement, nous estimons l’effet du dispositif sur la variation d’emploi salari´e ETP des entreprises b´en´eficiaires entre la premi`ere ann´ee d’activit´e et l’ann´ee t consid´er´ee, c’est-`a-dire sur ∆ETPt,1 = ETPt −ETP1.

Pour chaque ann´ee t, nous pr´esentons tout d’abord les r´esultats obtenus en supposant valide l’hypoth`ese d’ind´ependance conditionnelle, c’est-`a-dire en l’absence d’h´et´erog´en´eit´e inobserv´ee, ou pour le dire plus formellement `a partir des notations du mod`ele d’analyse de sensibilit´e, lorsque Γ = 1. Plus pr´ecis´ement, les estimations propos´ees correspondent aux estimateurs d’Hodges-Lehmann obtenus `a partir de la statistique de test de Wilcoxon sign´ee du rang d’un effet additif constant, c’est-`a-dire identique pour toutes les entreprises trait´ees, tels que d´etaill´es dans la partie 6.5. Cette hypoth`ese forte d’un effet additif constant sera cependant relˆach´ee dans nos tests de robustesse 36. Le graphique 5 repr´esente ainsi pour chaque cohorte 37 et pour chaque ann´ee 38 l’estimation de l’effet (point noir) et l’intervalle de confiance `a 95 % correspondant (en bleu).

En l’absence d’h´et´erog´en´eit´e inobserv´ee, nos estimations font apparaˆıtre un effet si-gnificatif du recours au dispositif JEI sur l’emploi salari´e en ´equivalent temps plein des entreprises b´en´eficiaires. Ainsi, le recours aux aides JEI aurait permis aux entreprises b´en´eficiaires du dispositif d`es leur 2e ann´ee d’augmenter leur emploi salari´e total cette mˆeme ann´ee d’un emploi salari´e en ´equivalent temps plein par rapport `a la situation qu’elles

\36. Par ailleurs, nous soulignons d’ores et d´ej`a ici que des r´esultats similaires sont disponibles sur demande aupr`es des auteurs pour d’autres statistiques de test.

\37. d´efinie par l’ˆage `a l’entr´ee dans le dispostif 38. y compris ant´erieure `a l’entr´ee dans le dispositif pour les entreprises qui ne recourent pas aux aides avant leur 3e ann´ee d’activit´e

<!-- p. 29 -->
<!-- pied-page: 29 -->

Graphique 5 – Effet du dispositif sur l’emploi salari´e ETP pour Γ = 1

Γ = 1

Entrée à t=2 Entrée à t=3 Entrée à t=4 Entrée à t=5

4

3

2

G

G G G

G

Effet

G

G

G

G

1

G

G G

G

G

0

G

G

−1

2 3 4 5 2 3 4 5 2 3 4 5 2 3 4 5

Âge

Note : Effet du dispositif JEI (points noirs) sur l’emploi salari´e ETP des b´en´eficiaires, `a diff´erents ˆages et en fonction de leur date d’entr´ee dans le dispositif. L’hypoth`ese d’ind´ependance conditionnelle est suppos´ee v´erifi´ee apr`es appariement (Γ = 1). En bleu, les intervalles de confiance `a 95% correspondant. Estimation `a partir de la statistique de test de Wilcoxon sign´ee du rang.

auraient connu en l’absence de recours `a ce dispositif, et d’1,8 emploi salari´e ETP les ann´ees suivantes. Pour les entreprises b´en´eficiaires entrant plus tardivement dans le dispositif, un effet similaire est obtenu. En effet, nos r´esultats mettent en ´evidence un effet significatif de l’ordre d’un emploi salari´e ETP d`es leur entr´ee dans le dispositif. Cet effet serait aussi l´eg`erement plus faible la 1re ann´ee de recours avant de stabiliser les ann´ees suivantes 39. On notera enfin qu’`a l’inverse, pour ces entreprises, celui-ci n’est pas significatif 40 avant l’ann´ee de premier recours aux aides JEI (cf. r´esultats d´etaill´es au tableau C.1 en Annexe C).

Ces r´esultats ne sont pour autant valides que si l’on suppose v´erifi´ee l’hypoth`ese d’ind´e-pendance conditionnelle. Nous consid´erons dans ce qui suit qu’il existe une caract´eristique inobserv´ee corr´el´ee au recours au dispositif JEI. Dans ce cas de figure, comme nous l’avons explicit´e dans la partie m´ethodologique (cf. partie 6.3), les probabilit´es d’assignation au sein de chaque paire apr`es appariement diff`erent entre l’entreprise b´en´eficiaire du dispositif JEI et l’entreprise non b´en´eficiaire et l’ampleur de cette diff´erence peut ˆetre born´ee par un param`etre Γ. Nous pr´esentons dans ce qui suit les r´esultats obtenus en fixant Γ = 2. Nous supposons donc qu’au sein de chaque paire, apr`es appariement, l’une des deux entreprises (la b´en´eficiaire ou la non b´en´eficiaire) serait au maximum deux fois plus susceptible de recourir au dispositif JEI que l’autre. Comme nous l’avons soulign´e, il existe cette fois un intervalle des valeurs possibles pour l’effet estim´e r´esultant de l’incertitude engendr´ee par ce relˆachement (contraint par la valeur Γ) de l’hypoth`ese d’ind´ependance conditionnelle.

Le graphique 6 repr´esente ainsi pour Γ = 2 cet intervalle des valeurs possibles (lignes noires) pour l’effet du dispositif JEI sur l’emploi salari´e en ´equivalent temps plein et l’intervalle de confiance `a 95% correspondant (en bleu), pour chaque cohorte et pour chaque ann´ee d’activit´e. Par exemple, pour les JEI entrant dans le dispositif au cours de leur 2e ann´ee d’activit´e, on ne peut rejeter au seuil de 95% l’hypoth`ese d’un effet significatif

\39. bien que ces diff´erences dans le temps ne soient pas significatives. 40. ou d’ampleur importante.

<!-- p. 30 -->
<!-- pied-page: 30 -->

Graphique 6 – Effet du dispositif sur l’emploi salari´e ETP pour Γ = 2

Γ = 2

Entrée à t=2 Entrée à t=3 Entrée à t=4 Entrée à t=5

5

4

3

Effet

2

1

0

−1

2 3 4 5 2 3 4 5 2 3 4 5 2 3 4 5

Âge

Note : Intervalle des valeurs possibles (lignes noires) - lorsque l’hypoth`ese d’ind´ependance conditionnelle est relˆach´ee apr`es appariement (Γ = 2) - de l’effet du dispositif JEI sur l’emploi salari´e ETP des b´en´eficiaires, `a diff´erents ˆages et en fonction de leur date d’entr´ee dans le dispositif. En bleu, les intervalles de confiance `a 95%, de l’intervalle des valeurs possibles correspondant. Estimation `a partir de la statistique de test de Wilcoxon sign´ee du rang. Lorsque Γ = 2, pour les JEI entrant dans le dispositif au cours de leur 2e ann´ee d’activit´e, l’intervalle des valeurs possibles de l’effet du traitement reste significatif au seuil de 95% quelque soit l’ˆage consid´er´e.

compris entre 0,5 et 1,5 emplois salari´es ETP du dispositif JEI la 2e ann´ee d’activit´e. Pour le dire plus simplement, chaque entreprise b´en´eficiaire pr´esenterait au moins 0,5 et au plus 1,5 emplois salari´es ETP de plus que ce qu’elle aurait eu en l’absence de recours au dispositif JEI, mˆeme si apr`es appariement l’une des deux entreprises pr´esente toujours une probabilit´e de recevoir le traitement au plus 2 fois sup´erieure `a l’autre en raison de l’existence d’une caract´eristique non observ´ee mais corr´el´ee au fait de recourir aux aides JEI.

Le graphique 6 montre ainsi que pour les JEI entrant dans le dispositif au cours de leur 2e ou 3e ann´ee d’activit´e, on observerait un effet significatif sur l’emploi salari´e total en ´equivalent temps plein quelque soit l’ˆage consid´er´e, et seulement `a partir de leur entr´ee dans le dispositif. Ainsi, les JEI entrant dans le dispositif au cours de leur 2e ann´ee d’activit´e pr´esenteraient, trois ans plus tard, entre 0,5 et 3,5 emplois salari´es ETP de plus que ce qu’elles auraient eu si elles n’en avaient pas b´en´efici´e. Pour les b´en´eficiaires `a partir de leur 3e ann´ee d’activit´e, entre 0,6 et 3,6 emplois salari´es ETP auraient ´et´e cr´e´es (ou sauvegard´es) apr`es cinq ann´ees d’activit´e, c’est-`a-dire deux ans apr`es avoir `a b´en´eficier pour la premi`ere fois des aides associ´ees au dispositif JEI. Cependant pour les JEI entrant plus tardivement dans le dispositif, consid´erer que l’une des deux entreprises ait apr`es appariement toujours (au maximum) deux fois plus de chance de recourir au dispositif que l’autre ne permet plus de rejeter l’hypoth`ese d’absence d’effet sur l’emploi salari´e total ETP.

## 7.2 Quelle grandeur de Γ retenir pour l’interpr´etation des estimations ?

La grandeur Γ quantifie l’ampleur de la diff´erence de probabilit´es de recours au dispositif JEI entre deux entreprises appari´ees. Dans la partie pr´ec´edente, nous avons illustr´e son impact sur la significativit´e des estimations pour l’emploi salari´e ETP. Dans quelle ampleur faudrait-il relˆacher l’hypoth`ese d’ind´ependance conditionnelle pour infirmer, par exemple, la conclusion d’un effet (mˆeme faible) sur l’emploi salari´e ETP quelque soit l’ˆage `a laquelle l’entreprise recourt au dispositif JEI ? Comme nous l’avons pr´ecis´e dans la partie 6.3, lorsque Γ augmente, l’intervalle des valeurs possibles de l’effet s’accroˆıt, de mˆeme que l’intervalle de confiance correspondant de telle sorte qu’il existe une valeur Γmax `a partir de laquelle il n’est plus possible de rejeter l’hypoth`ese d’absence d’effet sur l’emploi salari´e.

<!-- p. 31 -->
<!-- pied-page: 31 -->

<!-- tableau id=p031-t117 pages=31 -->
Tableau 13 – Γmax pour l’emploi salari´e total ETP

| Aˆge | Γ max › Entr´ee `a 2 ans (500 ent.) | IC `a Γ max | Effet `a Γ = 1 |
| --- | --- | --- | --- |
| 2 | 3.2 | [0.015 ; 2.100] | 1.005 |
| 3 | 3.3 | [0.015 ; 3.940] | 1.770 |
| 4 | 2.4 | [0.025 ; 3.965] | 1.810 |
| 5 | 2.0 | [0.055 ; 4.040] | 1.865 |
|  | Entr´ee `a 3 ans (347 ent.) |  |  |
| › 2 | 1.2 | [0.000 ; 0.320] | 0.140 |
| › 3 | 2.6 | [0.000 ; 2.570] | 1.140 |
| › 4 | 2.6 | [0.005 ; 4.100] | 1.755 |
| › 5 | 2.1 | [0.045 ; 4.379] | 1.945 |
|  | Entr´ee `a 4 ans (232 ent.) |  |  |
| › 2 | n.s. | [-0.14 ; 0.115] | 0.000 |
| › 3 | 1.0 | [0.00 ; 0.375] | 0.180 |
| › 4 | 1.8 | [0.04 ; 2.385] | 1.115 |
| › 5 | 1.8 | [0.09 ; 3.545] | 1.620 |
|  | Entr´ee `a 5 ans (132 ent.) |  |  |
| › 2 | n.s. | [-0.08 ; 0.275] | 0.045 |
| › 3 | n.s. | [-0.04 ; 0.560] | 0.240 |
| › 4 | 1.0 | [0.00 ; 0.680] | 0.275 |
| 5 | 1.9 | [0.00 ; 3.055] | 1.380 |
<!-- /tableau -->

Note : Analyse de sensibilit´e pour l’intervalle de confiance d’un effet constant et additif, τ, du dispositif JEI sur l’emploi salari´e total ETP, `a diff´erents ˆages et en fonction de la date d’entr´ee dans le dispositif. Lorsque Γ augmente, on autorise un relˆachement plus important de l’hypoth`ese d’ind´ependance conditionnelle, et l’intervalle de confiance s’accroˆıt. Le tableau reporte la valeur Γmax de Γ la plus ´elev´ee qu’il est possible d’obtenir sans que cet intervalle de confiance n’inclut la valeur 0. La valeur n.s. signifie que l’effet n’est pas significatif mˆeme en posant Γ = 1. L’effet estim´e pour Γ = 1 correspond `a l’estimateur de Hodges-Lehman de la statistique de Wilcoxon sign´ee du rang dans le cas de l’hypoth`ese d’ind´ependance conditionnelle.

Source : MESRI, Bpifrance, Insee, calcul des auteurs.

Le tableau 13 reporte ainsi pour chaque cohorte d’entreprises b´en´eficiaires et `a chaque ann´ee, la valeur maximale Γmax obtenue et l’intervalle de confiance correspondant 41. Tout d’abord, il est notable de constater que quelque soit la cohorte consid´er´ee, ce n’est qu’`a partir de leur entr´ee dans le dispositif que nous obtenons une valeur de Γ diff´erente de 1, c’est-`a-dire que l’on peut consid´erer un relˆachement de l’hypoth`ese d’ind´ependance conditionnelle et ne pas conclure `a l’absence d’effet du dispositif sur l’emploi salari´e en ´equivalent temps plein. De plus, quelque soit l’ˆage d’entr´ee dans le dispositif, on notera que pour les ann´ees de recours au JEI, Γmax est compris entre 1,8 et 3,3. Nos estimations autorisent donc `a conclure `a l’existence d’un effet sur l’emploi salari´e ETP du dispositif JEI, potentiellement tr`es faible. . . ou au contraire plus du double de celui estim´e avec Γ = 1, si l’on suppose qu’apr`es appariement, l’une des deux entreprises pr´esente au maximum toujours 1,8 fois plus de chances d’ˆetre b´en´eficiaire que l’autre.

\41. Par d´efinition, la borne inf´erieure de cet intervalle de confiance est proche de z´ero. Il nous renseigne cependant de la valeur maximale de l’effet sur l’emploi salari´e total ETP qui est alors atteinte.

<!-- p. 32 -->
<!-- pied-page: 32 -->

Par ailleurs, pour les entreprises qui recourent d`es leur 2e ann´ee d’activit´e pour la premi`ere fois aux aides JEI, les valeurs de Γmax pour les premi`eres ann´ees de b´en´efice sont particuli`erement ´elev´ees. Ainsi, pour rejeter l’existence d’un effet significatif sur l’emploi salari´e ETP les deux premi`eres ann´ees d’aides, il faudrait qu’apr`es appariement, l’une des deux entreprises aient toujours au moins 3 fois plus de chances d’ˆetre b´en´eficiaire que l’entreprise `a laquelle elle est appari´ee. De mˆeme, pour les entreprises qui retardent leur recours au dispositif JEI `a leur 3e ann´ee d’activit´e, Γmax s’´el`eve au cours des deux premi`eres ann´ees d’aides `a 2,6, une valeur plus faible que pr´ec´edemment mais toujours ´elev´ee. `A l’inverse, ces grandeurs diminuent sensiblement trois ans apr`es l’ann´ee de premier recours au dispositif JEI. Pour les entreprises b´en´eficiaires `a partir de leur 2e ou de leur 3e ann´ees d’activit´e, Γmax n’exc`ede plus 2 au bout de 5 ans d’activit´e. Enfin, les valeurs de Γmax obtenues apparaissent par ailleurs d’autant plus ´elev´ees que les entreprises recourent pr´ecocement au dispositif JEI. Ainsi, pour les b´en´eficiaires du dispositif JEI `a partir de leur 4e ann´ee d’activit´e, Γmax n’exc`ede jamais 1,9. Ce constat questionne la robustesse `a l’h´et´erog´en´eit´e inobserv´ee de l’hypoth`ese d’un effet sur l’emploi salari´e du dispositif JEI pour les entreprises qui commencent `a b´en´eficier des aides tardivement. N´eanmoins, il faut aussi souligner que leur nombre diminue, ce qui fragilise bien ´evidemment nos estimations.

Ces diff´erents constats montrent que Γmax varie d’une variable `a l’autre, d’une cohorte `a l’autre ou en fonction de l’horizon temporel consid´er´e, mais qu’un maximum de 1,8 est n´ecessaire pour ne pas infirmer l’existence d’un effet du dispositif JEI sur l’emploi salari´e total en ´equivalent temps-plein quelle que soit la cohorte ou l’horizon temporel. Si Γmax est d’autant moins ´elev´e que l’´echantillon des entreprises consid´er´ees est de taille r´eduite, il faut souligner qu’apr`es deux ann´ees de recours au dispositif, Γmax diminue de telle sorte qu’il apparaˆıt contestable de ne pas retenir a minima une valeur de Γ ´egale `a 2 pour conclure `a la robustesse d’un effet du dispositif JEI sur l’emploi salari´ee total ETP. Cependant, est-il possible d’envisager qu’une caract´eristique inobserv´ee puisse impli-quer de consid´erer une valeur nettement plus ´elev´ee de Γ ? Parce qu’elle est inobserv´ee, l’impact d’une caract´eristique non retenue dans l’appariement sur la probabilit´e de re-cours au dispositif JEI ne peut ˆetre d´etermin´e, mais il nous paraˆıt n´eanmoins n´ecessaire d’offrir au lecteur des ´el´ements ´eclairants sur ce sujet `a partir des caract´eristiques observ´ees.

Pour cela, nous avons estim´e pour chaque cohorte, l’ampleur des rapports de chance (odds ratio) des diff´erentes caract´eristiques observables retenues pour l’appariement. En effet, on rappelle que Γ se d´efinit pr´ecis´ement en consid´erant le rapport de chance :

1 Γ ≤πsi/(1 −πsi)

πsj/(1 −πsj) ≤Γ

o`u πsi et πsj d´esignent respectivement les probabilit´es d’assignation au traitement des entre-prises i et j appari´ees au sein de la paire s. Plus pr´ecis´ement, nos estimations proviennent d’une r´egression logistique du recours au dispositif JEI sur l’ensemble des caract´eristiques, avant appariement, et sont pr´esent´ees dans le tableau 14. Nos r´esultats soulignent que le recours au Cir et/ou aux aides Bpifrance avant l’entr´ee dans le dispositif et la pr´esence d’emploi salari´e sont les caract´eristiques ´economiques, parmi celles retenues, qui sont le plus corr´el´ees avec un recours aux aides. Pour ces variables, les rapports de chance sont sup´erieurs `a deux, mais n’exc`edent pas 4 dans la quasi-totalit´e des cas. Un tel constat n’est pas surprenant, tant le recours aux autres aides `a l’innovation peut conduire, par exemple, `a prendre connaissance du dispositif JEI, tout comme la pr´esence de salari´es au sein de l’entreprise accroˆıt la probabilit´e que certains soient effectivement ´eligibles aux exon´erations de cotisations sociales patronales, et donc celle de recourir `a ces aides. `A l’inverse, exercer une activit´e dans le secteur de la Recherche et du d´eveloppement ne conduirait pas `a de tels ´ecarts des rapports de chance, contrairement `a ce que l’intuition pourrait porter `a croire.

<!-- p. 33 -->
<!-- pied-page: 33 -->

<!-- tableau id=p033-t109 pages=33 -->
Tableau 14 – Rapports de chance

|  | t=2 | Entr´ee `a › t=3 | Entr´ee `a › t=4 | t=5 |
| --- | --- | --- | --- | --- |
| Variables 1re ann´ee |  |  |  |  |
| › Avec emploi salari´e | 2.2 | 0.7 | 0.8 | 0.7 |
| Secteur |  |  |  |  |
| › Programmation informatique | 2.7 | 2.6 | 1.9 | 1.7 |
| ›› Recherche & d´eveloppement | 1.7 | 1.6 | 1.2 | 0.8 |
| ›› Autres | 0.8 | 0.7 | 0.6 | 0.6 |
| ›› Chiffre d’affaires | 0.8 | 0.8 | 0.9 | 0.9 |
| ›› EBE > 0 | 1.1 | 1.2 | 1.4 | 1.5 |
| › Ratio r´esultat d’exploitation | 1.0 | 1.0 | 1.0 | 1.0 |
| Variables `a t-1 |  |  |  |  |
| › Recours au Cir ou aux aides Bpifrance avant | 2.7 | 3.3 | 2.4 | 4.8 |
| ›› Avec emploi salari´e |  | 4.0 | 3.7 | 3.7 |
| ›› Chiffre d’affaires |  | 1.0 | 1.0 | 1.0 |
| ›› EBE > 0 |  | 0.7 | 0.9 | 0.7 |
| › Ratio r´esultat d’exploitation |  | 1.0 | 1.0 | 1.0 |
<!-- /tableau -->

Note : Les cellules gris´ees correspondent aux estimations sup´erieures `a 2.. Source : MESRI, Bpifrance, Insee, calcul des auteurs.

Ces constats nous paraissent sugg´erer qu’une fois appari´ees sur ces caract´eristiques 42, il est envisageable de consid´erer que les ´ecarts de probabilit´e de recours au dispositif JEI entre deux entreprises dˆus `a une caract´eristique inobserv´ee n’exc`edent pas 2. Cette approche empirique ne justifie bien sˆur pas rigoureusement une valeur maximale de Γ « raisonnable » sur laquelle asseoir l’interpr´etation des r´esultats de nos estimations, mais elle nous paraˆıt offrir au lecteur des ´el´ements pour accorder (ou infirmer) qu’un Γ maximal de 2 puisse ˆetre retenu dans la pr´esentation de nos conclusions sur les effets du dispositif JEI sur les diff´erentes grandeurs ´etudi´ees.

## 7.3 Effet sur l’emploi salari´e d´edi´e `a la R&D, le salaire horaire, la masse salariale et le nombre d’heures salari´ees

Les exon´erations de sociales patronales accord´ees aux JEI concernent les emplois d’ing´enieurs-chercheurs, de techniciens, de gestionnaires de projet de recherche et d´evelop-pement, de juristes charg´es de la protection industrielle et des accords de technologie li´es au projet, des personnels charg´es des tests pr´e-concurrentiels et les mandataires sociaux. La diversit´e des activit´es professionnelles ´eligibles au sein d’une entreprise b´en´eficiaire du dispositif JEI pose l´egitimement la question de l’impact des aides accord´ees sur l’emploi des seuls postes d´edi´es « `a la conception ou `a la cr´eation de connaissances, de produits, de

\42. On notera que notre appariement croise par ailleurs ces diff´erentes grandeurs, en retient d’autres et s’assure de la proximit´e des entreprises appari´ees.

<!-- p. 34 -->
<!-- pied-page: 34 -->

proc´ed´es, de m´ethodes ou de syst`emes nouveaux » pour reprendre la d´efinition de l’activit´e des « chercheurs » et des « techniciens travaillant en ´etroite collaboration avec eux » retenue par le d´ecret d’application instituant les exon´erations de cotisations sociales patronales 43. Comme nous l’avons explicit´e dans la partie 3, nous disposons d’une estimation de l’emploi salari´e en ´equivalent temps-plein des postes d’ing´enieurs, cadres techniques et techniciens de chaque entreprise. Cette mesure, que nous d´esignons ci-dessous comme « l’emploi sa-lari´e d´edi´e `a la R&D » vise `a fournir une estimation de l’emploi des « chercheurs » et « techniciens » ´eligibles aux exon´erations de cotisations sociales. Le tableau 15 compare ainsi les r´esultats obtenus pour l’emploi salari´e total et d´edi´e `a la R&D en autorisant la pr´esence d’une caract´eristique inobserv´ee en posant comme pr´ec´edemment Γ = 2 44. Comme pr´ec´edemment, nos estimations mettent ainsi en ´evidence un effet significatif sur l’emploi salari´e ETP d´edi´e `a la R&D pour les JEI les plus pr´ecoces. Celui-ci serait plus faible que l’effet estim´e sur l’emploi salari´e total, mˆeme si l’on notera que cette diff´erence n’est pas toujours significative 45.

\43. d´ecret no 2004-581 du 21 juin 2004 pris en application de l’article 131 de la loi de finances pour 2004 (no 2003-1311 du 30 d´ecembre 2003).

\44. Les r´esultats obtenus en supposant v´erifi´e l’hypoth`ese d’ind´ependance conditionnelle, soit Γ = 1 sont pr´esent´es en annexe au tableau C.1.

\45. Comme pour l’emploi salari´e total ETP, nous avons aussi d´etermin´e la valeur Γmax qui nous conduirait `a infirmer nos conclusions sur l’existence d’un effet significatif sur l’emploi salari´e d´edi´e `a la R&D. Les r´esultats sont pr´esent´es au tableau C.3. Nos estimations autorisent `a conclure `a l’existence d’un effet sur l’emploi salari´e R&D du dispositif JEI, potentiellement tr`es faible ou comme pr´ec´edemment plus du double de celui estim´e avec Γ = 1, mˆeme si l’on suppose qu’apr`es appariement, l’une des deux entreprises pr´esente toujours 1,4 fois plus de chances d’ˆetre b´en´eficiaire que l’autre. Comme dans le cas de l’emploi salari´e total, on constate qu’un relˆachement plus important de l’hypoth`ese d’ind´ependance conditionnelle peut ˆetre obtenue pour les entreprises qui recourent le plus pr´ecocement au dispositif JEI.

<!-- p. 35 -->
<!-- pied-page: 35 -->

<!-- tableau id=p035-t233 pages=35 -->
Tableau 15 – Analyse de sensibilit´e (avec Γ=2) de l’effet du dispositif JEI sur l’emploi salari´e total et d´edi´e `a la R&D en ´equivalent temps-plein

|  |  | Aˆge d’entr´ee |  |
| --- | --- | --- | --- |
|  | 2 | 3 4 | 5 |
| Emploi salari´e ETP |  |  |  |
| Aˆge=2 | [0.52; 1.53] [0.365;1.7] | [−0.04; 0.44] [−0.32; 0.34] [−0.13;0.58] [−0.5;0.55] | [−0.19; 0.5] [−0.4;0.9] |
| Aˆge=3 | [0.92; 2.72] [0.655;3.06] | [0.5; 1.88] [−0.21; 0.66] [0.255;2.205] [−0.41;0.935] | [−0.26; 0.81] [−0.61;1.27] |
| Aˆge=4 | [0.68; 3.1] [0.33;3.545] | [0.76; 2.94] [0.3; 2.06] [0.4;3.475] [−0.1;2.56] | [−0.22; 0.93] [−0.595;1.395] |
| Aˆge=5 | [0.49; 3.46] [0.055;4.04] | [0.63; 3.56] [0.46; 3.02] [0.144;4.24] [−0.1;3.84] | [0.46; 2.34] [−0.065;3.174] |
| Emploi salari´e ETP R&D |  |  |  |
| Aˆge=2 | [0.13; 0.8] [0.035;0.925] | [−0.02; 0.2] [−0.18; 0.21] [−0.1;0.305] [−0.29;0.375] | [0; 0.38] [−0.12;0.5] |
| Aˆge=3 | [0.37; 1.47] [0.215;1.685] | [0.1; 0.92] [−0.19; 0.32] [0;1.12] [−0.325;0.47] | [0; 0.46] [−0.195;0.645] |
| Aˆge=4 | [0.28; 1.58] [0.115;1.88] | [0.3; 1.53] [0; 1.19] [0.07;1.845] [−0.21;1.575] | [−0.07; 0.36] [−0.29;0.635] |
| Aˆge=5 | [0.18; 1.76] [0;2.105] | [0.24; 1.73] [0.08; 1.82] [0;2.135] [−0.195;2.435] | [0.02; 1.2] [−0.17;1.725] |
| Nombre de paires | 500 | 347 232 | 132 |
<!-- /tableau -->

Note : Analyse de sensibilit´e lorsque Γ = 2, en utilisant la statistique de Wilcoxon sign´ee du rang, pour un effet constant et additif, τ, du dispositif JEI sur l’emploi salari´e total et d´edi´e `a la R&D ETP, `a diff´erents ˆages et en fonction de la date d’entr´ee dans le dispositif. Le tableau reporte l’intervalle des valeurs possibles de l’effet estim´e et pour chacun (en dessous) l’intervalle de confiance `a 95% correspondant. Les cellules gris´ees distinguent les effets significativement diff´erents de 0.

Source : MESRI, Bpifrance, Insee, calcul des auteurs.

<!-- p. 36 -->
<!-- pied-page: 36 -->

Cette hausse de l’emploi salari´e en ´equivalent temps-plein s’accompagne-t’elle d’une augmentation du salaire horaire moyen qui n’aurait pas ´et´e observ´ee en l’absence du disposi-tif ? Le tableau 16 pr´esente les r´esultats obtenus sur l’´evolution 46 du salaire horaire moyen, de la masse salariale et du nombre d’heures salari´ees en restreignant notre ´echantillon aux seules entreprises qui emploient au moins un salari´e avant leur entr´ee dans le dispositif.

En ce qui concerne les entreprises qui commencent `a recourir aux exon´erations d`es leur 2e ou 3e ann´ee d’activit´e, nos estimations mettent en ´evidence un effet important sur la masse salariale brute totale d`es leur entr´ee dans le dispositif. Cet effet serait l´eg`erement plus faible la 1re ann´ee de recours avant de stabiliser les ann´ees suivantes 47. Au bout de 5 ans, les entreprises b´en´eficiaires d`es leur 2e ann´ee du dispositif JEI auraient connu une hausse annuelle moyenne de leur masse salariale sup´erieure d’au moins 14% (1.70.25 −1) et d’au plus 58% (1.70.25 −1) `a celle qu’elles auraient eu en l’absence du dispositif. Les r´esultats seraient similaires pour les entreprises b´en´eficiaires `a partir de leur 3e ann´ee (au moins 28% et au plus 62%). Une telle ´evolution peut s’expliquer par une hausse du salaire horaire octroy´e aux salari´es et/ou par une augmentation du nombre d’heures r´emun´er´ees. Nos r´esultats mettent une ´evidence une effet important sur le nombre d’heures salari´ees pour ces entreprises, alors que celui sur le salaire horaire moyen serait non significatif. En ce qui concerne les entreprises qui ne commencent pas `a b´en´eficier des aides du dispositif JEI avant leur 4e ann´ee, les effets estim´es ne sont pas significatifs (l’´echantillon d’entreprises consid´er´ees pour chaque cohorte est de fait r´eduit).

\46. c’est-`a-dire en consid´erant pour chaque variable ∆Yt,1 = Yt Yt−1 −1 et non plus ∆Yt,1 = Yt −Yt−1. Le tableau 16 reporte par ailleurs les estimations sur l’´evolution de l’emploi salari´e total ETP.

\47. bien que ces diff´erences dans le temps ne soient pas significatives.

<!-- p. 37 -->
<!-- pied-page: 37 -->

Tableau 16 – Analyse de sensibilit´e (avec Γ = 2) de l’effet du dispositif JEI sur l’´evolution du salaire horaire moyen, de la masse salariale totale brute, du nombre d’heures salari´ees et de l’emploi ´equivalent temps plein

<!-- tableau id=p037-t127 pages=37 -->
| Aˆge › Entr´ee `a 2 | ans (323 paires) | Emploi salari´e ETP ans (323 paires) | Salaire horaire moyen | Masse salariale | Heures salari´ees |
| --- | --- | --- | --- | --- | --- |
| 2 |  | [0.38; 1.62] [0.145;1.875] | [0; 0.3] [−0.057;0.382] | [0.44; 2.81] [0.097;3.668] | [0.29; 2.22] [0.006;2.81] |
| › 3 |  | [0.68; 2.78] [0.31;3.27] | [−0.02; 0.39] [−0.087;0.505] | [1.03; 5.53] [0.482;7.003] | [0.75; 3.98] [0.316;4.942 |
| › 4 |  | [0.44; 3.19] [−0.03;3.845] | [0.01; 0.48] [−0.069;0.59] | [0.86; 6.55] [0.147;8.297] | [0.49; 4.14] [−0.049;5.424] |
| › 5 |  | [0.44; 3.84] [−0.135;4.73] | [−0.04; 0.5] [−0.136;0.631] | [0.85; 8.68] [0.048;11.317] | [0.49; 5.24] [−0.128;6.984] |
| ›› Entr´ee `a 3 | ans (195 paires) |  |  |  |  |
| › 2 |  | [−0.09; 0.64] [−0.275;0.89] | [−0.04; 0.18] [−0.096;0.249] | [0; 1.44] [−0.273;2.078] | [0.01; 1.06] [−0.206;1.457] |
| ›› 3 |  | [0.6; 2.23] [0.22;2.72] | [0.02; 0.39] [−0.062;0.516] | [1.07; 4.98] [0.415;7.066] | [0.85; 3.58] [0.359;4.74] |
| ›› 4 |  | [0.86; 3.35] [0.33;4.24] | [0.06; 0.56] [−0.053;0.719] | [1.75; 8.08] [0.726;11.674] | [1.21; 5.34] [0.532;6.88] |
| › 5 |  | [0.62; 3.91] [−0.145;4.96] | [0.02; 0.62] [−0.125;0.785] | [1.61; 9.14] [0.219;12.786] | [1.08; 5.97] [0.229;7.53] |
| ›› Entr´ee `a 4 | ans (124 paires) |  |  |  |  |
| ›› 2 |  | [−0.54; 0.46] [−0.87;0.9] | [−0.1; 0.16] [−0.202;0.276] | [−0.5; 0.79] [−1.074;1.37] | [−0.46; 0.69] [−0.869;1.225] |
| › 3 |  | [−0.34; 0.85] [−0.76;1.335] | [−0.08; 0.17] [−0.153;0.266] | [−0.17; 1.69] [−0.737;2.687] | [−0.14; 1.28] [−0.551;2.058] |
| ›› 4 |  | [0.18; 2.2] [−0.435;3.005] | [−0.11; 0.28] [−0.26;0.438] | [0.27; 4.43] [−0.993;6.582] | [0.27; 3.05] [−0.442;4.455] |
| › 5 |  | [0.52; 3.33] [−0.315;4.5] | [0.01; 0.53] [−0.133;0.725] | [0.34; 6.78] [−0.994;9.966] | [0.35; 4.46] [−0.54;6.051] |
| ›› Entr´ee `a 5 | ans (68 paires) |  |  |  |  |
| ›› 2 |  | [−0.24; 0.68] [−0.62;1.29] | [−0.13; 0.14] [−0.343;0.274] | [−0.63; 1.05] [−1.874;1.91] | [−0.76; 0.61] [−1.491;1.497] |
| ›› 3 |  | [−0.29; 1.12] [−1;2.005] | [−0.1; 0.23] [−0.272;0.374] | [−0.81; 2.15] [−2.506;4.535] | [−0.72; 1.21] [−1.871;2.545] |
| › 4 |  | [−0.53; 1.07] [−1.38;2.075] | [−0.07; 0.19] [−0.184;0.324] | [−1.16; 2.62] [−3.995;6.751] | [−1.29; 1.38] [−3.506;3.521] |
| › 5 |  | [0.1; 2.58] [−1.37;3.845] | [−0.08; 0.3] [−0.234;0.5] | [−1.52; 4.72] [−7.306;9.162] | [−0.59; 3.45] [−3.651;6.382] |
<!-- /tableau -->

Note : Analyse de sensibilit´e lorsque Γ = 2, en utilisant la statistique de Wilcoxon sign´ee du rang, pour un effet constant et additif, τ, du dispositif JEI sur l’´evolution du salaire horaire moyen, de la masse salariale totale brute, du nombre d’heures salari´ees et de l’emploi ´equivalent temps plein, `a diff´erents ˆages et en fonction de la date d’entr´ee dans le dispositif. Le tableau reporte l’intervalle des valeurs possibles de l’effet estim´e et pour chacun (en dessous) l’intervalle de confiance `a 95% correspondant. Les cellules gris´ees distinguent les effets significativement diff´erents de 0.

Source : MESRI, Bpifrance, Insee, calcul des auteurs.

<!-- p. 38 -->
<!-- pied-page: 38 -->

## 7.4 L’importance d’un recours continu aux aides et du cumul avec le Cir et les aides Bpifrance

Nos estimations ont mis en ´evidence que le recours aux aides accord´ees par le dispositif JEI implique une hausse de l’emploi salari´e total ETP, mˆeme si l’on autorise la pr´esence d’h´et´erog´en´eit´e inobserv´ee apr`es appariement. Les emplois salari´es cr´e´es (ou pr´eserv´es) seraient en partie d´edi´es `a la recherche et au d´eveloppement. Ces emplois salari´es condui-raient `a une hausse de la masse salariale totale brute vers´ee qui r´esulterait principalement d’un accroissement du nombre d’heures salari´ees et non d’un salaire horaire (moyen) plus ´elev´e. Toutes ces conclusions ne concerneraient cependant que les entreprises qui recourent pr´ecocement, c’est-`a-dire avant leur 4e ann´ee d’activit´e, aux aides du dispositif JEI. En effet, pour les b´en´eficiaires plus tardives, nos estimations ne nous permettent pas de conclure `a l’existence d’un effet significatif sur l’emploi salari´e d`es lors que l’on relˆacherait de mani`ere substantielle (Γ = 2) l’hypoth`ese d’ind´ependance conditionnelle. La taille de plus en plus r´eduite de l’´echantillon des b´en´eficiaires qui entrent tardivement dans le dispositif peut justifier un tel r´esultat. Cependant, la robustesse, `a l’h´et´erog´en´eit´e inobserv´ee, de l’existence d’un effet significatif sur l’emploi salari´e se r´eduit aussi avec le temps quelque soit l’ˆage d’entr´ee dans le dispositif.

L’entr´ee dans le dispositif JEI `a un ˆage donn´e ne s’accompagne pas n´ecessairement d’un recours continu aux aides associ´ees les ann´ees suivantes. Ainsi, un quart des JEI de notre ´echantillon qui commencent `a recourir au dispositif `a partir de leur 2e ann´ee d’activit´e ne l’utiliseraient plus 3 ans apr`es. Un moindre recours aux all`egements et exon´erations fiscales au fil des ann´ees de la part des b´en´eficiaires est de fait constat´e quelque que soit la cohorte consid´er´ee. Son ampleur justifie que l’impact du dispositif mis en ´evidence dans nos estimations puisse se r´eduire avec le temps. Ainsi, si l’on se restreint aux seules b´en´eficiaires qui utiliseront continˆument le dispositif JEI, nos estimations font apparaˆıtre que l’on ne peut rejeter l’existence d’un effet significatif sur l’emploi salari´e total quelque soit l’ann´ee de recours effectif mˆeme en autorisant un relˆachement cons´equent de l’hypo- th`ese d’ind´ependance conditionnelle (cf. tableau 17). Les valeurs de Γmax obtenus sur ces ´echantillons restreints d’entreprises b´en´eficiaires sont en effet tous nettement sup´erieurs `a 2 pour les entreprises qui commencent `a b´en´eficier des aides au cours de leur 2e ou 3e ann´ee d’activit´e. Par construction, cependant, ce constat ne peut ˆetre ´etabli que pour les JEI les plus pr´ecoces. En effet, sur 5 ans, la restriction impos´ee par un recours continu au dispositif ne modifie la structure des ´echantillons utilis´es que pour celles entrant pr´ecocement dans le dispositif. D`es lors, l’absence d’effet sur l’emploi salari´e total ETP pour les b´en´eficiaires les plus tardives n’est donc pas infirmer.

Enfin, les aides octroy´ees par le dispositif JEI suffisent-elles `a comprendre l’impact sur l’emploi salari´e mis en ´evidence ? En effet, les all`egements fiscaux et les exon´erations de cotisations sociales patronales qui lui sont associ´es sont cumulables avec le cr´edit impˆot recherche et les aides Bpifrance (cf. partie 2.2). Comme nous l’avons soulign´e dans la partie 4.2, b´en´eficier du dispositif JEI s’accompagne souvent d’un recours au Cir et/ou aides Bpifrance. D`es lors, si l’appariement effectu´e impose que les montants du Cir et des aides Bpifrance per¸cus avant l’entr´ee dans le dispositif soient similaires entre l’entreprise b´en´eficiaire et l’entreprise non b´en´eficiaire `a laquelle elle est appari´ee 48, il n’est pas exclu que le recours au Cir ou aides Bpifrance se g´en´eralisent parmi les b´en´eficiaires apr`es leur entr´ee dans le dispositif JEI. Ainsi, comme l’illustre le graphique 7, l’entr´ee dans le dispositif JEI s’accompagne pour les entreprises b´en´eficiaires d’un recours plus important au cr´edit impˆot recherche et aux aides Bpifrance. Par exemple, les entreprises b´en´eficiaires `a partir de

\48. voir les graphiques 2e et 2f pour une illustration dans le cas des entreprises b´en´eficiaires du dispositif JEI d`es leur 2e ann´ee d’activit´e.

<!-- p. 39 -->
<!-- pied-page: 39 -->

<!-- tableau id=p039-t216 pages=39 -->
Tableau 17 – Γmax pour l’emploi salari´e total ETP, pour les entreprises continˆument JEI

| Aˆge | Γ max › Entr´ee `a 2 ans (379 ent.) | IC `a Γ max | Effet `a Γ = 1 |
| --- | --- | --- | --- |
| 2 | 3.5 | [0.015 ; 2.260] | 1.060 |
| 3 | 3.9 | [0.035 ; 4.670] | 2.025 |
| 4 | 3.3 | [0.055 ; 5.420] | 2.395 |
| 5 | 3.2 | [0.005 ; 6.595] | 2.715 |
|  | Entr´ee `a 3 ans (287 ent.) |  |  |
| › 2 | 1.1 | [0.000 ; 0.265] | 0.125 |
| › 3 | 2.3 | [0.020 ; 2.360] | 1.080 |
| › 4 | 2.7 | [0.055 ; 4.260] | 1.860 |
| › 5 | 2.4 | [0.075 ; 4.930] | 2.240 |
|  | Entr´ee `a 4 ans (214 ent.) |  |  |
| › 2 | 1.0 | [-0.125 ; 0.145] | 0.000 |
| › 3 | 1.0 | [ 0.010 ; 0.410] | 0.200 |
| › 4 | 1.8 | [ 0.071 ; 2.520] | 1.215 |
| › 5 | 1.9 | [ 0.014 ; 3.910] | 1.740 |
|  | Entr´ee `a 5 ans (132 ent.) |  |  |
| › 2 | 1.0 | [-0.08 ; 0.275] | 0.045 |
| › 3 | 1.0 | [-0.04 ; 0.560] | 0.240 |
| › 4 | 1.0 | [0.00 ; 0.680] | 0.275 |
| 5 | 1.9 | [0.00 ; 3.055] | 1.380 |
<!-- /tableau -->

Note : Analyse de sensibilit´e pour l’intervalle de confiance d’un effet constant et additif, τ, du dispositif JEI sur l’emploi salari´e total ETP, `a diff´erents ˆages et en fonction de la date d’entr´ee dans le dispositif. Lorsque Γ augmente, on autorise un relˆachement plus important de l’hypoth`ese d’ind´ependance conditionnelle, et l’intervalle de confiance s’accroˆıt. Le tableau reporte la valeur Γmax de Γ la plus ´elev´ee qu’il est possible d’obtenir sans que cet intervalle de confiance n’inclut la valeur 0. L’effet estim´e pour Γ = 1 correspond `a l’estimateur de Hodges-Lehman de la statistique de Wilcoxon sign´ee du rang dans le cas de l’hypoth`ese d’ind´ependance conditionnelle.

Source : MESRI, Bpifrance, Insee, calcul des auteurs.

<!-- p. 40 -->
<!-- pied-page: 40 -->

leur 2e ann´ee d’activit´e cumulent au moins deux fois plus souvent le cr´edit impˆot recherche et/ou les aides Bpifrance que les entreprises similaires auxquelles elles ont ´et´e appari´ees, alors mˆeme que ce cumul ´etait identique avant l’entr´ee dans le dispositif JEI. Ce constat impose donc de consid´erer que les effets mis en ´evidence sur l’emploi salari´e total ne sont pas r´eductibles au seul b´en´efice des aides JEI, mais imputables aussi aux autres aides `a l’innovation. Diff´erencier l’ampleur des effets de ces diff´erents dispositifs reste `a mener.

<!-- tableau id=p040-t192 pages=40 -->
Graphique 7 – Recours aux aides R&D apr`es appariement - JEI entrant dans le dispositif `a 2 ans appari´ees avec des non b´en´eficiaires

|  |  |  |
| --- | --- | --- |
| 0 | 2 Temps | 4 |
<!-- /tableau -->

<!-- tableau id=p040-t192-x326 pages=40 -->
|  |  |  |
| --- | --- | --- |
| 0 | 2 Temps | 4 |
<!-- /tableau -->

0.75

0.75

Recours aux aides Bpi

Recours au Cir

0.50

0.50

0.25

0.25

0.00

0.00

Contrôles Traitées

Contrôles Traitées

(a) Recours au Cir (en %)

(b) Recours aux aides BpiFrance (en %)

8 Robustesse des r´esultats

Nos r´esultats sugg`erent que les entreprises qui recourent au dispositif JEI connaˆıtraient notamment une hausse de leur emploi salari´e total ETP `a partir de leur entr´ee dans le dispositif, par rapport `a la situation qu’elle aurait connue en l’absence d’aides. Cette pre-mi`ere conclusion serait par ailleurs robuste `a l’existence d’une caract´eristique qui n’aurait pas ´et´e prise en compte lors de l’appariement avec des entreprises non b´en´eficiaires et qui impacterait n´eanmoins la probabilit´e de b´en´eficier des aides JEI. Ce constat repose sur les r´esultats de l’analyse de sensibilit´e mise en œuvre. Celle-ci est d’autant plus n´ecessaire qu’il apparaˆıt plausible de consid´erer que les variables retenues pour l’appariement ne suffisent pas `a caract´eriser l’ensemble des diff´erences de caract´eristiques socio´economiques entre les entreprises b´en´eficiaires et non b´en´eficiaires.

Un autre groupe de contrˆole peut n´eanmoins ˆetre envisag´e ; les entreprises b´en´eficiaires qui ne rentrent que plus tardivement dans le dispositif. Par exemple, les entreprises qui recourent au dispositif JEI d`es leur 2e ann´ee d’activit´e peuvent ˆetre appari´ees avec des entreprises qui ne deviendront pas b´en´eficiaires avant leur 3e ann´ee. Il semble pertinent de consid´erer que les entreprises de ce nouveau groupe de contrˆole soient plus semblables aux entreprises b´en´eficiaires que les entreprises qui ne recourront jamais au dispositif JEI. Il faut cependant souligner que l’effet ´evalu´e dans ce cas est d’une nature diff´erente : on s’int´eresse en effet alors `a l’impact d’un recours plus pr´ecoce au dispositif. N´eanmoins, la confrontation des r´esultats obtenus la premi`ere ann´ee de recours avec ceux obtenus, avec ce nouveau groupe de contrˆole, nous semble riche d’enseignements sur leur robustesse.

Cependant, quelque soit le groupe de contrˆole retenu, la m´ethodologie mise en œuvre fait l’hypoth`ese d’un effet du dispositif JEI identique pour toutes les entreprises b´en´eficiaires. Ce choix peut se justifier par le faible nombre de salari´es dans les entreprises JEI un an apr`es leur cr´eation 49 qui rend plausible la cr´eation d’un nombre r´eduit et similaire

\49. L’emploi salari´e total de 75% des JEI cr´e´ees `a partir de 2004 n’exc`edent pas trois emplois salari´es en d’emplois salari´es parmi les entreprises b´en´eficiaires 50. De plus, l’hypoth`ese d’un effet identique permet d’´elaborer un cadre d’analyse simple et assure des conclusions facilement communicables. N´eanmoins, il est n´ecessaire de v´erifier si les conclusions ´enonc´ees jusqu’`a pr´esent restent valides si l’on autorise des effets diff´erenci´es du dispositif JEI sur l’emploi salari´e des entreprises b´en´eficiaires. Pour cela, nous nous int´eresserons dans un second temps au nombre minimal d’entreprises b´en´eficiaires pour lesquelles il est raisonnable de conclure que la situation de leur emploi salari´e a ´et´e modifi´ee (sans pr´esager de l’ampleur de ce changement) par les aides dont elles ont b´en´efici´e, ce que Rosenbaum (2010) appelle l’effet attribuable au traitement.

<!-- p. 41 -->
<!-- pied-page: 41 -->

## 8.1 Un autre groupe de contrˆole : les entreprises b´en´eficiaires tardive-ment

Nous pr´esentons tout d’abord les r´esultats obtenus sur l’emploi salari´e total et d´edi´e `a la R&D si l’on applique la mˆeme m´ethodologie et la mˆeme analyse de sensibilit´e mais en utilisant comme groupe de contrˆole pour chaque cohorte d’entreprises b´en´eficiaires, celles qui deviendront JEI plus tardivement. Concr`etement, on s’int´eresse ici aux entre-prises qui entrent dans le dispositif lors de leur 2e et 3e ann´ee d’activit´e. On apparie ainsi les entreprises qui recourent pour la premi`ere fois au dispositif JEI au cours de leur 2e ann´ee `a des entreprises qui ne deviendront pas b´en´eficiaires avant leur 3e ann´ee. De mˆeme, les entreprises JEI seulement `a partir de leur 3e ann´ee sont appari´ees avec des futures JEI. Le groupe de contrˆole utilis´e cette fois sugg`ere que l’impact d’une h´et´erog´e-n´eit´e inobserv´ee sur les diff´erences de probabilit´e de recours au dispositif JEI soit plus faible que pr´ec´edemment. `A l’inverse, une valeur de Γ = 2 peut ˆetre jug´ee trop ´elev´ee pour ´etablir des conclusions quant `a l’impact des aides JEI sur l’emploi. D`es lors, dans cette partie, plusieurs estimations sont propos´ees pour autant de valeurs de Γ. La pre-mi`ere suppose v´erifi´ee l’hypoth`ese d’absence d’h´et´erog´en´eit´e inobserv´ee (Γ = 1), la seconde la relˆache dans une ampleur fix´ee `a Γ = 1.5, et la troisi`eme retient comme auparavant Γ = 2.

Lorsque l’on consid`ere v´erifi´ee l’hypoth`ese d’ind´ependance conditionnelle, nos estima-tions concluent `a un effet sur l’emploi salari´e total ETP au cours des deux premi`eres ann´ees de b´en´efice des aides JEI, compris entre 0,7 et 0,8 emplois (et entre 0,3 et 0,4 pour l’emploi d´edi´e `a la R&D). Si l’on autorise l’existence apr`es appariement d’une caract´eristique inobserv´ee qui diff´erencie toujours les entreprises b´en´eficiaires et non b´en´eficiaires dans leur propension `a recourir au dispositif, nos r´esultats mettent en ´evidence la persistance d’un effet significatif sur l’emploi salari´e total uniquement au cours de la premi`ere ann´ee de recours. Si l’on autorise comme pour l’appariement avec les entreprises non b´en´eficiaires, qu’une caract´eristique inobserv´ee puisse jusqu’`a doubler la probabilit´e de recourir aux aides JEI, nos estimations mettent en ´evidence un effet des aides compris entre 0.2 et 1.2 emplois salari´es ETP et pour les seules entreprises b´en´eficiaires `a partir de leur 2e ann´ee d’activit´e. Cependant, si on limite l’ampleur des diff´erences de probabilit´e de recours `a une valeur plus mod´er´ee (Γ = 1.5) justifi´ee par la plus grande similitude des entreprises apr`es appariement, un effet significatif, compris entre 0.4 et 1.2 emplois ´equivalent temps plein, est observ´e quelque soit l’ann´ee d’entr´ee dans le dispositif. On notera enfin que si ces r´esultats apparaissent plus faibles que ceux obtenus avec le premier groupe de contrˆole (cf. tableau 18), ils ne sont cependant pas statistiquement significativement diff´erents. En conclusion, ces diff´erents constats sugg`erent donc que le dispositif JEI accroˆıtrait bien l’emploi salari´e total au cours de la premi`ere ann´ee de recours des entreprises b´en´eficiaires, l’´ecart observ´e se r´esorbant d`es lors que les autres entreprises b´en´eficient elles-aussi des

ETP (cf. tableau ??)

\50. Par ailleurs, on notera que la statistique de Wilcoxon utilis´ee dans les tests s’appuie moins sur les ´evolutions observ´ees que sur leurs rangs dans les ´echantillons ´etudi´es aides accord´ees. Ce r´esultat intuitif conforte les conclusions obtenues avec le premier groupe de contrˆole sur l’existence d’un effet sur l’emploi salari´e total ETP.

<!-- p. 42 -->
<!-- pied-page: 42 -->

<!-- tableau id=p042-t146 pages=42 -->
Tableau 18 – Analyse de sensibilit´e de l’effet sur l’emploi salari´e ETP apr`es appariement avec les entreprises b´en´eficiaires plus tardivement

| Emploi ETP Emploi R&D ETP › Entr´ee `a 2 ans Entr´ee `a 3 ans | Emploi ETP Emploi R&D ETP › Entr´ee `a 2 ans | Emploi ETP Emploi R&D ETP › Entr´ee `a 3 ans |
| --- | --- | --- |
| Γ = 1 |  |  |
| ˆAge=2 0.695∗∗∗ 0.01 [−0.08;0.14] [0.54;0.86] ˆAge=3 0.69∗∗∗ 0.78∗∗∗ [0.41;0.98] [0.48;1.09] ˆAge=4 0.67∗∗∗ −0.01 [−0.39;0.38] [0.22;1.14] ˆAge=5 −0.395 0.155 [−0.91;0.1] [−0.46;0.77] | 0.31∗∗∗ 0 [−0.04;0] [0.2;0.4] 0.365∗∗∗ 0.265∗∗∗ [0.2;0.54] [0.12;0.43] −0.07 0.11 [−0.29;0.12] [−0.11;0.36] −0.26∗∗ −0.085 [−0.52;0] [−0.41;0.22] |  |
| › Γ = 1.5 |  |  |
| ˆAge=2 [0.39; 1.01] [−0.14; 0.20] [0.22;1.19] [−0.29;0.36] ˆAge=3 [0.16; 1.25] [0.36; 1.24] [−0.14;1.56] [0.04;1.59] ˆAge=4 [−0.74; 0.74] [0.02; 1.34] [−1.16;1.17] [−0.44;1.85] ˆAge=5 [−1.38; 0.57] [−0.75; 1.04] [−1.92;1.13] [−1.44;1.71] | [0.12; 0.49] [0.01;0.6] [0.04; 0.68] [−0.11;0.88] [−0.48; 0.32] [−0.7;0.57] [−0.78; 0.24] [−1.07;0.54] | [−0.08; 0.01] [−0.18;0.12] [0.04; 0.5] [−0.11;0.69] [−0.24; 0.48] [−0.5;0.74] [−0.5; 0.36] [−0.86;0.71] |
| › Γ = 2 |  |  |
| › ˆAge=2 [−0.28; 0.36] [0.18; 1.25] [0;1.435] [−0.43;0.525] ˆAge=3 [−0.22; 1.65] [0.05; 1.58] [−0.535;2] [−0.315;1.955] ˆAge=4 [−1.27; 1.29] [−0.43; 1.84] [−1.715;1.78] [−0.955;2.395] ˆAge=5 [−2.08; 1.29] [−1.42; 1.69] [−2.69;1.94] [−2.155;2.45] | [0; 0.64] [−0.1;0.76] [−0.16; 0.92] [−0.35;1.145] [−0.77; 0.65] [−1.02;0.925] [−1.17; 0.64] [−1.49;1.015] | [−0.18; 0.12] [−0.265;0.24] [−0.11; 0.68] [−0.295;0.915] [−0.48; 0.73] [−0.79;1.055] [−0.85; 0.7] [−1.2;1.12] |
| › Nombre de paires 500 347 | 500 | 347 |
<!-- /tableau -->

Note : Effet du dispositif JEI sur l’emploi salari´e total et d´edi´e `a la R&D ETP, `a diff´erents ˆages et en fonction de la date d’entr´ee dans le dispositif. L’hypoth`ese d’ind´ependance conditionnelle est suppos´ee v´erifi´ee apr`es appariement (Γ = 1). L’effet estim´e correspond `a l’estimateur de Hodges-Lehman de la statistique de Wilcoxon sign´ee du rang d’un test sur un effet additif et constant τ. Le tableau reporte l’estimation obtenue et (en dessous) l’intervalle de confiance `a 95% correspondant. ∗∗∗, ∗∗et ∗pr´ecisent si l’effet est significatif respectivement au seuil de 1%, 5% ou 10%. Analyse de sensibilit´e lorsque Γ = 1.5 et Γ = 2. Dans ce cas, le tableau reporte l’intervalle des valeurs possibles de l’effet estim´e et pour chacun (en dessous) l’intervalle de confiance `a 95% correspondant ; les cellules gris´ees distinguant les effets significativement diff´erents de 0.

Source : MESRI, Bpifrance, Insee, calcul des auteurs.

Comme l’illustre le graphique 8, il ressort cependant que l’effet sur l’emploi salari´e mis en ´evidence avec ce nouveau groupe de contrˆole est lui aussi concomitant `a un recours plus important, des entreprises b´en´eficiaires, au cr´edit impˆot recherche et aux aides Bpifrance `a partir de leur entr´ee dans le dispositif JEI, comme nous l’avions d´ej`a soulign´e avec nos premiers r´esultats. Ce constat est d’autant plus remarquable que ce surcroˆıt de recours aux autres aides s’estompe avec le temps, c’est-`a-dire au fur et `a mesure que les futures b´en´eficiaires deviennent JEI, tout comme l’existence (et la robustesse `a l’analyse de sensibilit´e) d’un effet du dispositif JEI sur l’emploi salari´e. Cette fois encore, il apparaˆıt donc difficile dans les effets sur l’emploi salari´e mis en ´evidence de diff´erencier la part imputable aux seules aides JEI ind´ependamment des autres aides `a l’innovation.

<!-- p. 43 -->
<!-- pied-page: 43 -->

<!-- tableau id=p043-t118 pages=43 -->
Graphique 8 – Recours aux aides R&D apr`es appariement - JEI entrant dans le dispositif `a 2 ans appari´ees avec des futures b´en´eficiaires

|  |  |  |  |  |
| --- | --- | --- | --- | --- |
| 0 | 1 | 2 3 Temps | 4 | 5 |
<!-- /tableau -->

<!-- tableau id=p043-t124 pages=43 -->
|  |  |  |  |  |
| --- | --- | --- | --- | --- |
| 0 | 1 | 2 3 Temps | 4 | 5 |
<!-- /tableau -->

0.3

0.75

Recours aux aides Bpi

Recours au Cir

0.2

0.50

0.1

0.25

0.00

0.0

Contrôles Traitées

Contrôles Traitées

(a) Recours au Cir (en %)

(b) Recours aux aides Bpifrance (en %)

## 8.2 Effet attribuable au traitement

Dans les r´esultats discut´es jusqu’ici, l’hypoth`ese test´ee dans le mod`ele d’analyse de sensibilit´e a toujours ´et´e celle d’un effet constant, c’est-`a-dire identique pour toutes les entreprises b´en´eficiaires 51 (et additif). Ce choix permet une interpr´etation et une commu-nication des r´esultats simplifi´ees mais ne tient pas compte de l’h´et´erog´en´eit´e des situations observ´ees. La d´emarche mise en œuvre pr´ec´edemment n’exclut cependant pas de tester une hypoth`ese plus flexible telle que H0 : τ = τ0, avec τ0 = (τ011, τ0120, τ021, . . .), c’est-`a-dire en consid´erant un effet diff´erent pour toutes les entreprises. Celle-ci pourrait par exemple retenir un effet nul pour les entreprises b´en´eficiaires dont l’emploi salari´e total n’a pas ´evolu´e sur la p´eriode. N´eanmoins, au-del`a de la multiplicit´e des hypoth`eses `a tester, comme le souligne Rosenbaum (2010), il est par ailleurs difficile de comprendre dans un espace qui n’est plus unidimensionnel les intervalles de confiance associ´es et donc l’interpr´etation des r´esultats obtenus.

Pour contourner cette difficult´e, Rosenbaum (2002a) propose plutˆot de s’int´eresser aux effets dits attribuables au traitement qui offre comme nous le verrons une analyse synth´etique de l’existence d’effets que l’on pourrait imputer au dispositif, sans effectuer d’hypoth`ese sur leur ampleur au niveau individuel. Avant de d´etailler plus pr´ecis´ement la m´ethodologie mise en œuvre, nous explicitons tout d’abord la notion d’effet attribuable au traitement introduite par Rosenbaum (2001).

Consid´erons dans un premier temps, comme « succ`es », par exemple, l’observation pour une entreprise donn´ee d’un accroissement de son emploi salari´e. En comparant la proportion de « succ`es » dans le groupe des entreprises b´en´eficiaires `a celle observ´ee dans le groupe des entreprises non b´en´eficiaires auxquelles elles sont appari´ees, il est possible de tester l’hypoth`ese qu’un nombre de succ`es non nul soit attribuable au traitement. Plus pr´ecis´ement, la d´emarche vise `a quantifier le nombre d’entreprises b´en´eficiaires qui, si elles ne pr´esentaient pas de hausses d’emplois, nous auraient conduit `a accepter l’hypoth`ese d’absence d’effet du dispositif. Cette analyse comme nous le verrons peut ˆetre men´ee en consid´erant comme valide l’hypoth`ese d’ind´ependance conditionnelle apr`es appariement,

\51. en distinguant toutefois l’ampleur de l’effet selon la cohorte (telle que d´efinie par l’ˆage de l’entreprise `a son premier recours au dispositif JEI) et l’ann´ee d’utilisation mais aussi en autorisant un relˆachement de cette hypoth`ese dont l’ampleur est d´efinie par le param`etre Γ des mod`eles d’analyse de sensibilit´e. Dans ce premier exemple, dont nous d´etaillons les r´esultats ci-dessous, la d´efinition d’un « succ`es » ne s’appuie sur aucune hypoth`ese sur l’ampleur de l’effet individuel, ce qui nous permet de confronter les r´esultats de cette analyse `a ceux pr´esent´es pr´ec´edemment o`u l’effet du traitement ´etait suppos´e identique et additif pour toutes les entreprises b´en´eficiaires.

<!-- p. 44 -->
<!-- pied-page: 44 -->

N´eanmoins, si cette premi`ere approche nous permet d’introduire la notion d’effet at-tribuable au traitement sur laquelle repose notre analyse, sa d´efinition du « succ`es » reste par trop restrictive puisqu’elle met sur un pied d’´egalit´e toute hausse de l’emploi salari´e quelle qu’en soit son ampleur, notamment ind´ependamment du recours au dispositif par l’entreprise.

En adoptant une autre d´efinition d’un « succ`es », il est possible de lever ces restrictions. Les r´esultats de cette deuxi`eme d´emarche seront d´etaill´ees dans un deuxi`eme temps, mais nous en pr´esentons d’ores et d´ej`a l’intuition. Sch´ematiquement, nous comparons toutes les paires d’entreprises appari´ees, deux `a deux 52, et consid´erons comme « succ`es » la situation o`u l’entreprise qui parmi les quatre 53 pr´esente en quelque sorte « l’´evolution de l’emploi le plus ´elev´e » 54 est une entreprise trait´ee. Dans ce cas, il se peut que cela soit dˆu au traitement ou par chance ; un succ`es est alors dit attribuable au traitement s’il n’aurait pas pu ˆetre comptabilis´e si l’entreprise n’avait pas b´en´efici´e du dispositif JEI. Intuitivement l`a encore, si la fr´equence des « succ`es », s’av`ere sup´erieure `a celle obtenue simplement par l’allocation al´eatoire du traitement au sein de chaque paire (comme dans le cas o`u l’hypoth`ese d’ind´ependance conditionnelle est respect´ee) et en l’absence d’effet, alors il est possible de conclure `a un effet du traitement ; et ce, sans avoir toutefois contraint, comme dans les r´esultats pr´ec´edents, la forme de celui-ci (additif, identique entre toutes les entreprises, etc.). De mˆeme, il est aussi possible de distinguer le nombre de succ`es li´es `a la chance de ceux attribuables au dispositif, c’est-`a-dire plus pr´ecis´ement de d´eterminer le nombre minimal de succ`es observ´es attribuables au traitement que l’on ne peut rejeter par exemple au seuil de 95%.

### 8.2.1 Proportion d’entreprises Jei qui connaissent une hausse de leur emploi salari´e imputable au traitement

Nous consid´erons tout d’abord comme « succ`es » pour l’entreprise une situation o`u l’on observe une hausse de son emploi salari´ee total. Formellement, nous cherchons donc dans cette partie `a ´etudier l’effet du traitement sur une variable dichotomique, Ri qui prend la valeur 1 si l’emploi salari´e ETP croˆıt (∆ETPt,1 > 0) et `a mener l’analyse de sensibilit´e correspondante. Pour cela, il est utile de pr´eciser tout d’abord comment s’interpr`ete un simple tableau de contingence ´elabor´e `a partir de l’´echantillon des entreprises appari´ees en fonction des situations potentielles, c’est-`a-dire des situation avec (rTi) et sans (rCi) recours au dispositif JEI. Le tableau 19 explicite le contenu des cellules du tableau de contingence de la variable de succ`es, R, avec la variable de traitement Z.

Comme le succ`es observ´e Ri peut s’exprimer simplement en fonction des succ`es potentiels en pr´esence et en absence de recours au dispositif, Ri = ZirTi + (1 −Zi)rCi, le tableau 19 peut s’´ecrire :

Ceci pos´e, consid´erons le test de l’hypoth`ese d’absence d’effet du traitement :

H0 : τi = 0, pour tout i = 1 . . . , n

\52. dans notre ´etude. Une d´emarche analogue peut ˆetre impl´ement´ee en consid´erant un nombre plus ´elev´e de paires (voir sur ce point les explications fournies Rosenbaum, 2010, au chapitre 2)

\53. deux b´en´eficiaires et deux non b´en´eficiaires. 54. Nous d´etaillerons dans ce qui suit ce que l’on entend pr´ecis´ement.

<!-- p. 45 -->
<!-- pied-page: 45 -->

<!-- tableau id=p045-t096 pages=45 -->
Tableau 19 – Tableau de contingence en fonction du revenu observ´e et du traitement

|  | ∆ETP > 0 R = 1 i | ∆ETP ≤0 R = 0 i | Total |
| --- | --- | --- | --- |
| Trait´ees Z = 1 i | P Z R i i | P Z (1 −R ) i i | m |
| › Contrˆoles Z = 0 i | P (1 −Z )R i i | P (1 −Z )(1 −R ) i i | n-m |
<!-- /tableau -->

<!-- tableau id=p045-t243 pages=45 -->
Note : Le nombre total d’entreprises de notre ´echantillon, n, correspond `a deux fois le nombre de paires m, soit deux fois le nombre d’entreprises b´en´eficiaires.

|  | ∆ETP > 0 R = 1 i | ∆ETP ≤0 R = 0 i | Total |
| --- | --- | --- | --- |
| Trait´ees Z = 1 i | P Z r i T i | P Z (1 −r ) i T i | m |
| › Contrˆoles Z = 0 i | P (1 −Z )r i Ci | P (1 −Z )(1 −r ) i Ci | n-m |
<!-- /tableau -->

<!-- tableau id=p045-t403 pages=45 -->
Si le traitement n’a pas d’effet, Ri = rCi, i = 1, . . . , n, et donc sous H0, le tableau de contingence correspond `a :

|  | ∆ETP > 0 R = 1 i | ∆ETP ≤0 R = 0 i | Total |
| --- | --- | --- | --- |
| Trait´ees Z = 1 i | P Z r i Ci | P Z (1 −r ) i Ci | m |
| › Contrˆoles Z = 0 i | P (1 −Z )r i Ci | P (1 −Z )(1 −r ) i Ci | n-m |
<!-- /tableau -->

Si l’on suppose que le recours au dispositif par les entreprises de l’´echantillon apr`es appariement est al´eatoire, c’est-`a-dire que l’hypoth`ese d’ind´ependance conditionnelle est v´erifi´ee, alors le tableau de contingence pr´ec´edent d´ecrit les succ`es obtenus apr`es un tirage al´eatoire sans remise de m entreprises trait´ees parmi la population total des n entreprises appari´ees 55. Formellement, sous H0, P ZirCi correspond au nombre total de succ`es de l’´echantillon de taille m tir´e (sans remise) dans une population de taille n, dont on sait qu’elle pr´esente Pn

i=1 1 −rCi « ´echecs ». Plus pr´ecis´ement, sous H0,, P ZirCi correspond donc `a la r´ealisation d’une loi hyperg´eom´etrique dont les param`etres sont connus et `a partir de laquelle nous pouvons tester l’hypoth`ese d’absence d’effet du traitement.

i=1 rCi « succ`es » (Ri = 1) et Pn

Par exemple, si l’on s’int´eresse `a l’´evolution de l’emploi salari´e total ETP la 2e ann´ee, des entreprises qui recourent pour la premi`ere fois au dispositif JEI au cours de leur 2e ann´ee d’activit´e, le tableau de contingence correspondant est :

\55. soit 2m dans le cadre de cette ´etude, puisque que chaque entreprise b´en´eficiaire du dispositif JEI est appari´ee `a une seule entreprise non b´en´eficiaire.

<!-- p. 46 -->
<!-- pied-page: 46 -->

Tableau 20 – Tableau de contingence pour les entre-prises b´en´eficiaires au cours de leur 2e ann´ee d’activit´e, de l’´evolution de l’emploi salari´e total cette mˆeme ann´ee en fonction de leur recours au dispositif JEI

<!-- tableau id=p046-t109 pages=46 -->
|  | ∆ETP > 0 R = 1 i | ∆ETP ≤0 R = 0 i | Total |
| --- | --- | --- | --- |
| Trait´ees Z = 1 i | 451 | 49 | 500 |
| Contrˆoles Z = 0 i | 265 | 235 | 500 |
| Total | 706 | 284 | 1000 |
<!-- /tableau -->

Ainsi, 90% des entreprises b´en´eficiaires pr´esentent une ´evolution (strictement) crois-sante de l’emploi salari´e total ETP entre la 2e et la 1re ann´ee, contre 53% des entre-prises auxquelles elles sont appari´ees. Si l’hypoth`ese H0 d’absence de traitement est vraie, alors la cellule (Zi = 1,Ri = 1) suit une loi hyperg´eom´etrique H(500,0.706,1000), et P(T ≥451) = 1.7 × 10−42. Ce r´esultat nous permet de conclure `a 100(1 −1.7 × 10−42)% qu’il existe des entreprises qui ont vu leur emploi salari´e total ETP croˆıtre du fait du recours au JEI.

Ce premier r´esultat peut n´eanmoins ˆetre compl´et´e en d´eterminant le nombre d’entre-prises b´en´eficiaires (i) qui ont connu une ´evolution croissante de leur emploi, et (ii) qui, si elles n’avaient pas connu une hausse de leur emploi, ne nous auraient pas permis de rejeter l’hypoth`ese d’absence d’effet du traitement. Cette valeur pivot correspond `a la notion d’effet attribuable au traitement explicit´ee par Rosenbaum (2001). Formellement, nous testons l’hypoth`ese H0 : τi = τ0i, avec τ0i ∈{0,1}, c’est-`a-dire l’hypoth`ese d’un effet attribuable au traitement, A, tel que A = A0 = P τ0i.

Ainsi, pour tester par exemple, H0 : A = 200, il suffit d’appliquer la mˆeme d´emarche au tableau de contingence modifi´e (cf. tableau 20). La loi de la statistique de test reste une loi hyperg´eom´etrique, dont les param`etres sont connus mais diff´erents. Dans notre exemple, la P(T ≥251) = 0.74, ce qui nous conduit `a rejeter l’hypoth`ese que A ≥200, ou pour le plus dire autrement d’affirmer qu’au moins 44% (= 200/451) des hausses d’emploi salari´e total ETP observ´ees chez les entreprises b´en´eficiaires soient dˆus au recours au dispositif JEI.

<!-- tableau id=p046-t606 pages=46 -->
Tableau 21 – Tableau de contingence pour tester H0 : A = 200

|  | ∆ETP > 0 R = 1 i | ∆ETP ≤0 R = 0 i | Total |
| --- | --- | --- | --- |
| Trait´ees Z = 1 i | 451-200 | 49-200 | 500 |
| Contrˆoles Z = 0 i | 265 | 235 | 500 |
| Total | 506 | 484 | 1000 |
<!-- /tableau -->

D`es lors, pour d´eterminer la proportion d’effet attribuable au traitement, il suffit de d´eterminer la valeur A qui conduit `a ne plus rejeter l’hypoth`ese nulle d’absence d’effet du traitement. Cette approche peut ˆetre ´etendue au cadre du mod`ele d’analyse de sensibilit´e, en utilisant les bornes de la distribution hyperg´eom´etrique d´efinies par le param`etre Γ, comme dans le cas de la statistique de Wilcoxon sign´ee du rang (nous renvoyons le lecteur int´eress´e `a Rosenbaum (1995)).

<!-- p. 47 -->
<!-- pied-page: 47 -->

Les graphiques 9a et 9b illustrent les r´esultats obtenus pour les entreprises b´en´eficiaires du dispositif JEI `a partir de leur 2e ann´ee d’activit´e, respectivement sous l’hypoth`ese d’ind´ependance conditionnelle et pour Γ = 1.8. Ainsi, sous l’hypoth`ese d’ind´ependance conditionnelle, nous ne pouvons rejeter l’hypoth`ese que moins de 32% des entreprises b´en´eficiaires ont connu une croissance de leur emploi salari´e la 2e ann´ee grˆace aux aides JEI 56. Si l’on relˆache cette hypoth`ese en posant Γ = 2, 16.2% des entreprises b´en´eficiaires auraient connu une croissance de leur emploi salari´e total grˆace au dispositif JEI. Cette proportion se r´eduit cependant avec le temps de recours au dispositif, de telle sorte qu’il n’est plus possible, par exemple, d’attribuer un effet sur l’emploi salari´e la 5e ann´ee si l’on relˆache l’hypoth`ese d’ind´ependance conditionnelle. Des r´esultats similaires sont pr´esent´es pour les autres cohortes et pour des valeurs plus ´elev´ees de Γ (cf. tableau C.4). Ils concluent tous `a l’existence d’une hausse de l’emploi salari´e attribuable au traitement pour une proportion d’entreprises b´en´eficiaires du dispositif JEI, d`es lors qu’elles commencent `a recourir au dispositif. Si ce constat apparaˆıt robuste `a un relˆachement de l’hypoth`ese d’ind´ependance conditionnelle de l’ordre de Γ = 2, il ne saurait masquer que cette proportion diminue avec le temps et un recours tardif au dispositif.

<!-- tableau id=p047-t396 pages=47 -->
Graphique 9 – Proportion d’entreprises JEI, `a partir de leur 2e ann´ee d’activit´e, qui connaissent une hausse de leur emploi salari´e imputable au traitement

|  |  |  |  |
| --- | --- | --- | --- |
| 32 | 25 | 18 | 13 |
| 2 | 3 Âge | 4 | 5 |
<!-- /tableau -->

<!-- tableau id=p047-t396-x322 pages=47 -->
|  |  |  |  |
| --- | --- | --- | --- |
| 16 | 11 |  |  |
| 2 | 3 Âge | 4 | 5 |
<!-- /tableau -->

75

75

% ent. avec ETP croissant

% ent. avec ETP croissant

50

50

25

25

0

0

Contrôles Traitées

Contrôles Traitées

(a) Effet attribuable Γ = 1

(b) Effet attribuable Γ = 2

Comme nous l’avions soulign´e pr´ec´edemment, il est important de noter que les entreprises ne recourent pas n´ecessairement continˆument aux all`egements de cotisations sociales ou aux exon´erations fiscales. La diminution de l’effet avec le temps mis en ´evidence jusqu’ici refl`ete donc aussi en partie le moindre recours avec le temps au dispositif des entreprises b´en´eficiaires. Il est donc essentiel dans la compr´ehension des effets estim´es de s’interroger `a nouveau sur ceux obtenus si l’on se restreint aux seules entreprises qui recourront continˆument au dispositif JEI. Les estimations obtenues sugg`erent cette fois encore que les aides octroy´ees conduisent `a accroˆıtre la proportion d’entreprises qui connaissent une hausse de leur emploi salari´e total ETP, et ce pendant toutes les ann´ees de recours, mˆeme si l’on relˆache l’hypoth`ese d’ind´ependance conditionnelle. Ainsi, par exemple, pour Γ = 2, entre 17% et 11% des JEI `a partir de leur 2e ann´ee connaissent une hausse de leur emploi salari´e

\56. Intuitivement, sur le graphique, il apparaˆıt que « retirer » `a chaque ˆage la proportion attribuable au traitement conduit `a « ´egaliser » les proportions dans le groupe des b´en´eficiaires et des non b´en´eficiaires. L’´ecart restant est bien sˆur d’autant plus important que l’on autorise la pr´esence d’un biais de s´election ´elev´e (c’est-`a-dire lorsque Γ augmente).

<!-- p. 48 -->
<!-- pied-page: 48 -->

qui serait imputable au traitement, selon l’ˆage consid´er´e. Cette proportion se r´eduirait n´eanmoins avec le temps (cf. graphiques 10a et 10b) et avec l’ˆage d’entr´ee dans le dispositif comme le montre le tableau C.5. Au final, ces r´esultats confirment donc un effet positif sur l’emploi salari´e du recours au dispositif JEI, qui perdurerait dans le temps, mais celui-ci ne concernerait qu’une proportion de plus en plus faible d’entreprises b´en´eficiaires au fil des ans. N´eanmoins, cette fois encore, ces conclusions ne sont valides que pour les entreprises qui entrent avant leur 4e ann´ee d’activit´e dans le dispositif JEI.

<!-- tableau id=p048-t209 pages=48 -->
Graphique 10 – Proportion d’entreprises continˆument JEI, `a partir de leur 2e ann´ee d’activit´e, qui connaissent une hausse de leur emploi salari´e imputable au traitement

|  |  |  |
| --- | --- | --- |
| 33 | 25 28 | 26 |
| 2 | 3 4 Âge Contrôles Traitées | 5 |
<!-- /tableau -->

<!-- tableau id=p048-t209-x322 pages=48 -->
|  |  |  |
| --- | --- | --- |
| 17 | 11 14 | 12 |
| 2 | 3 4 Âge Contrôles Traitées | 5 |
<!-- /tableau -->

75

75

% ent. avec ETP croissant

% ent. avec ETP croissant

50

50

25

25

0

0

(a) Effet attribuable Γ = 1

(b) Effet attribuable Γ = 2

### 8.2.2 Existence d’un effet diff´erenci´e du dispositif JEI sur l’emploi salari´e

Comme nous l’´evoquions en introduction de cette partie, le test de robustesse pr´ec´edent ne tient pas compte de l’ampleur de l’accroissement de l’emploi salari´e dans sa comparai-son des r´esultats obtenus par les entreprises b´en´eficiaires et non b´en´eficiaires. Dans cette partie, nous pr´esentons donc la d´emarche et les r´esultats obtenus si l’on adopte la seconde d´efinition ´evoqu´ee en introduction pour caract´eriser un « succ`es ». On appellera « succ`es » toute comparaison de deux paires d’entreprises appari´ees qui d´esigne une entreprise trait´ee comme celle qui parmi les quatre pr´esente « l’´evolution de l’emploi la plus ´elev´ee » 57. Pour pr´eciser la d´emarche impl´ement´ee, nous nous appuierons sur les explications d´etaill´ees par Rosenbaum (2010) dont nous reprenons ici les principaux ´el´ements. Comme pr´ec´edemment, nous consid´ererons, dans un premier temps, l’hypoth`ese d’ind´ependance conditionnelle valide (soit Γ = 1), avant d’´etendre la d´emarche explicit´ee au mod`ele d’analyse de sensibilit´e.

Tout d’abord, il convient de pr´eciser ce que nous entendions par « l’emploi le plus ´elev´e ». Au sein d’une paire s, nous consid´erons la diff´erence entre l’emploi salari´e, par exemple, observ´e pour une entreprise donn´ee, Rsi et la moyenne correspondante ¯Rs = (Rs1 + Rs2)/2, d´enomm´ee dans ce qui suit « r´eponse align´ee » pour reprendre l’appellation introduite par Hodges et Lehmann (1962) 58. Si l’on reprend les notations pour les revenus potentiels introduites `a la partie 6.1, et si l’entreprise 1 est b´en´eficiaire du dispositif JEI, cela revient `a consid´erer, pour une paire s donn´ee, le couple de valeurs suivant :

rTs1 −rTs1 + rCs2

2 , rCs2 −rTs1 + rCs2

(3)

2

\57. Ainsi, contrairement au test pr´ec´edent, un maintien de l’emploi ou un moindre recul grˆace au dispositif JEI est aussi consid´er´e comme un « succ`es ».

\58. L’approche d´etaill´ee par Rosenbaum dans son ouvrage est similaire dans le cas de donn´ees appari´ees deux `a deux `a celle de Rosenbaum (2002b) qui s’appuie non sur les r´eponses align´ees mais sur les moyennes de Walsh.

<!-- p. 49 -->
<!-- pied-page: 49 -->

Avec cette ´ecriture, il apparaˆıt par ailleurs que si l’hypoth`ese d’absence d’effet du traitement est vraie, ce couple de valeurs correspond `a :

rCs1 −rCs1 + rCs2

2 , rCs2 −rCs1 + rCs2

(4)

2

puisqu’alors rTsi = rCsi pour toute entreprise i au sein de chaque paire s.

Lorsque l’on consid`ere deux paires, l’entreprise qui parmi les quatre pr´esente la r´eponse align´ee la plus ´elev´ee est une entreprise dont l’´evolution de l’emploi est sup´erieure `a celle d’une entreprise qui pr´esente par ailleurs des caract´eristiques socio-´economiques similaires. C’est aussi parmi les quatre entreprises celle qui pr´esente le plus grand ´ecart. Avec quelle probabilit´e se peut-il que cette entreprise particuli`ere soit une entreprise b´en´eficiaire du dispositif JEI ? Mˆeme en l’absence d’effet du dispositif, au sein de chaque paire, l’une des deux entreprises pr´esente une valeur positive de r´eponse align´ee, de telle sorte qu’en comparant les entreprises de deux paires, il y avait au total une chance sur deux, en l’absence d’effet du dispositif, pour que l’entreprise particuli`ere que nous avons retenue soit effectivement une entreprise b´en´eficiaire. L’objectif de la d´emarche est donc de pouvoir distinguer et quantifier les « succ`es » dˆus `a l’affectation al´eatoire du traitement de ceux qui sont effectivement caus´es par un effet du dispositif .

Dans ce qui suit, nos d´esignerons le « succ`es » obtenu en comparant deux paires, par la variable Hf = 1 o`u f d´esigne un couple de paires d’entreprises appari´ees (par exemple f = (s1,s3)). Formellement, Rosenbaum (2010) d´efinit le nombre de succ`es A attribuables au traitement comme A = ˜T −˜TC = P

f∈F HCf, o`u HCf correspond au succ`es enregistr´e si aucune entreprise des deux paires consid´er´ees n’avaient b´en´efici´e du traitement, et F l’ensemble des couples de paires possibles (soit (s1,s2), (s1,s3), etc.). Afin d’interpr´eter une telle grandeur, il est pr´ef´erable de la rapporter au nombre total de cas consid´er´es, c’est-`a-dire formellement de s’int´eresser `a A/|F| et de la comparer au nombre de succ`es observ´es soit ˜T/|F|. Cependant, si ˜T peut ˆetre d´etermin´e car les couples de valeur d´efinies par (3) sont observ´ees, tel n’est pas le cas pour ˜TC car la situation en l’absence de traitement n’est pas connue pour l’une des deux entreprises de chaque paire et le couple de valeurs d´efinies en (4) d`es lors non observ´e. Comment contourner cette difficult´e ? Sans entrer dans tous les d´etails, nous explicitons dans ce qui suit les grandes lignes de la d´emarche propos´ee par Rosenbaum (2010).

f∈F Hf −P

Pour cela, Rosenbaum montre tout d’abord que le nombre total de succ`es obtenus en consid´erant tous les couples de paires possibles peut s’exprimer sous la forme d’une statistique sign´ee du rang de Wilcoxon qui s’appuient simplement sur les rangs des ´ecarts `a la moyenne, Rsi −¯Rs 59 des S paires obtenus apr`es appariement (et non sur les r´esultats des S!/ (2!(S −2))! comparaisons possibles de paires deux `a deux distinctes). Sch´emati-quement 60, le calcul du nombre de succ`es en les comparant deux `a deux se ram`ene `a la somme de S variables al´eatoires qui peuvent chacune prendre deux valeurs, 0 ou ˜qs 61, cette derni`ere d´ependant uniquement du rang de la valeur observ´ee Rsi −¯Rs. La valeur 0 est attribu´ee `a la paire, si en son sein, c’est l’entreprise non b´en´eficiaire qui prend la valeur Rsi −¯Rs la plus ´elev´ee. Dans le cas contraire, c’est le rang correspondant `a cette valeur, ˜qs qui lui est affect´e.

Nous supposons v´erifi´ee, dans un premier temps, l’hypoth`ese d’ind´ependance condition-nelle. D`es lors, comme le souligne Rosenbaum, fort du constat pr´ec´edent, la distribution de

\59. dont nous avons donn´e la d´efinition pr´ec´edemment 60. Pour ne pas alourdir notre propos, nous renvoyons le lecteur int´eress´e `a l’expression exacte de cette statistique dans le chapitre correspondant de Rosenbaum (2010)

\61. pour reprendre les notations de Rosenbaum

<!-- p. 50 -->
<!-- pied-page: 50 -->

˜TC s’en d´eduit en remarquant que pour cette statistique, chaque paire, c’est-`a-dire chacune des S variables al´eatoires, peut prendre l’une ou l’autre de ses deux valeurs, avec la mˆeme probabilit´e, 1/2 62. Connaˆıtre cette distribution permet de d´eterminer le quantile tα telle que P( ˜Tc ≤tα) ≥1 −α. Or, Rosenbaum (2010) montre qu’alors :

P(A ≥˜T −tα) ≥1 −α

Comme ˜T −tα est calculable il est possible de d´eterminer une valeur pivot pour laquelle on peut conclure sur un minimum de succ`es obtenus imputables au dispositif avec une confiance de 1 −α %.

Afin de faciliter la compr´ehension de la d´emarche mise en œuvre, nous d´etaillons d`es `a pr´esent les r´esultats obtenus en supposant satisfaite l’hypoth`ese d’ind´ependance condi-tionnelle. Le tableau 22 pr´esente ainsi notre estimation de l’effet attribuable au dispositif JEI sur l’emploi salari´e total en ETP, `a diff´erents ˆages et en fonction de la date d’entr´ee 63. Tout d’abord, il d´etaille le pourcentage de succ`es obtenu en comparant toutes les paires deux `a deux. Par exemple, pour les entreprises qui commencent `a recourir d`es leur 2e ann´ee d’activit´e au dispositif JEI, dans 80% des 124 750 comparaisons possibles, l’entreprise qui pr´esente l’´evolution 64 de l’emploi salari´e total ETP la plus ´elev´ee est une entreprise b´en´eficiaire du dispositif JEI, soit 30 points de pourcentage au-del`a des 50% que l’on aurait pu esp´erer en l’absence de traitement. Parmi ces succ`es, combien peuvent ˆetre cependant ˆetre attribu´es au dispositif JEI ? En l’absence de biais li´e `a une caract´eristique inobserv´ee, comme le montre les r´esultats du tableau 22 lorsque Γ = 1, il n’est pas plausible de consid´erer que moins de 75% de succ`es ne soient pas li´es au dispositif JEI. Plus exactement, nos estimations nous conduisent `a rejeter l’hypoth`ese, au seuil de 95%, que moins de 75% de succ`es ne soient attribuables au dispositif JEI, soit 25 points de pourcentage au del`a des 50% attendus. Ceci laisse `a penser que le dispositif JEI aurait un effet sur la croissance de l’emploi salari´e total de plusieurs entreprises b´en´eficiaires, au cours de leur 2e ann´ee d’activit´e. Celui-ci serait d’ampleur potentiellement diverse, puisque nous n’avons pas contraint dans notre test l’ampleur des effets (par exemple `a ˆetre identique), mais suffisamment fr´equent pour exclure que nombre d’entre elles aurait connu une situation similaire en l’absence du dispositif JEI. Soulignons, cependant, qu’a contrario rien ne nous permet pour autant de conclure qu’ils repr´esentent par exemple plus que 75% des succ`es observ´es.

Les estimations men´ees sur les diff´erentes cohortes d’entreprises b´en´eficiaires mettent toutes en ´evidence une proportion minimale de succ`es attribuables au dispositif JEI, de 10 points de pourcentage sup´erieur aux 50% attendus, d`es lors que les entreprises commencent `a recourir aux aides. Cette proportion serait par ailleurs d’autant plus ´elev´ee que l’entr´ee dans le dispositif serait pr´ecoce. Enfin, nos r´esultats sugg`erent aussi que le pourcentage minimal de succ`es imputables au dispositif JEI d´ecroˆıt pour toutes les cohortes avec le temps.

\62. Ce constat est d’autant plus remarquable que, comme nous l’avons d´ej`a soulign´e dans la partie 6.5, cette statistique pr´esente l’avantage de suivre (asymptotiquement) une loi Normale dont les moments ne d´ependent que des rangs possibles et non des valeurs qui les engendrent. Les valeurs prises par ˜qs ne d´ependent en effet que du nombre de valeurs distinctes entre les paires. Nous renvoyons le lecteur int´eress´e aux extensions pr´esent´ees par Rosenbaum en pr´esence de valeurs identiques.

\63. Les estimations ont ´et´e men´ees en utilisant le package sensitivity2x2xk de Rosenbaum et Small (2015)

\64. entendu au sens de la r´eponse align´ee.

<!-- p. 51 -->
<!-- pied-page: 51 -->

<!-- tableau id=p051-t242 pages=51 -->
Tableau 22 – Effet attribuable au traitement sur une hausse de l’emploi salari´e total ETP pour diff´erentes valeurs de Γ

|  |  | Aˆge d’entr´ee | Aˆge d’entr´ee |  |
| --- | --- | --- | --- | --- |
|  | 2 | 3 | 4 | 5 |
| % de succ`es |  |  |  |  |
| Aˆge=2 | 80 | 41 | 36 | 37 |
| Aˆge=3 | 80 | 76 | 46 | 46 |
| Aˆge=4 | 72 | 75 | 71 | 48 |
| Aˆge=5 | 67 | 70 | 70 | 72 |
| % minimum de succ`es attribuables au traitement (au seuil de 95%) : Γ = 1 |  |  |  |  |
| Aˆge=2 | 75 | n.c. | n.c. | n.c. |
| Aˆge=3 | 75 | 70 | n.c. | n.c. |
| Aˆge=4 | 68 | 70 | 65 | n.c. |
| Aˆge=5 | 62 | 65 | 64 | 63 |
| % minimum de succ`es attribuables au traitement (au seuil de 95%) : Γ = 2 |  |  |  |  |
| Aˆge=2 | 59 | n.c. | n.c. | n.c. |
| Aˆge=3 | 59 | 54 | n.c. | n.c. |
| Aˆge=4 | 51 | 54 | n.c. | n.c. |
| Aˆge=5 | n.c. | n.c. | n.c. | n.c. |
| Nombre de paires | 500 | 347 | 232 | 132 |
<!-- /tableau -->

Note : Part des effets attribuables au dispositif JEI sur l’emploi salari´e total ETP, `a diff´erents ˆages et en fonction de la date d’entr´ee dans le dispositif. Pour chaque couple de paires d’entreprises appari´ees, un succ`es correspond au fait que l’entreprise qui pr´esente la r´eponse align´ee la plus ´elev´ee est une entreprise trait´ee. La part des effets attribuables correspond `a la proportion minimale de succ`es dˆus au dispositif JEI en l’absence de biais li´e `a une caract´eristique inobserv´ee (Γ = 1) ou en relˆachant dans une certaine ampleur (Γ = 2) le respect de cette hypoth`ese. C’est-`a-dire `a la proportion minimale de succ`es que l’on n’aurait pas observ´es si l’entreprise n’avait pas ´et´e b´en´eficiaire du dispositif.

Source : MESRI, Bpifrance, Insee, calcul des auteurs.

<!-- p. 52 -->
<!-- pied-page: 52 -->

Ces premi`eres conclusions corroborent l’existence d’un effet sur l’emploi salari´e total des entreprises b´en´eficiaires, mais si l’on suppose apr`es appariement valide l’hypoth`ese d’absence d’h´et´erog´en´eit´e inobserv´ee. Il est possible cependant de relˆacher cette hypoth`ese avec le mod`ele d’analyse de sensibilit´e propos´e par Rosenbaum d´ej`a explicit´e dans la partie 6.3. En effet, pour s’en convaincre, il suffit de remarquer que la statistique de Wilcoxon sign´ee du rang que nous utilisons dans cette partie peut ˆetre `a nouveau encadr´ee par deux statistiques de Wilcoxon 65, ˜T min et ˜T max qui attribuent `a chacune des deux valeurs possibles pour chaque paire une probabilit´e fonction de Γ. Formellement, si l’on note cmax

Γ,α , la valeur telle que P( ˜T max

Γ ≥cmax

Γ,α ) = α, il vient que :

P(A ≥˜T −cmax

Γ,α ) ≥1 −α

Le tableau 22 pr´esente ainsi les r´esultats de l’analyse de sensibilit´e men´ee sur le pour-centage minimum de succ`es imputables au dispositif, lorsque Γ = 1,5, c’est-`a-dire lorsque l’on autorise, malgr´e l’appariement, l’existence d’une caract´eristique inobserv´ee qui a un impact, mod´er´e, sur la probabilit´e d’ˆetre b´en´eficiaire. Comme attendu, nos estimations mettent en ´evidence un pourcentage de succ`es imputables au dispositif JEI, plus faible que pr´ec´edemment. Il s’av`ere cependant toujours plus ´elev´e pour les entreprises qui entrent pr´ecocement dans le dispositif, c’est-`a-dire au cours de leur 2e ou 3e ann´ee d’activit´e. Pour celles-ci, ce pourcentage est au minimum de 10 points sup´erieur, au cours des deux premi`eres ann´ees d’aides, par rapport `a celui que l’on aurait observ´e en absence d’effet du traitement. S’il n’est pas exclu qu’une part plus importante soit attribuable au traitement, nos estimations conduisent toujours `a rejeter l’hypoth`ese que moins de 10 points de pour-centage suppl´ementaires puissent ˆetre imputables `a 95% au dispositif JEI, mˆeme apr`es avoir relˆach´e l’hypoth`ese d’ind´ependance conditionnelle. Cependant, comme dans le cas o`u Γ = 1, la proportion de succ`es attribuables aux aides JEI d´ecroˆıt dans le temps pour n’ˆetre potentiellement pas sup´erieure `a 2 points de pourcentage la 5e ann´ee d’activit´e par rapport `a la situation qui aurait pr´evalu en l’absence du dispositif. Cette fois, la proportion attribuable au dispositif JEI est faible, mais reste encore positive.

Ces diff´erents constats nous apparaissent `a mˆeme de confirmer l’existence, au moins au cours des deux premi`eres ann´ees de b´en´efice du dispositif et pour les b´en´eficiaires les plus pr´ecoces, d’un effet sur l’emploi salari´e total ETP. Nous ne quantifions pas son ampleur par cette m´ethode. L’effet peut ˆetre faible pour certaines entreprises b´en´eficiaires ou `a l’inverse tr`es ´elev´e pour d’autres. Mais il apparaˆıt difficile de rejeter l’hypoth`ese d’une proportion minimale d’entreprises qui voient leur emploi salari´e s’accroˆıtre parce qu’elles utilisent le dispositif JEI, mˆeme en relˆachant l’hypoth`ese d’ind´ependance conditionnelle. Toutefois, rappelons que cet effet reste ´etroitement corr´el´e `a un recours simultan´e plus important des autres aides `a l’innovation, comme nous l’avons d´ej`a mentionn´e.

9 Conclusion

Mis en place en 2004, le dispositif « Jeune entreprise innovante » permet `a des entre-prises nouvellement cr´e´ees, ind´ependantes et qui r´ealisent des d´epenses de recherche et de d´eveloppement `a hauteur d’au moins 15 % de leurs charges fiscales d´eductibles, de b´en´eficier d’all`egements sociaux et fiscaux au cours de leurs huit premi`eres ann´ees d’existence. Les entreprises b´en´eficiaires sont notamment exon´er´ees de cotisations sociales d’assurances sociales et d’allocations familiales pour les r´emun´erations vers´ees `a des employ´es dont plus de la moiti´e du temps de travail est consacr´ee au projet R&D.

\65. cf. l’in´egalit´e (2) de la partie 6.3

<!-- p. 53 -->
<!-- pied-page: 53 -->

Cette ´etude propose une ´evaluation ex post de l’impact des all`egements re¸cus par les jeunes entreprises innovantes, `a la fois en termes d’emplois et de salaires. En effet, comme le soulignent Gautier et Wolff(2019), ces aides diminuant le coˆut du travail peuvent conduire les entreprises b´en´eficiaires `a accroˆıtre aussi bien leur nombre d’emplois salari´es, que les salaires vers´es. Notre approche m´ethodologique s’appuie sur un appariement des JEI avec des entreprises non b´en´eficiaires de ces aides mais a priori « similaires », afin de contrˆoler du biais de s´election dans le recours `a ce dispositif. L’identification de l’effet causal repose alors sur la validit´e de l’hypoth`ese d’ind´ependance conditionnelle qui pose que « conditionnellement aux caract´eristiques socio´economiques retenues pour l’apparie-ment, recourir au dispositif JEI est seulement li´e au hasard ». Cette hypoth`ese forte se heurte cependant `a l’existence possible d’un biais de s´election qui r´esulterait d’une ca-ract´eristique non observ´ee, conduisant par exemple `a une estimation biais´ee de l’effet causal.

Le mod`ele d’analyse de sensibilit´e propos´e par Rosenbaum (2010, 2007, 2002c) que nous impl´ementons ici consiste justement `a ´evaluer l’impact d’un relˆachement de cette hypoth`ese d’ind´ependance conditionnelle en consid´erant par exemple qu’apr`es appariement l’une des deux entreprises (pas n´ecessairement l’entreprise b´en´eficiaire) a encore deux fois plus de chances recourir au dispositif JEI. Plus pr´ecis´ement, l’approche mise en œuvre ici teste l’hypoth`ese de l’existence d’un effet sur l’emploi (ou le salaire) des all`egements sociaux et fiscaux dont b´en´eficient les JEI et quantifie l’ampleur du biais de s´election inobserv´ee qui conduirait `a disqualifier toute causalit´e dans la corr´elation mise en ´evidence sous l’hypoth`ese d’ind´ependance conditionnelle.

Nos r´esultats font tout d’abord apparaˆıtre qu’il n’est pas possible, pour les entreprises qui recourent pr´ecocement au dispositif JEI, de rejeter l’hypoth`ese d’un effet sur l’emploi salari´e, total ou d´edi´e `a la recherche, mˆeme si l’on consid`ere, qu’apr`es appariement 66, l’une des deux entreprises pr´esente toujours deux fois plus de chances de recourir au dispositif. Ainsi, si l’on pose que l’effet sur l’emploi salari´e est le mˆeme pour toutes les entreprises b´en´eficiaires, il est possible de conclure que les JEI entrant dans le dispositif au cours de leur 2e ou 3e ann´ee d’activit´e pr´esenteraient, `a leur 5e ann´ee d’activit´e, au moins 0,5 (et au plus 3,5) emplois salari´es en ´equivalent temps plein de plus que ce qu’elles auraient eu si elles n’en avaient pas b´en´efici´e (cf. partie 7.1). Comme le montre cet exemple, l’impact du dispositif JEI peut ˆetre faible d`es lors que l’on relˆache d’autant (« deux fois plus de chances ») l’hypoth`ese d’ind´ependance conditionnelle, mais il reste significatif et positif. Plus encore, sans pr´esager de l’ampleur de l’effet ni imposer qu’il soit identique pour toutes les entreprises b´en´eficiaires, nos estimations rejettent l’hypoth`ese que moins de 10% (mais peut-ˆetre pas plus) des JEI qui b´en´eficient des aides `a partir de leur 2e ann´ee d’activit´e, connaˆıtraient une croissance de leur emploi salari´e en ´equivalent temps plein 67, mˆeme si les JEI, par exemple, pr´esentaient apr`es appariement deux fois de chances de recourir au dispositif que les entreprises non b´en´eficiaires. `A l’inverse, un tel biais de s´election exclut de conclure `a l’existence d’un impact sur le salaire horaire moyen, quelque soit l’ˆage `a l’entr´ee dans le dispositif et l’ann´ee consid´er´ee.

Comme le sugg`erent ces quelques r´esultats, notre ´etude met ainsi en ´evidence qu’il existe, pour une proportion potentiellement faible mais significative des entreprises b´en´eficiaires ´evalu´ees, un effet du recours au dispositif JEI sur l’emploi salari´e total et d´edi´e `a la R&D. Cet effet serait d’autant plus cons´equent qu’elles en b´en´eficient rapidement. Cet impact sur l’emploi salari´e conduirait `a une hausse de la masse salariale totale, mais ne s’accompa-gnerait pas d’un effet sur le salaire horaire moyen. Ces constats sont en accord avec les r´esultats de l’´etude de Gautier et Wolff(2019) qui questionnait l’impact du dispositif JEI

\66. et donc toutes choses observ´ees ´egales par ailleurs 67. d`es lors qu’elles sollicitent ces aides (cf. partie 8.2.1)

<!-- p. 54 -->
<!-- pied-page: 54 -->

sur l’ensemble des entreprises b´en´eficiaires au moins une fois entre 2004 et 2012. Notre approche compl`ete cependant leur analyse en plusieurs points. Tout d’abord soulignons que l’approche par l’effet attribuable mise en œuvre ici n’impose aucune forme fonctionnelle `a l’impact du dispositif sur les diff´erentes grandeurs ´evalu´ees (additive, multiplicative ou constante, par exemple), offrant en cela une plus grande robustesse `a nos conclusions. De plus, notre ´evaluation s’appuie explicitement sur les trajectoires en termes d’emploi des entreprises non b´en´eficiaires. Cela permet d’´evaluer l’impact des aides octroy´ees par le dispositif, et non l’effet d’un recours plus pr´ecoce tel que le permet leur comparaison avec les JEI entr´ees plus tardivement dans le dispositif. De plus, si Gautier et Wolffexcluent toute interpr´etation causale de leurs principaux r´esultats 68, notre ´evaluation s’attache au contraire `a quantifier l’incertitude li´ee `a l’existence d’une caract´eristique inobserv´ee sur les hypoth`eses test´ees. Dans notre interpr´etation, nous avons retenu l’´eventualit´e que l’entreprise b´en´eficiaire puisse ˆetre jusqu’`a deux fois plus susceptible de b´en´eficier des all`egements du dispositif JEI que l’entreprise non aid´ee `a laquelle elle est appari´ee. Comme nous l’avons soulign´e dans la partie 7.2, un d´eterminant du recours au dispositif JEI aussi important qu’avoir d´ej`a b´en´efici´e du Cr´edit impˆot recherche ou des aides Bpifrance quadruple la probabilit´e d’ˆetre JEI. Choisir une amplitude moins ´elev´ee du biais de s´elec-tion, mˆeme apr`es appariement, peut ˆetre discut´e, mais une telle comparaison nous paraˆıt offrir au lecteur des ´el´ements de r´eflexion pour infirmer ou conforter les conclusions ´enonc´ees.

Enfin, que l’on accorde ou non une certaine pertinence `a l’ampleur, retenue pour ´etablir nos conclusions, du biais de s´election persistant apr`es appariement, il convient surtout de garder `a l’esprit que nous n’´evaluons pas l’effet de ce dispositif sur les entreprises qui b´en´eficient d’aides d`es leur cr´eation, ou au cours de leur premi`ere ann´ee d’activit´e, c’est-`a-dire environ 75 % des b´en´eficiaires. Par ailleurs, nos estimations r´ev`elent aussi qu’une proportion importante de b´en´eficiaires quittent pr´ecocement le dispositif JEI, et qu’il est difficile de conclure `a l’existence d’un effet lorsque l’entreprise commence `a b´en´eficier des aides tardivement. Enfin, nous avons soulign´e l’importance (et la fr´equence) du recours concomitant au Cr´edit impˆot recherche et aux aides Bpifrance. Tous ces ´el´ements incitent donc `a la prudence pour qui souhaiterait conclure `a un effet propre, p´erenne et g´en´eralis´e `a toutes les entreprises b´en´eficiaires du dispositif sur l’emploi (total ou d´edi´e `a la recherche).

\68. Rappelons que l’analyse restreinte qu’ils m`enent sur les premi`eres entreprises b´en´eficiaires, c’est-`a-dire en 2004, ann´ee d’introduction du dispositif, peut cependant s’interpr´eter comme issue d’une exp´erience naturelle pour ces jeunes entreprises innovantes.

<!-- p. 55 -->
<!-- pied-page: 55 -->

# R´ef´erences

Manuel Adelino, Song Ma et David Robinson : Firm Age, Investment Opportunities,

and Job Creation. The Journal of Finance, 72(3):999–1038, 2017. URL https://doi. org/10.1111/jofi.12495.

D.P. Bertsekas : Linear Network Optimization. Cambridge MA : MIT Press, 1991.

Nicolas Bignon et Marc Simon : Les entreprises en forte croissance. INSEE Premi`ere,

1718, novembre 2018.

Pierre Blanchard, Jean-Pierre Huiban, Antonio Musolesi et Patrick Sevestre : Where

there is a will, there is a way ? assessing the impact of obstacles to innovation. Industrial and Corporate Change, 22, 05 2012.

Antoine Bozio, Delphine Irac et Loriane Py : Impact of Research Tax Credit on R&D

and Innovation : Evidence from the 2008 French Reform. Working Paper 532, Banque de France, 2014. URL http://dx.doi.org/10.2139/ssrn.2544604.

M. Brun et F. Chai : Les PME en forte croissance. Bulletin de la Banque de France, 187,

2012.

Simon Bunel et Benjamin Hadjibeyli : ´Evaluation du cr´edit impˆot innovation. Documents

de travail G2019/12, INSEE, d´ecembre 2019.

M Diane Burton, Michael S Dahl et Olav Sorenson : Do startups create good jobs ?

Draft Manuscript, mars 2016.

Ryan Decker, John Haltiwanger, Ron Jarmin et Javier Miranda : The role of

entrepreneurship in us job creation and economic dynamism. Journal of Economic Perspectives, 28(3):3–24, 2014. URL http://dx.doi.org/10.1257/jep.28.3.3.

Erwan Gautier et Fran¸cois-Charles Wolff : Les aides `a l’innovation ont-elles un effet

sur les salaires et l’emploi des jeunes entreprises innnovantes ? Document de travail non publi´e, 2019.

Bronwyn H Hall et Josh Lerner : The financing of r&d and innovation. In Handbook of

the Economics of Innovation, volume 1, pages 609–639. Elsevier, 2010.

S´ebastien Hall´ep´ee et Antoine Houlou-Garcia : ´Evaluation du dispo-sitif JEI. Rapport, Direction g´en´erale de la comp´etitivit´e, de l’indus-trie et des services, septembre 2012. URL https://www.economie.gouv.fr/ evaluation-dispositif-jeunes-entreprises-innovantes.

John Haltiwanger, Ron S. Jarmin, Robert Kulick et Javier Miranda : High Growth

Young Firms : Contribution to Job, Output, and Productivity Growth. In Measu-ring Entrepreneurial Businesses : Current Knowledge and Challenges, NBER Chapters, chapitre 1, pages 11–62. National Bureau of Economic Research, Inc, septembre 2017.

John Haltiwanger, Ron S Jarmin et Javier Miranda : Who Creates Jobs ? Small versus

Large versus Young. Review of Economics and Statistics, 95(2):347–361, mai 2013. URL https://doi.org/10.1162/REST_a_00288.

Ben B. Hansen et Stephanie Olsen Klopfer : Optimal Full Matching and Related Designs

via Network Flows. Journal of Computational and Graphical Statistics, 15(3):609–627, 2006. URL https://doi.org/10.1198/106186006X137047.

<!-- p. 56 -->
<!-- pied-page: 56 -->

J.L. Hodges et E.L. Lehmann : Rank Methods for Combination of Independent Expe-

riments in Analysis of Variance. The Annals of Mathematical Statistics, 33:482–497, f´evrier 1962. URL https://doi.org/10.1214/aoms/1177704575.

J.L. Hodges et E.L. Lehmann : Estimates of location based on ranks. The Annals of

### Mathematical Statistics, 34(2):598–611, juin 1963. URL https://doi.org/10.1214/ aoms/1177704172.

William R Kerr et Ramana Nanda : Financing innovation. Annual Review of Financial Economics, 7(1):445–462, 2015. URL https://doi.org/10.1146/ annurev-financial-111914-041825.

J.W. Kuhn : The Hungarian method for the assignment problem. Naval Research Logistic

### Quarterly, 2:83–97, 1955. URL https://doi.org/10.1002/nav.3800020109.

E.L. Lehmann : Nonparametrics : Statistical methods based on ranks. San Francisco :

Holden-Day, 1975.

Claire Lelarge : Le dispositif « Jeune entreprise innovante » a dynamis´e les jeunes

entreprises de services de R&D. les 4 pages du SESSI, 45, mai 2008.

Claire Lelarge : Les d´eterminants du comportement d’innovation des entreprises : Facteurs

internes et externes. Th`ese de doctorat, Universit´e de Paris X - Nanterre, 2009.

Maria Luisa Mancusi et Andrea Vezzulli : R&D and credit rationing in SMEs. Economic

### Inquiry, 52(3):1153–1172, 2014. URL https://doi.org/10.1111/ecin.12080.

Adel Moutaabbid : Le dispositif « jei » a b´en´efici´e `a 3 500 entreprises en 2015, essentielle-

ment des secteurs du num´erique et des activit´es scientifiques. Le 4 pages de la DGE, 66, d´ecembre 2016.

Jerzy Neyman : On the application of probability theory to agricultural experiments.

Essay on principles. Section 9. Roczniki Nauk Roiniczych, Tom X:1–51, 1923. R´eimprim´e en anglais dans Statistical Science, 1990, 5, 463-480.

Pierpaolo Parrotta et Dario Pozzoli : The effect of learning by hiring on productivity.

### The RAND Journal of Economics, 43(1):167–185, mars 2012. URL https://doi.org/

### 10.1111/j.1756-2171.2012.00161.x.

Gabriele Pellegrino et Maria Savona : No money, no honey ? financial versus knowledge

and demand constraints on innovation. Research Policy, 46(2):510–521, 2017. URL https://doi.org/10.1016/j.respol.2017.01.001.

Paul R. Rosenbaum : Quantiles in nonrandom samples and obervational studies. Journal

of the American Statistical Association, 90:1424–1431, 1995.

Paul R. Rosenbaum : Effects Attributable to Treatment : Inference in Experiments and

Observational Studies with a Discrete Pivot. Biometrika, 88(1):219–231, mars 2001.

Paul R. Rosenbaum : Attributing effects to treatment in matched observational studies.

Journal of the American Statistical Association, 97(457):183–192, 2002a. URL https: //doi.org/10.1198/016214502753479329.

Paul R. Rosenbaum : Exact Confidence Intervals for Nonconstant Effects by Inverting

the Signed Rank Test. The American Statistician, 57(2):132–138, 2002b. URL https: //doi.org/10.1198/0003130031405.

Paul R. Rosenbaum : Observational Studies. Springer Series in Statistics, 2002c.

<!-- p. 57 -->
<!-- pied-page: 57 -->

Paul R. Rosenbaum : Sensitivity analysis for m-estimates, tests, and confidence intervals

in matched observational studies. Biometrics, 63:456–464, 2007. URL https://doi. org/10.1111/j.1541-0420.2006.00717.x.

Paul R. Rosenbaum : Design of observational studies. Springer Series in Statistics, 2010.

Paul R. Rosenbaum : DOS : Design of Observational Studies, 2018. URL https: //CRAN.R-project.org/package=DOS. R package version 1.0.0.

Paul R. Rosenbaum et Dylan S. Small : sensitivity2x2xk : Sensitivity Analysis for 2x2xk

### Tables in Observational Studies, 2015. URL https://CRAN.R-project.org/package= sensitivity2x2xk. R package version 1.01.

D.B. Rubin : Estimating causal effects of treatments in randomized and non randomized

studies. Journal of Educational Psychology, 66(5):688–701, 1974. URL https://doi. org/10.1037/h0037350.

Jaeyong Song, Paul Almeida et Geraldine Wu : Learning–by–Hiring : When is Mobility

More Likely to Facilitate Interfirm Knowledge Transfer ? Management science, 49 (4):351–365, 2003. URL https://doi.org/10.1287/mnsc.49.4.351.14429.

<!-- p. 58 -->
<!-- pied-page: 58 -->

# Annexes

<!-- p. 59 -->
<!-- pied-page: 59 -->

# Annexe A D´efinition des d´epenses de recherches ´eligibles au CIR

Sont ´eligibles au CIR les activit´es de recherche et de d´eveloppement telles que les activit´es de recherche fondamentale (contribution th´eorique ou exp´erimentale `a la r´esolution de probl`emes techniques) ou appliqu´ee (applications possibles des r´esultats d’une recherche fondamentale ou `a trouver des solutions nouvelles) et les activit´es de d´eveloppement exp´erimental (prototypes ou installations pilotes), quel qu’en soit le domaine. Sont ´eligibles les d´epenses suivantes :

— dotations aux amortissements des biens et bˆatiments affect´ees `a la recherche ; — d´epenses de personnel concernant les chercheurs et techniciens de recherche (le salaire des jeunes docteurs est pris en compte pour le double de son montant pendant 2ans apr`es leur embauche en CDI) ; — r´emun´erations suppl´ementaires des salari´es auteurs d’une invention ; — d´epenses de fonctionnement, fix´ees forfaitairement `a 75 % des dotations aux amor- tissements et 50 % des d´epenses de personnel (200 % pour les d´epenses concernant les jeunes docteurs) ; — d´epenses de recherche externalis´ees, confi´ees `a tout organisme public, universit´e, fondation reconnue d’utilit´e publique, association de la loi de 1901 ayant pour fondateur et membre un organisme de recherche ou une universit´e, d´epenses retenues pour le double de leur montant (`a condition qu’il n’existe pas de lien de d´ependance entre l’organisme et l’entreprise) ; — d´epenses de recherche confi´ees `a des organismes agr´e´es par le minist`ere de la recherche

(limit´ees `a 3 fois le montant total des autres d´epenses de recherche ouvrant droit au

cr´edit d’impˆot) ; — frais de brevets ; — d´epenses de normalisation des produits de l’entreprise (pour 50 % du montant) ; — d´epenses de veille technologique (60 000 e par an maximum) ; — d´epenses de nouvelles collections dans le secteur textile-habillement-cuir.

<!-- p. 60 -->
<!-- pied-page: 60 -->

<!-- tableau id=p060-t232 pages=60 -->
Tableau A.1 – ´Evolution du cr´edit impˆot recherche

| Modalit´es de calcul | Calcul du CIR | Montant Maximal |
| --- | --- | --- |
| Incr´ementale et Volume 0.45 × [RD(t)˘RD(t −1)] + 0.05 × RD(t) 8 Me 2004 2006 0.40 × [RD(t)˘RD(t −1)] + 0.10 × RD(t) 10 Me 2007 0.45 × [RD(t)˘RD(t −1)] + 0.10 × RD(t) 16 Me |  |  |
| Volume 2008 Entreprises ayant d´ej`a eu recours au CIR : - 0.30 × RD(t) si RD(t) ≤100Me - 30M + 0.05 × [RD(t)˘100] si RD(t) >100Me |  |  |

2011 Entreprises ayant d´ej`a eu recours au CIR : - 0.30 × RD(t) si RD(t) ≤100Me - 30M + 0.05 × [RD(t)˘100] si RD(t) > 100Me Entreprises recourant la premi`ere fois au CIR : - 0.40 × RD(t) Entreprises recourant la deuxi`eme fois au CIR : - 0.35 × RD(t)

2013 Toutes les entreprises : - 0.30 × RD(t) si RD(t) ≤100Me - 30M + 0.05 × [RD(t)˘100] si RD(t) > 100Me Pour les PME : - Cr´edit d’impˆot innovation
<!-- /tableau -->

Notes : RD(t) est le montant de d´epenses de recherche ´eligible au CIR en euros. En 2011, les entreprises recourant pour la troisi`eme fois ou plus au cr´edit impˆot recherche ont b´en´efici´e d’un cr´edit d’impˆot de 30 % de leur d´epenses ´eligibles si celles-ci sont inf´erieures `a 100 Millions d’euros et d’un cr´edit d’impˆot de 30 millions d’euros plus 5 % des d´epenses ´eligibles au del`a des 100 millions d’euros.

Source : IPP, Bozio et al. (2014)

<!-- p. 61 -->
<!-- pied-page: 61 -->

# Annexe B Les r´eformes du dispositif JEI

Le dispositif a connu une r´eforme en 2011, qui a diminu´e les exon´erations sociales dont b´en´eficient les JEI via l’introduction

— de la d´egressivit´e de l’all`egement des cotisations sociales patronales de S´ecurit´e

Sociale. Les exon´erations portent sur 100 % des charges patronales les quatre premi`eres ann´ees d’existence de l’entreprise, 75 % la cinqui`eme, 50 % la sixi`eme, 30 % la septi`eme et 10 % la huiti`eme. — d’un plafonnement par ´etablissement des exon´erations d’une JEI qui vaut trois fois

le plafond de la s´ecurit´e sociale (106 056e). — d’un plafonnement par salari´e fix´e `a 4,5 fois le SMIC. La r´eforme de 2011 a ´et´e modifi´ee d`es 2012 afin d’en limiter sa port´ee.

— Le plafonnement par ´etablissement des exon´erations a ´et´e relev´e de 3 `a 5 fois le plafond annuel de la s´ecurit´e sociale. — Les all`egements de cotisations sociales pour les JEI de plus de quatre ont ´et´e augment´es, le taux d’exon´eration est pass´e `a 80 % l’ann´ee 5, 70% l’ann´ee 6, 60 % l’ann´ee 7 et 50 % l’ann´ee 8. — une rectification du r´egime d’exon´erations fiscales dont b´en´eficient les JEI, les

ramenant d’une dur´ee de cinq ans `a une dur´ee de deux ans. Au 1er janvier 2014, les dispositions relatives aux taux d´egressifs ont ´et´e supprim´ees, et l’exon´eration des cotisations sociales patronales s’applique depuis lors `a taux plein tant que la JEI `a moins de 8 ans `a la clˆoture de l’exercice consid´er´e.

<!-- p. 62 -->
<!-- pied-page: 62 -->

# Annexe C R´esultats additionnels

<!-- tableau id=p062-t128 pages=62 -->
Tableau C.1 – Estimation des effets du dispositif JEI sur l’emploi salari´e total et d´edi´e `a la R&D ETP sous l’hypoth`ese d’ind´ependance conditionnelle (Γ = 1)

|  |  | Aˆge d’entr´ee |  |
| --- | --- | --- | --- |
|  | 2 | 3 4 | 5 |
| Emploi salari´e EQTP |  |  |  |
| Aˆge=2 | 1.005∗∗∗ [0.86;1.16] | 0.14∗∗∗ 0 [0.05;0.24] [−0.14;0.12] | 0.045 [−0.08;0.28] |
| Aˆge=3 | 1.77∗∗∗ [1.51;2.04] | 1.14∗∗∗ 0.18∗∗ [0.9;1.38] [0;0.38] | 0.24 [−0.04;0.56] |
| Aˆge=4 | 1.81∗∗∗ [1.47;2.18] | 1.755∗∗∗ 1.115∗∗∗ [1.4;2.14] [0.77;1.51] | 0.275∗ [0;0.68] |
| Aˆge=5 | 1.865∗∗∗ [1.46;2.29] | 1.945∗∗∗ 1.62∗∗∗ [1.47;2.48] [1.1;2.17] | 1.38∗∗∗ [0.83;1.93] |
| Emploi salari´e EQTP R&D |  |  |  |
| Aˆge=2 | 0.44∗∗∗ [0.35;0.52] | 0.005∗∗∗ 0 [0;0.08] [0;0.08] | 0.025∗∗ [0;0.17] |
| Aˆge=3 | 0.87∗∗∗ [0.7;1.02] | 0.485∗∗∗ 0 [0.34;0.62] [0;0.08] | 0.095∗∗ [0;0.34] |
| Aˆge=4 | 0.84∗∗∗ [0.64;1.02] | 0.86∗∗∗ 0.52∗∗∗ [0.64;1.08] [0.3;0.81] | 0.1∗ [0;0.27] |
| Aˆge=5 | 0.87∗∗∗ [0.64;1.09] | 0.905∗∗∗ 0.85∗∗∗ [0.62;1.18] [0.5;1.27] | 0.495∗∗∗ [0.22;0.91] |
| Nombre de paires | 500 | 347 232 | 132 |
<!-- /tableau -->

Note : Effet du dispositif JEI sur l’emploi salari´e total et d´edi´e `a la R&D ETP, `a diff´erents ˆages et en fonction de la date d’entr´ee dans le dispositif. L’hypoth`ese d’ind´ependance conditionnelle est suppos´ee v´erifi´ee apr`es appariement (Γ = 1). L’effet estim´e correspond `a l’estimateur de Hodges-Lehman de la statistique de Wilcoxon sign´ee du rang d’un test sur un effet additif et constant τ. Le tableau reporte l’estimation obtenue et (en dessous) l’intervalle de confiance `a 95% correspondant. ∗∗∗, ∗∗et ∗pr´ecisent si l’effet est significatif respectivement au seuil de 1%, 5% ou 10%.

Source : MESRI, Bpifrance, Insee, calcul des auteurs.

<!-- p. 63 -->
<!-- pied-page: 63 -->

Tableau C.2 – Estimation des effets du dispositif JEI sur l’´evolution du salaire horaire moyen, de la masse salariale totale brute, du nombre d’heures salari´ees et de l’emploi ´equivalent temps plein sous l’hypoth`ese d’ind´ependance conditionnelle (Γ = 1)

<!-- tableau id=p063-t186 pages=63 -->
| Aˆge | ETP | Salh | Sal | Nbh |
| --- | --- | --- | --- | --- |
| Entr´ee `a 2 ans |  |  |  |  |
| › 2 | 0.995∗∗∗ | 0.127∗∗∗ | 1.413∗∗∗ | 1.105∗∗∗ |
| ›› 3 | [0.76;1.22] 1.66∗∗∗ | [0.08;0.18] 0.166∗∗∗ | [1.02;1.88] 2.808∗∗∗ | [0.78;1.47] 2.063∗∗∗ |
| ›› 4 | [1.3;2.04] 1.71∗∗∗ | [0.1;0.24] 0.227∗∗∗ | [2.07;3.7] 3.022∗∗∗ | [1.53;2.67] 2.013∗∗∗ |
| › 5 | [1.23;2.23] 2∗∗∗ [1.42;2.62] | [0.14;0.32] 0.211∗∗∗ [0.12;0.31] | [2.13;4.17] 3.363∗∗∗ [2.24;5.01] | [1.42;2.68] 2.247∗∗∗ [1.55;3.08] |
| Entr´ee `a 3 ans |  |  |  |  |
| › 2 | 0.25∗∗∗ | 0.059∗∗ | 0.575∗∗∗ | 0.461∗∗∗ |
| › 3 | [0.09;0.43] 1.37∗∗∗ | [0.01;0.11] 0.183∗∗∗ | [0.29;0.92] 2.513∗∗∗ | [0.24;0.71] 1.938∗∗∗ |
| ›› 4 | [1;1.75] 1.965∗∗∗ | [0.1;0.27] 0.298∗∗∗ | [1.76;3.46] 4.078∗∗∗ | [1.38;2.61] 2.821∗∗∗ |
| › 5 | [1.43;2.56] 2.135∗∗∗ [1.42;2.95] | [0.18;0.42] 0.311∗∗∗ [0.17;0.46] | [2.85;5.62] 4.608∗∗∗ [3.04;6.48] | [1.98;3.84] 3.152∗∗∗ [2.07;4.49] |
| Entr´ee `a 4 ans |  |  |  |  |
| › 2 | −0.075 [−0.36;0.22] | 0.015 [−0.05;0.1] | 0.137 [−0.23;0.51] | 0.067 [−0.25;0.42] |
| ›› 3 | 0.23 | 0.037 | 0.667∗∗∗ | 0.489∗∗ |
| › | [−0.1;0.6] | [−0.03;0.11] | [0.17;1.24] | [0.1;0.92] |
| ›› 4 | 1.158∗∗∗ | 0.074 | 2.165∗∗∗ | 1.445∗∗∗ |
| › 5 | [0.57;1.77] 1.78∗∗∗ [1;2.63] | [−0.04;0.18] 0.262∗∗∗ [0.11;0.42] | [0.95;3.48] 2.867∗∗∗ [1.12;4.97] | [0.71;2.35] 1.912∗∗∗ [0.87;3.43] |
| Entr´ee `a 5 ans |  |  |  |  |
| › 2 | 0.152 | 0.019 | 0.249 | 0.018 |
|  | [−0.18;0.57] | [−0.09;0.12] | [−0.41;0.91] | [−0.61;0.49] |
| › 3 | 0.39 | 0.065 | 0.526 | 0.241 |
|  | [−0.17;0.98] | [−0.07;0.19] | [−0.5;1.76] | [−0.5;1.01] |
| › 4 | 0.275 | 0.057 | 0.583 | 0.114 |
| › 5 | [−0.38;0.92] 1.377∗∗ [0.38;2.33] | [−0.05;0.16] 0.096 [−0.05;0.27] | [−0.75;2.15] 1.439 [−0.84;3.81] | [−0.94;1.17] 1.366∗ [−0.12;3.06] |
<!-- /tableau -->

Note : Effet du dispositif JEI sur l’´evolution de l’emploi salari´e total (ETP), du salaire horaire moyen (Salh), de la masse salariale brute totale (Sal) et du nombre d’heures salari´ees (Nbh) `a diff´erents ˆages et en fonction de la date d’entr´ee dans le dispositif. L’hypoth`ese d’ind´ependance conditionnelle est suppos´ee v´erifi´ee apr`es appariement (Γ = 1). L’effet estim´e correspond `a l’estimateur de Hodges-Lehman de la statistique de Wilcoxon sign´ee du rang d’un test sur un effet additif et constant τ. Le tableau reporte l’estimation obtenue et (en dessous) l’intervalle de confiance `a 95% correspondant. ∗∗∗, ∗∗et ∗pr´ecisent si l’effet est significatif respectivement au seuil de 1%, 5% ou 10%.

Source : MESRI, Bpifrance, Insee, calcul des auteurs.

<!-- p. 64 -->
<!-- pied-page: 64 -->

<!-- tableau id=p064-t188 pages=64 -->
Tableau C.3 – Γmax pour l’emploi salari´e R&D ETP

| Aˆge | Γ IC `a Γ max max › Entr´ee `a 2 ans | Effet `a Γ = 1 |
| --- | --- | --- |
| 2 | 2.4 [0 ; 1.030] | 0.44 |
| 3 | 2.8 [0 ; 2.050] | 0.87 |
| 4 | 2.4 [0 ; 2.125] | 0.84 |
| 5 | 2.0 [0 ; 2.105] | 0.87 |
|  | Entr´ee `a 3 ans |  |
| › 2 | 1.1 [0 ; 0.100] | 0.005 |
| › 3 | 1.9 [0 ; 1.075] | 0.485 |
| › 4 | 2.3 [0 ; 2.010] | 0.860 |
| › 5 | 2.0 [0 ; 2.135] | 0.905 |
|  | Entr´ee `a 4 ans |  |
| › 2 | 1.0 [0.00 ; 0.075] | 0.00 |
| › 3 | 1.0 [0.00 ; 0.085] | 0.00 |
| › 4 | 1.4 [0.03 ; 1.130] | 0.52 |
| › 5 | 1.6 [0.00 ; 1.995] | 0.85 |
|  | Entr´ee `a 5 ans |  |
| › 2 | 1.0 [0 ; 0.170] | 0.025 |
| › 3 | 1.0 [0 ; 0.335] | 0.095 |
| › 4 | 1.0 [0 ; 0.270] | 0.100 |
| 5 | 1.4 [0 ; 1.250] | 0.495 |
<!-- /tableau -->

Note : Analyse de sensibilit´e pour l’intervalle de confiance d’un effet constant et additif, τ, du dispositif JEI sur l’emploi salari´e d´edi´e `a la R&D ETP, `a diff´erents ˆages et en fonction de la date d’entr´ee dans le dispositif. Lorsque Γ augmente, on autorise un relˆachement plus important de l’hypoth`ese d’ind´ependance conditionnelle, et l’intervalle de confiance s’accroˆıt. Le tableau reporte la valeur Γmax de Γ la plus ´elev´ee qu’il est possible d’obtenir sans que cet intervalle de confiance n’inclut la valeur 0. L’effet estim´e pour Γ = 1 correspond `a l’estimateur de Hodges-Lehman de la statistique de Wilcoxon sign´ee du rang dans le cas de l’hypoth`ese d’ind´ependance conditionnelle.

Source : MESRI, Bpifrance, Insee, calcul des auteurs.

<!-- p. 65 -->
<!-- pied-page: 65 -->

<!-- tableau id=p065-t165 pages=65 -->
Tableau C.4 – Analyse de sensibilit´e de la proportion, attribuable au traitement, des entreprises trait´ees qui connaissent une hausse de l’emploi salari´e total ETP, pour diff´erentes valeurs de Γ

| Γ | t=2 | t=3 | t=4 | t=5 |
| --- | --- | --- | --- | --- |
| Entr´ee `a 2 ans |  |  |  |  |
| % d’ent. avec hausse d’emploi (trait´ees, contrˆoles) % attribuable au traitement pour les trait´ees | (90,53) | (90,59) | (84,60) | (76,58) |
| 1.0 | 35 | 28 | 21 | 17 |
| 1.4 | 26 | 20 | 13 | 7 |
| 2.0 | 18 | 12 | 5 | n.s. |
| 2.4 | 14 | 9 | 1 | n.s. |
| 3.0 | 10 | 5 | n.s. | n.s. |
| Entr´ee `a 3 ans |  |  |  |  |
| % d’ent. avec hausse d’emploi (trait´ees, contrˆoles) % attribuable au traitement pour les trait´ees | (70,69) | (94,73) | (94,69) | (87,63) |
| 1.0 | n.s. | 16 | 20 | 20 |
| 1.4 | n.s. | 10 | 14 | 12 |
| 2.0 | n.s. | 6 | 8 | 5 |
| 2.4 | n.s. | 3 | 6 | 2 |
| 3.0 | n.s. | 1 | 3 | n.s. |
| Entr´ee `a 4 ans |  |  |  |  |
| % d’ent. avec hausse d’emploi (trait´ees, contrˆoles) % attribuable au traitement pour les trait´ees | (63,66) | (78,78) | (95,77) | (91,69) |
| 1.0 | n.s. | n.s. | 11 | 16 |
| 1.4 | n.s. | n.s. | 7 | 9 |
| 2.0 | n.s. | n.s. | 3 | 4 |
| 2.4 | n.s. | n.s. | 1 | 2 |
| 3.0 | n.s. | n.s. | n.s. | n.s. |
| Entr´ee `a 5 ans |  |  |  |  |
| % d’ent. avec hausse d’emploi (trait´ees, contrˆoles) % attribuable au traitement pour les trait´ees | (61,64) | (69,72) | (83,83) | (95,77) |
| 1.0 | n.s. | n.s. | n.s. | 10 |
| 1.4 | n.s. | n.s. | n.s. | 6 |
| 2.0 | n.s. | n.s. | n.s. | 2 |
| 2.4 | n.s. | n.s. | n.s. | 1 |
| 3.0 | n.s. | n.s. | n.s. | n.s. |
<!-- /tableau -->

Lecture : Parmi les entreprises de notre ´echantillon qui recourent pour la premi`ere fois au dispositif JEI leur 2e ann´ee activit´e, 90 % connaissent une hausse de leur emploi salari´e ETP total cette mˆeme ann´ee, contre 53 % des entreprises auxquelles elles sont appari´ees. De plus, il n’est pas possible de rejeter l’hypoth`ese (au seuil de 5 %) que moins de 35 % des 90 % de hausses constat´ees soient attribuables au traitement si l’on suppose v´erifi´ee l’hypoth`ese d’ind´ependance conditionnelle (Γ = 1). De mˆeme, si l’on autorise un relˆachement de cette hypoth`ese d’ind´ependance conditionnelle avec Γ = 3, il est exclu que moins de 10 % des hausses soient attribuables au traitement.

Source : MESRI, Bpifrance, Insee, calcul des auteurs.

<!-- p. 66 -->
<!-- pied-page: 66 -->

Tableau C.5 – Analyse de sensibilit´e de la proportion, attribuable au traitement, des entreprises continˆument trait´ees qui connaissent une hausse de l’emploi salari´e total ETP, pour diff´erentes valeurs de Γ

<!-- tableau id=p066-t165 pages=66 -->
| Γ | t=2 | t=3 | t=4 | t=5 |
| --- | --- | --- | --- | --- |
| Entr´ee `a 2 ans |  |  |  |  |
| % d’ent. avec hausse d’emploi (trait´ees, contrˆoles) % attribuable au traitement pour les trait´ees | (92,52) | (93,59) | (91,60) | (90,57) |
| 1.0 | 36 | 30 | 27 | 29 |
| 1.4 | 27 | 22 | 19 | 21 |
| 2.0 | 19 | 15 | 12 | 13 |
| 2.4 | 15 | 12 | 9 | 9 |
| 3.0 | 11 | 8 | 5 | 6 |
| Entr´ee `a 3 ans |  |  |  |  |
| % d’ent. avec hausse d’emploi (trait´ees, contrˆoles) % attribuable au traitement pour les trait´ees | (72,70) | (95,73) | (97,69) | (94,64) |
| 1.0 | n.s. | 16 | 22 | 24 |
| 1.4 | n.s. | 11 | 16 | 17 |
| 2.0 | n.s. | 6 | 10 | 10 |
| 2.4 | n.s. | 4 | 8 | 8 |
| 3.0 | n.s. | 2 | 5 | 5 |
| Entr´ee `a 4 ans |  |  |  |  |
| % d’ent. avec hausse d’emploi (trait´ees, contrˆoles) % attribuable au traitement pour les trait´ees | (64,65) | (80,79) | (96,79) | (95,71) |
| 1.0 | n.s. | n.s. | 10 | 17 |
| 1.4 | n.s. | n.s. | 6 | 11 |
| 2.0 | n.s. | n.s. | 2 | 6 |
| 2.4 | n.s. | n.s. | 1 | 4 |
| 3.0 | n.s. | n.s. | n.s. | 2 |
| Entr´ee `a 5 ans |  |  |  |  |
| % d’ent. avec hausse d’emploi (trait´ees, contrˆoles) % attribuable au traitement pour les trait´ees | (61,64) | (69,72) | (83,83) | (95,77) |
| 1.0 | n.s. | n.s. | n.s. | 10 |
| 1.4 | n.s. | n.s. | n.s. | 6 |
| 2.0 | n.s. | n.s. | n.s. | 2 |
| 2.4 | n.s. | n.s. | n.s. | 1 |
| 3.0 | n.s. | n.s. | n.s. | n.s. |
<!-- /tableau -->

Lecture : Parmi les entreprises de notre ´echantillon qui recourent pour la premi`ere fois au dispositif JEI leur 2e ann´ee activit´e, 92 % connaissent une hausse de leur emploi salari´e ETP total cette mˆeme ann´ee, contre 52 % des entreprises auxquelles elles sont appari´ees. De plus, il n’est pas possible de rejeter l’hypoth`ese (au seuil de 5 %) que moins de 36 % des 92 % de hausses constat´ees soient attribuables au traitement si l’on suppose v´erifi´ee l’hypoth`ese d’ind´ependance conditionnelle (Γ = 1). De mˆeme, si l’on autorise un relˆachement de cette hypoth`ese d’ind´ependance conditionnelle avec Γ = 3, il est exclu que moins de 11 % des hausses soient attribuables au traitement.

Source : MESRI, Bpifrance, Insee, calcul des auteurs.
