# Mises à jour manuelles

Les sources automatisées (Inter Gestion, Mon Petit Placement) se lancent seules :
`mise run ingest:inter-gestion` et `mise run ingest:mon-petit-placement`.
Le reste demande une action à la main.

## Chaque mois

- [ ] **Abeille** : télécharger le relevé de situation depuis l'espace client,
      le déposer dans `data/inbox/abeille/`, puis `mise run ingest:abeille`.
- [ ] **Crédit Agricole** : se connecter à l'espace client, ouvrir
      <https://espace-client.credit-agricole.fr/bff/api/synthesis/contract/data?code_grande_famille=COMPTES&code_grande_famille=EPARGNE&code_grande_famille=PLACEMENTS>,
      l'enregistrer (Cmd+S ; sous Safari, format « Source de la page ») dans
      `data/inbox/credit_agricole/`, puis `mise run ingest:credit-agricole`
      tout de suite : le solde est daté de l'arrivée du fichier en bronze.

Toujours déposer dans `data/inbox/<source>/`, jamais directement dans `data/bronze/`.

## Quand un taux change

Taux des livrets dans `reference/savings_rates.csv` (une ligne par changement,
avec sa date d'effet et sa source), puis `mise run reference:savings-rates`.

- [ ] **Livret A et LDD Solidaire** : taux réglementé, révisé au plus le
      1er février et le 1er août (annonce sur service-public.gouv.fr).
- [ ] **Compte Sur Livret** et **Livret Engagé Sociétaire** : taux propre à la
      banque, affiché sur la page de détail du livret (« Taux d'intérêts en cours »).
- [ ] **Livret Engagé Sociétaire** : taux encore absent du fichier, à ajouter.
