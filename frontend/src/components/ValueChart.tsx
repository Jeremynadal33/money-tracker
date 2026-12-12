import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { formatDate, formatEuros } from "@/lib/format";
import { INVESTED_COLOR, VALUE_COLOR } from "@/lib/colors";

type Point = { day: string; value_cents: number; invested_cents: number | null };

const compactEuros = new Intl.NumberFormat("fr-FR", {
    style: "currency",
    currency: "EUR",
    notation: "compact",
    maximumFractionDigits: 1,
});

/** Value against the money paid in: the gap between both lines is the gain. */
export function ValueChart({ points, height = 280 }: { points: Point[]; height?: number }) {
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
                <Line
                    name="Valeur"
                    type="stepAfter"
                    dataKey="value_cents"
                    stroke={VALUE_COLOR}
                    strokeWidth={2}
                    dot={false}
                    isAnimationActive={false}
                />
                <Line
                    name="Versé"
                    type="stepAfter"
                    dataKey="invested_cents"
                    stroke={INVESTED_COLOR}
                    strokeWidth={2}
                    strokeDasharray="5 4"
                    dot={false}
                    isAnimationActive={false}
                />
            </LineChart>
        </ResponsiveContainer>
    );
}
