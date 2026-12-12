import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from "recharts";
import type { Group } from "@/api/types";
import { formatEuros, formatPercent } from "@/lib/format";
import { Card } from "./Card";
import { Rate } from "./Rate";
import styles from "./BreakdownCard.module.css";

type Props = {
    title: string;
    groups: Group[];
    label: (key: string) => string;
    color: (key: string) => string;
};

export function BreakdownCard({ title, groups, label, color }: Props) {
    const data = groups.filter((group) => group.value_cents > 0);
    return (
        <Card className={styles.card}>
            <h2 className={styles.title}>{title}</h2>
            <div className={styles.body}>
                <div className={styles.chart}>
                    <ResponsiveContainer width="100%" height={200}>
                        <PieChart>
                            <Pie
                                data={data}
                                dataKey="value_cents"
                                nameKey="key"
                                innerRadius={62}
                                outerRadius={92}
                                stroke="var(--color-surface)"
                                strokeWidth={2}
                                isAnimationActive={false}
                            >
                                {data.map((group) => (
                                    <Cell key={group.key} fill={color(group.key)} />
                                ))}
                            </Pie>
                            <Tooltip
                                formatter={(value, _name, item) => [
                                    `${formatEuros(Number(value))} · ${formatPercent(item.payload.share_percent)}`,
                                    label(item.payload.key),
                                ]}
                            />
                        </PieChart>
                    </ResponsiveContainer>
                </div>
                <table className="table">
                    <thead>
                        <tr>
                            <th>{title.replace("Par ", "")}</th>
                            <th className="num">Valeur</th>
                            <th className="num">Part</th>
                            <th className="num">Rendement / an</th>
                        </tr>
                    </thead>
                    <tbody>
                        {groups.map((group) => (
                            <tr key={group.key}>
                                <td className={styles.name}>
                                    <span className="swatch" style={{ background: color(group.key) }} />
                                    {label(group.key)}
                                </td>
                                <td className="num">{formatEuros(group.value_cents)}</td>
                                <td className="num">{formatPercent(group.share_percent)}</td>
                                <td className="num">
                                    <Rate value={group.rate_percent} coverage={group.coverage_percent} />
                                </td>
                            </tr>
                        ))}
                    </tbody>
                </table>
            </div>
        </Card>
    );
}
