import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { fetchLoanSchedule, fetchLoans } from "@/api/endpoints";
import type { Loan } from "@/api/types";
import { Button } from "@/components/Button";
import { Card } from "@/components/Card";
import { Kpi } from "@/components/Kpi";
import kpiStyles from "@/components/Kpi.module.css";
import { formatDate, formatEuros, formatPercent, formatPreciseEuros } from "@/lib/format";
import { useFilters } from "@/state/filters";
import { PrepaymentSimulator } from "./PrepaymentSimulator";
import styles from "./LoansPage.module.css";

function Fact({ label, value }: { label: string; value: string }) {
    return (
        <div className={styles.fact}>
            <span className="eyebrow">{label}</span>
            <span className={styles.factValue}>{value}</span>
        </div>
    );
}

function Schedule({ loanKey, owner, paid }: { loanKey: string; owner: string; paid: number }) {
    const schedule = useQuery({ queryKey: ["loan-schedule", loanKey, owner], queryFn: () => fetchLoanSchedule(loanKey, owner) });
    if (schedule.isPending) return <p className="muted">Chargement…</p>;
    if (schedule.isError) return <p role="alert">{schedule.error.message}</p>;
    return (
        <div className={styles.scroll}>
            <table className="table">
                <thead>
                    <tr>
                        <th>N°</th>
                        <th>Échéance</th>
                        <th className="num">Mensualité</th>
                        <th className="num">Intérêts</th>
                        <th className="num">Capital</th>
                        <th className="num">Restant dû</th>
                    </tr>
                </thead>
                <tbody>
                    {schedule.data.map((item) => (
                        <tr key={item.number} className={item.number <= paid ? styles.past : undefined}>
                            <td>{item.number}</td>
                            <td>{formatDate(item.due_on)}</td>
                            <td className="num">{formatPreciseEuros(item.payment_cents + item.insurance_cents)}</td>
                            <td className="num">{formatPreciseEuros(item.interest_cents)}</td>
                            <td className="num">{formatPreciseEuros(item.principal_cents)}</td>
                            <td className="num">{formatPreciseEuros(item.balance_cents)}</td>
                        </tr>
                    ))}
                </tbody>
            </table>
        </div>
    );
}

function LoanCard({ loan, owner }: { loan: Loan; owner: string }) {
    const [open, setOpen] = useState(false);
    const next = loan.next_installment;
    return (
        <Card>
            <div className={styles.head}>
                <h2 className={styles.title}>{loan.label}</h2>
                <span className="muted">
                    {loan.lender} · {formatPercent(loan.annual_rate_percent)} fixe · débloqué le {formatDate(loan.funded_on)}
                    {Number(loan.share_percent) !== 100 && ` · ${Number(loan.share_percent)} %`}
                </span>
            </div>
            <div className={styles.progress} role="img" aria-label={`Remboursé à ${formatPercent(loan.repaid_percent)}`}>
                <div className={styles.bar} style={{ width: `${Number(loan.repaid_percent)}%` }} />
            </div>
            <div className={styles.facts}>
                <Fact label="Capital restant dû" value={formatEuros(loan.outstanding_cents)} />
                <Fact label="Remboursé" value={formatPercent(loan.repaid_percent)} />
                <Fact
                    label="Prochaine échéance"
                    value={next ? `${formatPreciseEuros(next.payment_cents + next.insurance_cents)} · ${formatDate(next.due_on)}` : "—"}
                />
                <Fact label="Intérêts restants" value={formatEuros(loan.remaining_interest_cents)} />
                <Fact label="Fin du prêt" value={formatDate(loan.end_on)} />
                <Fact label="Échéances payées" value={`${loan.payments_made} / ${loan.term_months}`} />
            </div>
            <Button variant="secondary" size="small" onClick={() => setOpen(!open)}>
                {open ? "Masquer l'échéancier" : "Voir l'échéancier"}
            </Button>
            {open && <Schedule loanKey={loan.key} owner={owner} paid={loan.payments_made} />}
            <PrepaymentSimulator loan={loan} />
        </Card>
    );
}

export function LoansPage() {
    const [filters] = useFilters();
    const loans = useQuery({ queryKey: ["loans", filters.owner], queryFn: () => fetchLoans(filters.owner) });

    if (loans.isPending) return <p className="muted">Chargement…</p>;
    if (loans.isError) return <p role="alert">{loans.error.message}</p>;

    const outstanding = loans.data.reduce((sum, loan) => sum + loan.outstanding_cents, 0);
    const monthly = loans.data.reduce((sum, loan) => sum + (loan.next_installment?.payment_cents ?? 0) + (loan.next_installment?.insurance_cents ?? 0), 0);
    const interest = loans.data.reduce((sum, loan) => sum + loan.remaining_interest_cents, 0);

    return (
        <div className="stack">
            <h1>Crédits</h1>
            {loans.data.length === 0 ? (
                <Card>
                    <p className="muted">
                        Aucun crédit pour ce titulaire. Ajoute-en un dans l'admin, onglet Référentiels › Crédits.
                    </p>
                </Card>
            ) : (
                <>
                    <div className={kpiStyles.row}>
                        <Kpi label="Capital restant dû" value={formatEuros(outstanding)} />
                        <Kpi label="Mensualités" value={formatPreciseEuros(monthly)} hint="Prochaine échéance, assurance comprise" />
                        <Kpi label="Intérêts restants" value={formatEuros(interest)} />
                    </div>
                    {loans.data.map((loan) => (
                        <LoanCard key={loan.key} loan={loan} owner={filters.owner} />
                    ))}
                </>
            )}
        </div>
    );
}
