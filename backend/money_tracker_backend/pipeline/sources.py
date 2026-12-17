"""What the app knows about each source: how it is updated and how often."""

from dataclasses import dataclass
from enum import StrEnum

from money_tracker_backend.gold.builders import (
    abeille,
    alderan,
    arkea_reim,
    credit_agricole,
    inter_gestion,
    mon_petit_placement,
)

ALDERAN_WALLET_URL = "https://falcon.alderan.fr/associate/my-wallet"
CREDIT_AGRICOLE_SYNTHESIS_URL = (
    "https://espace-client.credit-agricole.fr/bff/api/synthesis/contract/data"
    "?code_grande_famille=COMPTES&code_grande_famille=EPARGNE"
    "&code_grande_famille=PLACEMENTS"
)


class UpdateMode(StrEnum):
    FETCH = "fetch"
    UPLOAD = "upload"
    PASTE = "paste"


@dataclass(frozen=True)
class SourceSpec:
    name: str
    label: str
    mode: UpdateMode
    max_age_days: int
    procedure: list[str]


SOURCES = {
    spec.name: spec
    for spec in (
        SourceSpec(
            name=inter_gestion.SOURCE,
            label=inter_gestion.PROVIDER,
            mode=UpdateMode.FETCH,
            max_age_days=2,
            procedure=[
                (
                    "Mise à jour automatique : l'app se connecte à l'extranet et "
                    "télécharge un relevé du jour pour chaque souscription."
                ),
                "Requiert INTER_GESTION_EMAIL et INTER_GESTION_PASSWORD.",
            ],
        ),
        SourceSpec(
            name=arkea_reim.SOURCE,
            label=arkea_reim.PROVIDER,
            mode=UpdateMode.FETCH,
            max_age_days=2,
            procedure=[
                (
                    "Mise à jour automatique : l'app se connecte à l'espace associé "
                    "et lit les parts, leur valeur et l'historique des achats."
                ),
                "Requiert ARKEA_REIM_EMAIL et ARKEA_REIM_PASSWORD.",
            ],
        ),
        SourceSpec(
            name=mon_petit_placement.SOURCE,
            label=mon_petit_placement.PROVIDER,
            mode=UpdateMode.FETCH,
            max_age_days=2,
            procedure=[
                (
                    "Mise à jour automatique : l'app interroge l'API pour chaque "
                    "login configuré."
                ),
                (
                    "Requiert MON_PETIT_PLACEMENT_EMAIL et MON_PETIT_PLACEMENT_PASSWORD "
                    "(et la paire _OR pour un second login)."
                ),
            ],
        ),
        SourceSpec(
            name=abeille.SOURCE,
            label=abeille.PROVIDER,
            mode=UpdateMode.UPLOAD,
            max_age_days=35,
            procedure=[
                "Se connecter à l'espace client Abeille Assurances.",
                "Télécharger le relevé de situation le plus récent (PDF).",
                "Déposer le PDF ci-dessous.",
            ],
        ),
        SourceSpec(
            name=alderan.SOURCE,
            label=alderan.PROVIDER,
            mode=UpdateMode.UPLOAD,
            max_age_days=100,
            procedure=[
                f"Se connecter à Alderan Falcon : {ALDERAN_WALLET_URL}",
                "Cliquer sur « Générer mon attestation de détention » (PDF).",
                "Déposer le PDF ci-dessous.",
                (
                    "À refaire après chaque souscription ou cession de parts ; "
                    "les dividendes ne figurent pas dans l'attestation."
                ),
            ],
        ),
        SourceSpec(
            name=credit_agricole.SOURCE,
            label=credit_agricole.PROVIDER,
            mode=UpdateMode.PASTE,
            max_age_days=35,
            procedure=[
                "Se connecter à l'espace client Crédit Agricole dans le navigateur.",
                f"Dans le même navigateur, ouvrir {CREDIT_AGRICOLE_SYNTHESIS_URL}",
                (
                    "Tout sélectionner (Cmd+A), copier (Cmd+C) et coller le JSON "
                    "ci-dessous."
                ),
                "Le solde est daté du moment du collage : coller tout de suite.",
            ],
        ),
    )
}
