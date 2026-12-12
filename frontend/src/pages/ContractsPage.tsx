import { useQuery } from "@tanstack/react-query";
import { Link, useLocation } from "react-router";
import { fetchContracts } from "@/api/endpoints";
import type { Contract } from "@/api/types";
import { Card } from "@/components/Card";
import { Rate } from "@/components/Rate";
import { formatDate, formatEuros } from "@/lib/format";
import { ENVELOPE_LABELS, labelOf } from "@/lib/labels";
import { useFilters } from "@/state/filters";

export function ContractsPage() {
    const [filters] = useFilters();
    const { search } = useLocation();
    const contracts = useQuery({ queryKey: ["contracts", filters], queryFn: () => fetchContracts(filters) });

    if (contracts.isPending) return <p className="muted">Chargement…</p>;
    if (contracts.isError) return <p role="alert">{contracts.error.message}</p>;

    const byProvider = new Map<string, Contract[]>();
    for (const contract of contracts.data) {
        byProvider.set(contract.provider, [...(byProvider.get(contract.provider) ?? []), contract]);
    }

    return (
        <div className="stack">
            <h1>Contrats</h1>
            {[...byProvider].map(([provider, rows]) => (
                <Card key={provider}>
                    <h2 style={{ fontSize: 26, marginBottom: 12 }}>
                        {provider}{" "}
                        <span className="muted" style={{ fontSize: 18 }}>
                            {formatEuros(rows.reduce((sum, row) => sum + row.value_cents, 0))}
                        </span>
                    </h2>
                    <table className="table">
                        <thead>
                            <tr>
                                <th>Contrat</th>
                                <th>Enveloppe</th>
                                <th>Valorisé le</th>
                                <th className="num">Versé</th>
                                <th className="num">Valeur</th>
                                <th className="num">Plus-value</th>
                                <th className="num">Rendement / an</th>
                            </tr>
                        </thead>
                        <tbody>
                            {rows.map((contract) => (
                                <tr key={contract.key}>
                                    <td>
                                        <Link to={{ pathname: `/contrats/${encodeURIComponent(contract.key)}`, search }}>
                                            {contract.label}
                                        </Link>
                                        {contract.insurer && contract.insurer !== provider && (
                                            <span className="muted"> · {contract.insurer}</span>
                                        )}
                                        {Number(contract.share_percent) !== 100 && (
                                            <span className="muted"> · {Number(contract.share_percent)} %</span>
                                        )}
                                    </td>
                                    <td>{labelOf(ENVELOPE_LABELS, contract.envelope)}</td>
                                    <td>{formatDate(contract.valued_on)}</td>
                                    <td className="num">
                                        {contract.invested_cents === null ? "—" : formatEuros(contract.invested_cents)}
                                    </td>
                                    <td className="num">{formatEuros(contract.value_cents)}</td>
                                    <td className="num">
                                        {contract.gain_cents === null ? (
                                            "—"
                                        ) : (
                                            <span className={contract.gain_cents >= 0 ? "positive" : "negative"}>
                                                {formatEuros(contract.gain_cents)}
                                            </span>
                                        )}
                                    </td>
                                    <td className="num">
                                        <Rate value={contract.rate_percent} method={contract.method} />
                                    </td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                </Card>
            ))}
        </div>
    );
}
