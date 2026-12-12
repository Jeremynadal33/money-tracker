import { useQuery } from "@tanstack/react-query";
import { Link, useLocation, useParams } from "react-router";
import { fetchContract } from "@/api/endpoints";
import { Badge } from "@/components/Badge";
import { Card } from "@/components/Card";
import { Kpi } from "@/components/Kpi";
import kpiStyles from "@/components/Kpi.module.css";
import { Rate } from "@/components/Rate";
import { ValueChart } from "@/components/ValueChart";
import { assetClassColor } from "@/lib/colors";
import { formatDate, formatEuros, formatPreciseEuros } from "@/lib/format";
import {
    ASSET_CLASS_LABELS,
    ENVELOPE_LABELS,
    KIND_LABELS,
    METHOD_LABELS,
    PRECISION_LABELS,
    labelOf,
} from "@/lib/labels";
import { useFilters } from "@/state/filters";

export function ContractDetailPage() {
    const { key = "" } = useParams();
    const { search } = useLocation();
    const [filters] = useFilters();
    const contract = useQuery({ queryKey: ["contract", key, filters], queryFn: () => fetchContract(key, filters) });

    if (contract.isPending) return <p className="muted">Chargement…</p>;
    if (contract.isError) return <p role="alert">{contract.error.message}</p>;
    const data = contract.data;
    const points = data.snapshots.map((s) => ({ day: s.valued_on, ...s }));

    return (
        <div className="stack">
            <header>
                <Link to={{ pathname: "/contrats", search }}>← Contrats</Link>
                <h1>{data.label}</h1>
                <p className="muted">
                    {data.provider}
                    {data.insurer && data.insurer !== data.provider ? ` · ${data.insurer}` : ""} ·{" "}
                    {labelOf(ENVELOPE_LABELS, data.envelope)} · ouvert le {formatDate(data.opened_on)} · valorisé le{" "}
                    {formatDate(data.valued_on)}
                </p>
            </header>
            <div className={kpiStyles.row}>
                <Kpi label="Valeur" value={formatEuros(data.value_cents)} />
                <Kpi label="Versé" value={data.invested_cents === null ? "—" : formatEuros(data.invested_cents)} />
                <Kpi
                    label="Plus-value"
                    value={data.gain_cents === null ? "—" : formatEuros(data.gain_cents)}
                />
                <Kpi
                    label="Rendement annuel"
                    value={<Rate value={data.rate_percent} method={data.method} />}
                    hint={labelOf(METHOD_LABELS, data.method)}
                />
            </div>
            <Card>
                <h2 style={{ fontSize: 26, marginBottom: 16 }}>Valeur et versements</h2>
                <ValueChart points={points} />
            </Card>
            <Card>
                <h2 style={{ fontSize: 26, marginBottom: 12 }}>Supports</h2>
                <table className="table">
                    <thead>
                        <tr>
                            <th>Support</th>
                            <th>Classe d'actif</th>
                            <th className="num">Versé</th>
                            <th className="num">Valeur</th>
                            <th className="num">Plus-value</th>
                        </tr>
                    </thead>
                    <tbody>
                        {data.holdings.map((holding) => (
                            <tr key={holding.support}>
                                <td>{holding.support}</td>
                                <td>
                                    <span className="swatch" style={{ background: assetClassColor(holding.asset_class) }} />
                                    {labelOf(ASSET_CLASS_LABELS, holding.asset_class)}
                                </td>
                                <td className="num">
                                    {holding.invested_cents === null ? "—" : formatEuros(holding.invested_cents)}
                                </td>
                                <td className="num">{formatEuros(holding.value_cents)}</td>
                                <td className="num">
                                    {holding.gain_cents === null ? "—" : formatEuros(holding.gain_cents)}
                                </td>
                            </tr>
                        ))}
                    </tbody>
                </table>
            </Card>
            <Card>
                <h2 style={{ fontSize: 26, marginBottom: 12 }}>Mouvements</h2>
                {data.flows.length === 0 ? (
                    <p className="muted">La source ne donne pas les mouvements de ce contrat.</p>
                ) : (
                    <table className="table">
                        <thead>
                            <tr>
                                <th>Date</th>
                                <th>Type</th>
                                <th>Support</th>
                                <th>Libellé</th>
                                <th className="num">Montant</th>
                                <th>Précision</th>
                            </tr>
                        </thead>
                        <tbody>
                            {data.flows.map((flow, index) => (
                                <tr key={index}>
                                    <td>{formatDate(flow.flow_date)}</td>
                                    <td>{labelOf(KIND_LABELS, flow.kind)}</td>
                                    <td>{flow.support}</td>
                                    <td className="muted">{flow.label ?? ""}</td>
                                    <td className="num">{formatPreciseEuros(flow.amount_cents)}</td>
                                    <td>
                                        <Badge tone={flow.precision === "exact" ? "good" : "neutral"}>
                                            {labelOf(PRECISION_LABELS, flow.precision)}
                                        </Badge>
                                    </td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                )}
            </Card>
        </div>
    );
}
