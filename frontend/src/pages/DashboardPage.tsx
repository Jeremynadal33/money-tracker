import { useQuery } from "@tanstack/react-query";
import { Link, useLocation } from "react-router";
import { fetchHistory, fetchSummary } from "@/api/endpoints";
import { BreakdownCard } from "@/components/BreakdownCard";
import { Card } from "@/components/Card";
import { Kpi } from "@/components/Kpi";
import kpiStyles from "@/components/Kpi.module.css";
import { Rate } from "@/components/Rate";
import { ValueChart } from "@/components/ValueChart";
import { assetClassColor, envelopeColor, providerColor } from "@/lib/colors";
import { formatDate, formatEuros, formatPercent } from "@/lib/format";
import { ASSET_CLASS_LABELS, ENVELOPE_LABELS, labelOf } from "@/lib/labels";
import { useFilters } from "@/state/filters";
import styles from "./DashboardPage.module.css";

export function DashboardPage() {
    const [filters] = useFilters();
    const { search } = useLocation();
    const summary = useQuery({ queryKey: ["summary", filters], queryFn: () => fetchSummary(filters) });
    const history = useQuery({ queryKey: ["history", filters], queryFn: () => fetchHistory(filters) });

    if (summary.isPending) return <p className="muted">Chargement…</p>;
    if (summary.isError) return <p role="alert">Impossible de charger le patrimoine : {summary.error.message}</p>;
    const data = summary.data;
    const stale = data.freshness.filter((source) => source.stale);
    const hasDebt = data.liabilities_cents > 0;
    const gainPercent = data.invested_cents ? (data.gain_cents * 100) / data.invested_cents : null;

    return (
        <div className="stack">
            <header className={styles.header}>
                <span className="eyebrow">Valorisé au {formatDate(data.valued_on)}</span>
                <h1>Patrimoine</h1>
            </header>

            {stale.length > 0 && (
                <div role="status" className={styles.stale}>
                    Données à mettre à jour :{" "}
                    {stale
                        .map((s) => `${s.label} (${s.age_days === null ? "jamais" : `${s.age_days} j`})`)
                        .join(", ")}{" "}
                    — <Link to="/admin">aller à l'admin</Link>
                </div>
            )}

            <div className={kpiStyles.row}>
                {hasDebt ? (
                    <>
                        <Kpi label="Patrimoine brut" value={formatEuros(data.total_cents)} />
                        <Kpi
                            label="Patrimoine net"
                            value={formatEuros(data.net_cents)}
                            hint={
                                <>
                                    Après {formatEuros(data.liabilities_cents)} de crédits restant dus —{" "}
                                    <Link to={{ pathname: "/credits", search }}>détail</Link>
                                </>
                            }
                        />
                    </>
                ) : (
                    <Kpi label="Patrimoine total" value={formatEuros(data.total_cents)} />
                )}
                <Kpi
                    label="Versé"
                    value={formatEuros(data.invested_cents)}
                    hint="Contrats qui suivent les versements"
                />
                <Kpi
                    label="Plus-value latente"
                    value={
                        <span className={data.gain_cents >= 0 ? "positive" : "negative"}>
                            {formatEuros(data.gain_cents)}
                        </span>
                    }
                    hint={gainPercent === null ? undefined : formatPercent(gainPercent, true)}
                />
                <Kpi
                    label="Rendement annuel moyen"
                    value={<Rate value={data.rate_percent} coverage={data.coverage_percent} />}
                    hint={
                        data.coverage_percent
                            ? `Calculé sur ${formatPercent(data.coverage_percent)} du patrimoine (hors compte courant)`
                            : undefined
                    }
                />
            </div>

            <Card>
                <h2 className={styles.cardTitle}>{hasDebt ? "Brut, net et versements" : "Valeur et versements"}</h2>
                <ValueChart points={history.data ?? []} />
            </Card>

            <div className="grid2">
                <BreakdownCard
                    title="Par classe d'actif"
                    groups={data.by_asset_class}
                    label={(key) => labelOf(ASSET_CLASS_LABELS, key)}
                    color={assetClassColor}
                />
                <BreakdownCard
                    title="Par entreprise"
                    groups={data.by_provider}
                    label={(key) => key}
                    color={providerColor}
                />
                <BreakdownCard
                    title="Par enveloppe"
                    groups={data.by_envelope}
                    label={(key) => labelOf(ENVELOPE_LABELS, key)}
                    color={envelopeColor}
                />
            </div>
            <p className="muted">
                Par classe d'actif, chaque support reprend le rendement de son contrat : les sources ne donnent
                pas de rendement annualisé par support. ≈ signale un rendement estimé.
            </p>
        </div>
    );
}
