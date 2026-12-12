import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { fetchContributions } from "@/api/endpoints";
import { Card } from "@/components/Card";
import { SegmentedControl } from "@/components/SegmentedControl";
import { assetClassColor, providerColor } from "@/lib/colors";
import { formatEuros } from "@/lib/format";
import { ASSET_CLASS_LABELS, labelOf } from "@/lib/labels";
import { useFilters } from "@/state/filters";

type Period = "month" | "year";
type GroupBy = "provider" | "asset_class";

const compactEuros = new Intl.NumberFormat("fr-FR", { style: "currency", currency: "EUR", notation: "compact" });
const monthFormat = new Intl.DateTimeFormat("fr-FR", { month: "short", year: "2-digit" });

function periodLabel(period: string): string {
    return period.length === 7 ? monthFormat.format(new Date(`${period}-01`)) : period;
}

export function ContributionsPage() {
    const [filters] = useFilters();
    const [period, setPeriod] = useState<Period>("month");
    const [groupBy, setGroupBy] = useState<GroupBy>("provider");
    const contributions = useQuery({
        queryKey: ["contributions", filters.owner, period, groupBy],
        queryFn: () => fetchContributions(filters.owner, period, groupBy),
    });

    const rows = contributions.data ?? [];
    const keys = [...new Set(rows.flatMap((row) => Object.keys(row.groups)))].sort();
    const label = (key: string) => (groupBy === "asset_class" ? labelOf(ASSET_CLASS_LABELS, key) : key);
    const color = groupBy === "asset_class" ? assetClassColor : providerColor;
    const chartData = rows.map((row) => ({ period: row.period, ...row.groups }));
    const total = rows.reduce((sum, row) => sum + row.total_cents, 0);
    const estimated = rows.reduce((sum, row) => sum + row.estimated_cents, 0);

    return (
        <div className="stack">
            <h1>Versements</h1>
            <div className="toolbar">
                <SegmentedControl
                    label="Période"
                    value={period}
                    options={[
                        { value: "month", label: "Par mois" },
                        { value: "year", label: "Par année" },
                    ]}
                    onChange={setPeriod}
                />
                <SegmentedControl
                    label="Découpage"
                    value={groupBy}
                    options={[
                        { value: "provider", label: "Par entreprise" },
                        { value: "asset_class", label: "Par classe d'actif" },
                    ]}
                    onChange={setGroupBy}
                />
            </div>
            <Card>
                <h2 style={{ fontSize: 26, marginBottom: 8 }}>Montant versé {period === "month" ? "par mois" : "par année"}</h2>
                <p className="muted" style={{ marginTop: 0 }}>
                    {formatEuros(total)} versés au total, dont {formatEuros(estimated)} estimés (versements
                    programmés ou reconstitués à partir des totaux des relevés). Dividendes réinvestis exclus.
                </p>
                {rows.length === 0 ? (
                    <p className="muted">Aucun versement connu.</p>
                ) : (
                    <ResponsiveContainer width="100%" height={320}>
                        <BarChart data={chartData} margin={{ top: 8, right: 16, bottom: 0, left: 8 }}>
                            <CartesianGrid stroke="var(--color-border)" vertical={false} />
                            <XAxis
                                dataKey="period"
                                tickFormatter={periodLabel}
                                minTickGap={16}
                                tick={{ fontSize: 12, fill: "var(--color-text-secondary)" }}
                                stroke="var(--color-border)"
                            />
                            <YAxis
                                tickFormatter={(cents: number) => compactEuros.format(cents / 100)}
                                width={64}
                                tick={{ fontSize: 12, fill: "var(--color-text-secondary)" }}
                                stroke="var(--color-border)"
                            />
                            <Tooltip
                                labelFormatter={(value) => periodLabel(String(value))}
                                formatter={(value, name) => [formatEuros(Number(value)), label(String(name))]}
                            />
                            <Legend formatter={(value) => label(String(value))} />
                            {keys.map((key) => (
                                <Bar
                                    key={key}
                                    dataKey={key}
                                    stackId="paid"
                                    fill={color(key)}
                                    stroke="var(--color-surface)"
                                    strokeWidth={1}
                                    isAnimationActive={false}
                                />
                            ))}
                        </BarChart>
                    </ResponsiveContainer>
                )}
            </Card>
            <Card>
                <table className="table">
                    <thead>
                        <tr>
                            <th>Période</th>
                            {keys.map((key) => (
                                <th key={key} className="num">
                                    {label(key)}
                                </th>
                            ))}
                            <th className="num">Total</th>
                            <th className="num">Dont estimé</th>
                        </tr>
                    </thead>
                    <tbody>
                        {[...rows].reverse().map((row) => (
                            <tr key={row.period}>
                                <td>{periodLabel(row.period)}</td>
                                {keys.map((key) => (
                                    <td key={key} className="num">
                                        {row.groups[key] ? formatEuros(row.groups[key]) : "—"}
                                    </td>
                                ))}
                                <td className="num">{formatEuros(row.total_cents)}</td>
                                <td className="num muted">
                                    {row.estimated_cents ? formatEuros(row.estimated_cents) : "—"}
                                </td>
                            </tr>
                        ))}
                    </tbody>
                </table>
            </Card>
        </div>
    );
}
