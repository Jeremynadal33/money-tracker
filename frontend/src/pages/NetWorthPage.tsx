import { useQuery } from "@tanstack/react-query";
import { fetchHistory, fetchLoans, fetchSummary } from "@/api/endpoints";
import { Card } from "@/components/Card";
import { Kpi } from "@/components/Kpi";
import kpiStyles from "@/components/Kpi.module.css";
import { NetWorthBridge } from "@/components/NetWorthBridge";
import { NetWorthChart } from "@/components/NetWorthChart";
import { formatDate, formatEuros, formatPercent, formatPreciseEuros } from "@/lib/format";
import { useFilters } from "@/state/filters";
import styles from "./DashboardPage.module.css";

export function NetWorthPage() {
    const [filters] = useFilters();
    const summary = useQuery({ queryKey: ["summary", filters], queryFn: () => fetchSummary(filters) });
    const history = useQuery({ queryKey: ["history", filters], queryFn: () => fetchHistory(filters) });
    const loans = useQuery({ queryKey: ["loans", filters.owner], queryFn: () => fetchLoans(filters.owner) });

    if (summary.isPending || loans.isPending) return <p className="muted">Chargement…</p>;
    if (summary.isError) return <p role="alert">{summary.error.message}</p>;
    if (loans.isError) return <p role="alert">{loans.error.message}</p>;
    const data = summary.data;
    const leverage = data.total_cents ? (data.liabilities_cents * 100) / data.total_cents : 0;

    return (
        <div className="stack">
            <header className={styles.header}>
                <span className="eyebrow">Valorisé au {formatDate(data.valued_on)}</span>
                <h1>Patrimoine net</h1>
            </header>

            <div className={kpiStyles.row}>
                <Kpi label="Patrimoine brut" value={formatEuros(data.total_cents)} hint="Tout ce que tu possèdes" />
                <Kpi label="Crédits restant dus" value={formatEuros(data.liabilities_cents)} />
                <Kpi label="Patrimoine net" value={formatEuros(data.net_cents)} hint="Brut moins les crédits" />
                <Kpi label="Endettement" value={formatPercent(leverage)} hint="Crédits rapportés au patrimoine brut" />
            </div>

            <div className="grid2">
                <Card>
                    <h2 className={styles.cardTitle}>Du brut au net</h2>
                    <NetWorthBridge grossCents={data.total_cents} liabilitiesCents={data.liabilities_cents} />
                </Card>
                <Card>
                    <h2 className={styles.cardTitle}>Évolution</h2>
                    <NetWorthChart points={history.data ?? []} />
                </Card>
            </div>

            <Card>
                <h2 className={styles.cardTitle}>Crédits</h2>
                {loans.data.length === 0 ? (
                    <p className="muted">
                        Aucun crédit pour ce titulaire. Ajoute-en un dans l'admin, onglet Référentiels › Crédits.
                    </p>
                ) : (
                    <table className="table">
                        <thead>
                            <tr>
                                <th>Crédit</th>
                                <th className="num">Taux</th>
                                <th className="num">Prochaine échéance</th>
                                <th>Fin</th>
                                <th className="num">Restant dû</th>
                                <th className="num">Intérêts restants</th>
                            </tr>
                        </thead>
                        <tbody>
                            {loans.data.map((loan) => (
                                <tr key={loan.key}>
                                    <td>
                                        {loan.label} <span className="muted">· {loan.lender}</span>
                                    </td>
                                    <td className="num">{formatPercent(loan.annual_rate_percent)}</td>
                                    <td className="num">
                                        {loan.next_installment
                                            ? formatPreciseEuros(loan.next_installment.payment_cents + loan.next_installment.insurance_cents)
                                            : "—"}
                                    </td>
                                    <td>{formatDate(loan.end_on)}</td>
                                    <td className="num">{formatEuros(loan.outstanding_cents)}</td>
                                    <td className="num">{formatEuros(loan.remaining_interest_cents)}</td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                )}
            </Card>
            <p className="muted">
                Le net suit la valorisation des SCPI choisie en haut (retrait ou achat). Le capital restant dû est
                calculé depuis les conditions saisies dans l'admin ; les frais de dossier et de nantissement ne
                sont pas un actif.
            </p>
        </div>
    );
}
