# Mirrors pdfplumber's output on a real statement, with a fictitious identity.
STATEMENT_TEXT = """RELEVÉ DE SITUATION
11 décembre 2026
ASSOCIÉ SOUSCRIPTION N°10001
Code client IG000001 SCPI CRISTAL Life
Nombre de parts 58,21437
Détention Pleine propriété
M. Jean DUPONT
1 rue de l'Exemple Date de souscription
30 avr. 2024
75001 PARIS initiale
Date de jouissance 01 oct. 2024
Valeur de retrait à ce jour : 11 734,62 €
Montant de la souscription initiale : 3 120,00 €
Montant cumulé des versements / réinvestissements : 9 645,50 €
Montant total des retraits :
DIVIDENDES
Date du versement Objet Montant
25 nov. 2026 CRISTAL Life DIV Octobre 2026 47,18 €
25 oct. 2026 CRISTAL Life DIV Septembre 2026 45,91 €
VERSEMENTS / RÉINVESTISSEMENTS
Date du versement Montant
05 déc. 2026 Versement mensuel 300,00 €
25 nov. 2026 Ré-investissement de dividendes 47,18 €
Fait à Paris,
le 11 décembre 2026
Siège social : 38 avenue de l'Opéra - 75002 PARIS
"""

STATEMENT_TABLES: list[list[str | None]] = [
    ["Code client", "IG000001"],
    ["M. Jean DUPONT\n1 rue de l'Exemple\n75001 PARIS", None],
    ["SCPI CRISTAL Life", None],
    ["Nombre de parts", "58,21437"],
    ["Détention", "Pleine propriété"],
    ["Date de souscription\ninitiale", "30 avr. 2024"],
    ["Date de jouissance", "01 oct. 2024"],
]


def statement_form(subscription_id: str) -> str:
    return f"""
                <div x-data="{{ open: false, date: '2026-12-11' }}">
                    <btn type="button" class="btn-sm">Relevé</btn>
                    <form method="post">
                        <input type="hidden" name="csrf_token" value="csrf-{subscription_id}">
                        <input type="hidden" name="id_souscription" value="{subscription_id}">
                        <input type="date" name="date_releve" x-model="date">
                        <div class="flex gap-2">
                            <btn type="button" x-on:click="open = false">Annuler</btn>
                            <btn type="submit" name="generer_releve_situation" value="1">
                                Générer le relevé
                            </btn>
                        </div>
                    </form>
                </div>"""


def subscription_row(
    subscription_id: str,
    product: str = "CRISTAL Life",
    savings: str = '<span class="label label-info">Mensuelle</span>',
    invested: str = "13 582.40 €",
    shares: str = "58.21437",
    subscribed: str = "30/04/2024",
    enjoyment: str = "01/10/2024",
    with_statement: bool = True,
) -> str:
    action = statement_form(subscription_id) if with_statement else ""
    return f"""
    <table-row class="hover:bg-slate-100/50 cursor-pointer" x-on:click="window.location = '/souscriptions/{subscription_id}'">
        <table-td>
            <div class="flex gap-2 items-center">
                <img src="../files_public/produit.png" width="30">
                <strong>{product}</strong>
            </div>
        </table-td>
        <table-td>Pleine propriété</table-td>
        <table-td>
            {savings}
        </table-td>
        <table-td>{invested}</table-td>
        <table-td>{shares}</table-td>
        <table-td>
            {subscribed}                    </table-td>
        <table-td>{enjoyment}</table-td>
        <table-td>{action}
        </table-td>
    </table-row>"""


def subscriptions_page(rows: list[str]) -> str:
    return f"""<main>
<section-body>
    <panel>
        <panel-head>SCPI de rendement</panel-head>
        <panel-body fullwidth>
            <table-vue>
                <template v-slot:header>
                    <table-row><table-th>Produit</table-th></table-row>
                </template>
                <template v-slot:body>{"".join(rows)}
                </template>
            </table-vue>
        </panel-body>
    </panel>
</section-body>
</main>"""
