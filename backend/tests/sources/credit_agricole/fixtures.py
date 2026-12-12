"""Fictitious account summary shaped like the real synthesis JSON."""

import json


def contract(family: str, product: str, number: str, balance: float, **extra) -> dict:
    return {
        "categorie_etablissement": 0,
        "cdo_niveau3": "NPC13000",
        "cdo_niveau4": "NPC13100",
        "code_devise": "EUR",
        "code_grande_famille": family,
        "code_produit": f"P{number[-3:]}",
        "code_role_intervenant_contrat": 1,
        "id_element_contrat": f"id-{number}",
        "id_parcours": "parcours",
        "id_partenaire_consommateur": "partenaire",
        "libelle": f"M. TEST {product.upper()}",
        "libelle_produit_commercial": product,
        "libelle_role_intervenant_contrat": None,
        "motif_non_valorisation": None,
        "numero_compte": number,
        "position": 1,
        "solde": balance,
        "solde_valeur": None,
        **extra,
    }


SYNTHESIS = {
    "ASSURANCES": [],
    "CARTES": None,
    "COMPTES": [contract("COMPTES", "Compte de Dépôt", "00000000001", 1234.5)],
    "CREDITS": [],
    "EPARGNE": [
        contract("EPARGNE", "Livret A", "00000000002", 18400),
        contract("EPARGNE", "LDD Solidaire", "00000000003", 100.07),
    ],
    "PLACEMENTS": [
        contract(
            "PLACEMENTS",
            "Plan Epargne en Action",
            "00000000004",
            5000.12,
            date_de_valorisation="2026-12-11",
        ),
        contract(
            "PLACEMENTS",
            "Compte espèce PEA",
            "00000000005",
            0,
            date_de_valorisation=None,
        ),
    ],
    "SERVICES": None,
}

SYNTHESIS_JSON = json.dumps(SYNTHESIS)
