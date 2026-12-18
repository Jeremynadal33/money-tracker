import { Bar, BarChart, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { DEBT_COLOR, NET_COLOR, VALUE_COLOR } from "@/lib/colors";
import { formatEuros } from "@/lib/format";

const compactEuros = new Intl.NumberFormat("fr-FR", {
    style: "currency",
    currency: "EUR",
    notation: "compact",
    maximumFractionDigits: 1,
});

/** Gross worth, minus the loans, down to the net worth. */
export function NetWorthBridge({ grossCents, liabilitiesCents }: { grossCents: number; liabilitiesCents: number }) {
    const netCents = grossCents - liabilitiesCents;
    const data = [
        { name: "Brut", base: 0, amount: grossCents, color: VALUE_COLOR },
        { name: "Crédits", base: Math.max(netCents, 0), amount: Math.min(liabilitiesCents, grossCents), color: DEBT_COLOR },
        { name: "Net", base: 0, amount: Math.max(netCents, 0), color: NET_COLOR },
    ];
    return (
        <ResponsiveContainer width="100%" height={260}>
            <BarChart data={data} margin={{ top: 8, right: 16, bottom: 0, left: 8 }}>
                <XAxis dataKey="name" tick={{ fontSize: 13, fill: "var(--color-text-secondary)" }} stroke="var(--color-border)" />
                <YAxis
                    tickFormatter={(cents: number) => compactEuros.format(cents / 100)}
                    width={64}
                    tick={{ fontSize: 12, fill: "var(--color-text-secondary)" }}
                    stroke="var(--color-border)"
                />
                <Tooltip formatter={(value, name) => (name === "base" ? null : [formatEuros(Number(value)), "Montant"])} />
                <Bar dataKey="base" stackId="bridge" fill="transparent" isAnimationActive={false} legendType="none" />
                <Bar dataKey="amount" stackId="bridge" isAnimationActive={false}>
                    {data.map((entry) => (
                        <Cell key={entry.name} fill={entry.color} />
                    ))}
                </Bar>
            </BarChart>
        </ResponsiveContainer>
    );
}
