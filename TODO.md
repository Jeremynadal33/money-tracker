# Mises à jour manuelles

Tout se fait depuis la page **Admin** de l'application : elle donne l'âge de
chaque source et la démarche exacte pour la mettre à jour.

- Inter Gestion, Arkéa REIM et Mon Petit Placement : bouton **Rafraîchir**. Ils sont aussi
  rafraîchis chaque jour si `SCHEDULER_ENABLED=true`.
- Abeille : **Déposer un relevé** (PDF du relevé de situation).
- Alderan (SCPI Comète) : **Déposer l'attestation de détention** (PDF généré depuis
  Falcon, page « Mon portefeuille »). L'app ne se connecte pas seule : la
  connexion est protégée par un reCAPTCHA.
- Crédit Agricole : **Coller le JSON** de la synthèse des comptes, tout de suite
  après l'avoir copié : le solde est daté de l'arrivée du fichier en bronze.

Les tableaux se mettent à jour à la fin de chaque exécution.

Les tâches `mise run ingest:<source>` marchent toujours, mais elles ne
reconstruisent pas la couche gold : redémarrer l'application ensuite, ou lancer
une action depuis l'admin.

## Chaque mois

- [ ] **Abeille** : déposer le dernier relevé de situation.
- [ ] **Crédit Agricole** : coller la synthèse.
- [ ] **Alderan** : déposer l'attestation après chaque souscription ou cession.

## Référentiels

Les référentiels (taux des livrets, prix des parts SCPI, classes d'actif,
versements programmés, titulaires) se modifient dans l'admin, onglet
**Référentiels**. Les CSV de `reference/` ne servent qu'à remplir une base vide,
et chaque onglet s'exporte en CSV.

`mise run reference:savings-rates` recharge les taux depuis
`reference/savings_rates.csv` et **écrase** ceux modifiés dans l'admin.

- [ ] **Livret A et LDD Solidaire** : taux réglementé, révisé au plus le
      1er février et le 1er août (annonce sur service-public.gouv.fr).
- [ ] **Compte Sur Livret** et **Livret Engagé Sociétaire** : taux propre à la
      banque, affiché sur la page de détail du livret (« Taux d'intérêts en cours »).
- [ ] **Livret Engagé Sociétaire** : taux encore absent, à ajouter.
- [ ] **CRISTAL Care** : prix de souscription à vérifier.
- [ ] **Comète** : prix de retrait à renseigner (le prix de souscription est
      déduit des 20 000 € payés pour 80 parts).
- [ ] **Prix des parts SCPI** : ajouter une ligne à chaque changement de prix.
