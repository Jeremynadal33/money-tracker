import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { DEBT_COLOR, NET_COLOR, VALUE_COLOR } from "@/lib/colors";
import { formatDate, formatEuros } from "@/lib/format";

type Point = { day: string; value_cents: number; liabilities_cents: number; net_cents: number };

const compactEuros = new Intl.NumberFormat("fr-FR", {
    style: "currency",
    currency: "EUR",
    notation: "compact",
    maximumFractionDigits: 1,
});

const SERIES = [
    { name: "Brut", key: "value_cents", color: VALUE_COLOR, dash: undefined },
    { name: "Crédits", key: "liabilities_cents", color: DEBT_COLOR, dash: "5 4" },
    { name: "Net", key: "net_cents", color: NET_COLOR, dash: undefined },
];

/** Gross, outstanding loans and net worth over time. */
export function NetWorthChart({ points, height = 300 }: { points: Point[]; height?: number }) {
    if (points.length < 2) {
        return <p className="muted">Pas encore assez d'historique pour tracer une courbe.</p>;
    }
    return (
        <ResponsiveContainer width="100%" height={height}>
            <LineChart data={points} margin={{ top: 8, right: 16, bottom: 0, left: 8 }}>
                <CartesianGrid stroke="var(--color-border)" vertical={false} />
                <XAxis
                    dataKey="day"
                    tickFormatter={(day: string) => formatDate(day)}
                    minTickGap={48}
                    tick={{ fontSize: 12, fill: "var(--color-text-secondary)" }}
                    stroke="var(--color-border)"
                />
                <YAxis
                    tickFormatter={(cents: number) => compactEuros.format(cents / 100)}
                    width={64}
                    tick={{ fontSize: 12, fill: "var(--color-text-secondary)" }}
                    stroke="var(--color-border)"
                    domain={["auto", "auto"]}
                />
                <Tooltip
                    labelFormatter={(day) => formatDate(String(day))}
                    formatter={(value, name) => [formatEuros(Number(value)), name]}
                />
                <Legend iconType="plainline" />
                {SERIES.map((series) => (
                    <Line
                        key={series.key}
                        name={series.name}
                        type="stepAfter"
                        dataKey={series.key}
                        stroke={series.color}
                        strokeWidth={2}
                        strokeDasharray={series.dash}
                        dot={false}
                        isAnimationActive={false}
                    />
                ))}
            </LineChart>
        </ResponsiveContainer>
    );
}
