const euros = new Intl.NumberFormat("fr-FR", { style: "currency", currency: "EUR", maximumFractionDigits: 0 });
const preciseEuros = new Intl.NumberFormat("fr-FR", { style: "currency", currency: "EUR" });
const dateFormat = new Intl.DateTimeFormat("fr-FR", { day: "numeric", month: "short", year: "numeric" });
const dateTimeFormat = new Intl.DateTimeFormat("fr-FR", { dateStyle: "short", timeStyle: "short" });

export const formatEuros = (cents: number) => euros.format(cents / 100);
export const formatPreciseEuros = (cents: number) => preciseEuros.format(cents / 100);

export function formatPercent(value: string | number | null, signed = false): string {
    if (value === null) return "—";
    const number = Number(value);
    const text = `${number.toLocaleString("fr-FR", { minimumFractionDigits: 1, maximumFractionDigits: 2 })} %`;
    return signed && number > 0 ? `+${text}` : text;
}

export const formatDate = (iso: string | null) => (iso ? dateFormat.format(new Date(iso)) : "—");
export const formatDateTime = (iso: string | null) => (iso ? dateTimeFormat.format(new Date(iso)) : "—");
