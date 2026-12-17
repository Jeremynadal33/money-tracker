# Mirrors pdfplumber's output on a real attestation, with a fictitious identity.
ATTESTATION_TEXT = """4 Av. Exemple, 75000 Paris
Société de Gestion de Portefeuille agréée AMF GP-00000000 en date du 01/01/2017
ALDE202601000001
M. Jean DUPONT
1 rue de l'Exemple
75001 Paris
France
Paris, le 17/12/2026
Attestation de détention
Bonjour M. Jean DUPONT,
Nous avons le plaisir de vous remettre l'attestation de détention relative à vos investissements au 17/12/2026.
Synthèse
Fonds Type d'investissement Nombre de parts
Comète Pleine propriété 80,00000
Détail
Type Nombre de Numérotation des Date Date Date échéance
Fonds Nature transaction
d'investissement parts parts transaction jouissance démembrement
Co-souscription avec
1000000.00001 -
Comète Pleine propriété Mme. Alice + 80,00000 30/09/2026 01/03/2027 —
1000080.00001
MARTIN
Pour faire valoir ce que de droit,
Veuillez agréer, Madame, Monsieur, l'expression de nos salutations distinguées.
La Société de Gestion
Alderan
"""

SOLO_OPERATIONS_TEXT = ATTESTATION_TEXT.replace(
    "Co-souscription avec\n1000000.00001 -\n"
    "Comète Pleine propriété Mme. Alice + 80,00000",
    "1000000.00001 -\nComète Pleine propriété Souscription + 80,00000",
).replace("1000080.00001\nMARTIN\n", "1000080.00001\n")
