import { ASSET_CLASS_LABELS } from "@/lib/labels";

export type FieldType = "text" | "date" | "decimal" | "int" | "euros" | "select" | "contract" | "owner";

export type FieldSpec = {
    name: string;
    label: string;
    type: FieldType;
    optional?: boolean;
    options?: Record<string, string>;
};

export type TableSpec = { name: string; label: string; fields: FieldSpec[]; help?: string };

const PERIOD: FieldSpec[] = [
    { name: "effective_from", label: "Du", type: "date" },
    { name: "effective_to", label: "Au (inclus)", type: "date", optional: true },
];

export const TABLES: TableSpec[] = [
    {
        name: "asset_classes",
        label: "Classes d'actif",
        fields: [
            { name: "support", label: "Support", type: "text" },
            { name: "asset_class", label: "Classe", type: "select", options: ASSET_CLASS_LABELS },
            ...PERIOD,
        ],
    },
    {
        name: "savings_rates",
        label: "Taux des livrets",
        help: "Sans date de fin, un taux vaut jusqu'au suivant.",
        fields: [
            { name: "product", label: "Produit", type: "text" },
            { name: "rate_percent", label: "Taux (%)", type: "decimal" },
            ...PERIOD,
            { name: "source", label: "Source", type: "text" },
        ],
    },
    {
        name: "scpi_prices",
        label: "Prix des parts SCPI",
        help: "Le prix de souscription donne la valeur d'achat ; le prix de retrait ne sert qu'aux souscriptions sans relevé.",
        fields: [
            { name: "product", label: "SCPI", type: "text" },
            { name: "subscription_price", label: "Prix de souscription (€)", type: "decimal" },
            { name: "withdrawal_price", label: "Prix de retrait (€)", type: "decimal", optional: true },
            ...PERIOD,
            { name: "source", label: "Source", type: "text" },
        ],
    },
    {
        name: "scheduled_payments",
        label: "Versements programmés",
        help: "Pour les contrats dont la source ne liste pas les versements (Abeille). Sans répartition, le versement suit la composition du contrat.",
        fields: [
            { name: "contract_key", label: "Contrat", type: "contract" },
            { name: "amount_cents", label: "Montant mensuel (€)", type: "euros" },
            { name: "day_of_month", label: "Jour du mois", type: "int" },
            ...PERIOD,
        ],
    },
    {
        name: "loans",
        label: "Crédits",
        help: "Le capital restant dû est calculé : la 1re échéance tombe un mois après le déblocage, la dernière solde le prêt. Pour partager un crédit entre titulaires, ajouter une quote-part sur le crédit (onglet Quotes-parts).",
        fields: [
            { name: "loan_key", label: "Identifiant", type: "text" },
            { name: "label", label: "Libellé", type: "text" },
            { name: "lender", label: "Prêteur", type: "text" },
            { name: "effective_from", label: "Déblocage des fonds", type: "date" },
            { name: "principal_cents", label: "Capital emprunté (€)", type: "euros" },
            { name: "annual_rate_percent", label: "Taux annuel (%)", type: "decimal" },
            { name: "term_months", label: "Durée (mois)", type: "int" },
            { name: "monthly_payment_cents", label: "Échéance hors assurance (€)", type: "euros" },
            { name: "insurance_monthly_cents", label: "Assurance mensuelle (€)", type: "euros" },
        ],
    },
    {
        name: "ownerships",
        label: "Quotes-parts",
        help: "Un contrat sans quote-part appartient à 100 % au titulaire par défaut. Les parts des titulaires d'un contrat totalisent toujours 100 %.",
        fields: [],
    },
];
