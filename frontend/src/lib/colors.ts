// Validated categorical palette (light surface), one fixed slot per entity:
// a filter never repaints the survivors. Neutral gray for "rest" categories.
const SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"];
const NEUTRAL = "#a8a29a";

const ASSET_CLASS_SLOTS: Record<string, number> = {
    equities: 0,
    bonds: 1,
    euro_fund: 2,
    gold: 3,
    diversified: 4,
    structured: 5,
    real_estate: 6,
    savings_account: 7,
};

const PROVIDER_SLOTS: Record<string, number> = {
    "Mon Petit Placement": 0,
    Abeille: 1,
    "Inter Gestion": 2,
    Alderan: 4,
    "Arkéa REIM": 5,
    "Crédit Agricole": 3,
};

const ENVELOPE_SLOTS: Record<string, number> = {
    life_insurance: 0,
    scpi: 1,
    savings_account: 2,
    pea: 3,
    cto: 4,
    current_account: 5,
};

function pick(slots: Record<string, number>, key: string): string {
    const slot = slots[key];
    return slot === undefined ? NEUTRAL : SERIES[slot];
}

export const assetClassColor = (key: string) => pick(ASSET_CLASS_SLOTS, key);
export const providerColor = (key: string) => pick(PROVIDER_SLOTS, key);
export const envelopeColor = (key: string) => pick(ENVELOPE_SLOTS, key);
export const VALUE_COLOR = SERIES[0];
export const INVESTED_COLOR = "#6e665c";
export const NET_COLOR = SERIES[5];
export const DEBT_COLOR = SERIES[7];
