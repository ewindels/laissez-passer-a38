"""Motifs de libellés et d'en-têtes lus par l'inférence des totaux (`totaux.py`)."""

import re

MOYENNE = re.compile(r"(?i)\bmoyen|\bratio\b|co[ûu]t\s+unitaire")  # colonne non additive : son total n'est pas une somme
UNITAIRE = re.compile(r"(?i)co[ûu]t\s+(?:moyen|par\b|de\s+la\s+journ)|co[ûu]t\s*/|€\s*(?:\(CP\)\s*)?/|/\s*(?:m²|tep|ETPT)|(?:montant|subvention)\s+(?:m\s?aximum|minimum)\b|par\s+euro\b|%\s*variation")  # dans tout le chemin d'en-tête
INCLUS = re.compile(r"(?i)\(\s*inclus(?:es?)?\b")
RATIO = re.compile(r"(?i)\ben %|\[%\]|\(%\)")
TOTAL_CAT = re.compile(r"(?i)^(?:sous(?:\s*[-–—]\s*|\s+)|s/)?total\s+(?:des?\s+|du\s+|de\s+la\s+|d['’])?(.+)$")
SOUS_TOTAL = re.compile(r"(?i)^(sous(?:\s*[-–—]\s*|\s+)|s/)tota(l|ux)")
REFERENCE = re.compile(r"(?:LFI|LFR|PLF)\b")
FORMULE = re.compile(r"\[\d+\](?:\s*\+\s*\[\d+\])+")
REPERE = re.compile(r"\[(\d+)\]")
ECART = re.compile(r"(?i)\b[ée]carts?\b")  # un total d'écarts n'est pas une somme
NIVEAUX = {"sous-totaux-implicites", "paires", "niveau-imprime", "nomenclature-a-niveaux-complets"}  # repli d'une colonne
TOP_CODE = re.compile(r"^\d{2,3}(?:\s*$|\s*[–—/]\s|\s+[^\d.\-])")
PLAGE_ANNEES = re.compile(r"\b((?:19|20)\d{2})\s*(?:[-–—]|à)\s*((?:19|20)\d{2})\b")
ANNEE_LIGNE = re.compile(r"^((?:19|20)\d{2})(?:\s|$|[*†(])")
DIFF_LIBELLE = re.compile(r"\((?:[IVX]+|[A-Z])\s*[-–—]\s*(?:[IVX]+|[A-Z])\)")
COUPE = re.compile(r"(?:[,(]|\b(?:et|ou|de|des|du|à|aux|sur|en|par|pour|les?|la))\s*$")  # libellé qui continue à la rangée suivante
FORMULE_RESULTAT = re.compile(r"\([A-Z]\s*=\s*[A-Z]\s*[-+–—]")
TITRE_BUDGET = re.compile(r"^[2-7]\s*[–—-]\s+D[ée]penses\b")
