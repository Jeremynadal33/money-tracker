export const ASSET_CLASS_LABELS: Record<string, string> = {
    equities: "Actions",
    bonds: "Obligations",
    euro_fund: "Fonds euros",
    gold: "Or",
    diversified: "Diversifié",
    structured: "Produits structurés",
    real_estate: "SCPI",
    savings_account: "Livrets",
    cash: "Liquidités",
    unclassified: "Non classé",
};

export const ENVELOPE_LABELS: Record<string, string> = {
    life_insurance: "Assurance vie",
    pea: "PEA",
    cto: "Compte-titres",
    savings_account: "Livret",
    scpi: "SCPI",
    current_account: "Compte courant",
};

export const METHOD_LABELS: Record<string, string> = {
    xirr: "TRI exact (flux datés)",
    xirr_estimated: "TRI estimé (une partie des flux est reconstituée)",
    approx: "Approximation (flux reconstitués)",
    distribution: "Rendement de distribution (dividendes / capital versé)",
    provider: "Fourni par la plateforme",
    reference_rate: "Taux du livret",
    unknown: "Non calculable",
    excluded: "Exclu du rendement",
};

export const KIND_LABELS: Record<string, string> = {
    payment: "Versement",
    withdrawal: "Retrait",
    dividend: "Dividende",
    reinvested_dividend: "Dividende réinvesti",
};

export const PRECISION_LABELS: Record<string, string> = {
    exact: "Exact",
    scheduled: "Programmé",
    inferred: "Estimé",
};

export const TRIGGER_LABELS: Record<string, string> = {
    manual: "Manuel",
    scheduled: "Planifié",
    upload: "Dépôt",
};

export function labelOf(labels: Record<string, string>, key: string): string {
    return labels[key] ?? key;
}
