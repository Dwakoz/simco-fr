# Les Français de SimCompanies — site public gratuit (GitHub Pages)

Une page : classement des joueurs français (format SimcoTools) + encart « nouvelles du jour » écrit par l'IA.
Chaque jour, GitHub exécute `scripts/update.py` (récupère les données SimcoTools, 1 requête/s, écrit les actus avec Claude) puis republie le site.

## Mise en ligne (une seule fois)

1. Crée un compte sur https://github.com puis un dépôt **public** nommé `simco-fr` (bouton « New repository », rien à cocher d'autre).
2. Dans un terminal (PowerShell ou cmd), dans ce dossier (`SimCo Project\simco-fr`) :
   ```
   mkdir .github\workflows
   copy workflow-a-copier\maj.yml .github\workflows\maj.yml
   git init -b main
   git add -A
   git commit -m "Premier envoi"
   git remote add origin https://github.com/TON_PSEUDO/simco-fr.git
   git push -u origin main
   ```
   (Les deux premières lignes créent le dossier caché `.github` avec le planning quotidien : je ne peux pas l'écrire moi-même sur ton PC.)
3. Sur GitHub : **Settings → Pages → Source : « GitHub Actions »**.
4. Clé API pour l'IA : crée-en une sur https://console.anthropic.com (compte API payant, distinct de ton abonnement Claude), puis sur GitHub **Settings → Secrets and variables → Actions → New repository secret** : nom `ANTHROPIC_API_KEY`, valeur = ta clé. Sans clé, le site fonctionne avec un texte automatique (sans IA).
5. Onglet **Actions → « Mise à jour quotidienne » → Run workflow**, coche **« Importer les entreprises pays = France »**, puis lance. 2 à 5 minutes.
6. Ton site : `https://TON_PSEUDO.github.io/simco-fr/`

## Au quotidien
- Mise à jour automatique chaque jour vers 7h (heure française). Si SimcoTools n'a pas encore de nouvelles données, le script attend le lendemain.
- **Ajouter une entreprise** (pas référencée en France) : édite `ajouts.txt` sur GitHub (icône crayon), une ligne `0;Nom exact` (0 = Magnats, 1 = Entrepreneurs) ou `0;identifiant`. Le site se met à jour tout seul à l'enregistrement.
- **Retirer une entreprise** : supprime-la dans `joueurs.json` (et dans `ajouts.txt` si tu l'y avais mise).
- La liste est figée : elle ne change que si tu relances l'import « pays = France » ou si tu édites ces fichiers.

## Points à savoir
- L'IA ne reçoit que des chiffres déjà calculés (plus fortes évolutions valeur, rang EVA, immobilier, brevets, niveaux, obligations, classement). Elle ne peut pas inventer de causes.
- Les « écarts » viennent de SimcoTools (variation depuis le classement précédent).
- Coût IA : quelques centimes par mois avec le modèle par défaut (`claude-haiku-5-5`, modifiable via la variable `ANTHROPIC_MODEL`).
- Site non affilié à SimCompanies ; SimcoTools est crédité en pied de page.
