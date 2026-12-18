import { useState, type FormEvent } from "react";
import { useQuery } from "@tanstack/react-query";
import { fetchPrepayment, fetchSummary } from "@/api/endpoints";
import type { Loan } from "@/api/types";
import { Button } from "@/components/Button";
import fieldStyles from "@/components/Field.module.css";
import { formatDate, formatEuros, formatPercent } from "@/lib/format";
import { useFilters } from "@/state/filters";
import styles from "./LoansPage.module.css";

type Request = { amountCents: number; on: string };

const today = () => new Date().toISOString().slice(0, 10);

/** Early repayment of the whole loan: installments stay the same, so the loan ends sooner. */
export function PrepaymentSimulator({ loan }: { loan: Loan }) {
    const [filters] = useFilters();
    const [amount, setAmount] = useState("10000");
    const [on, setOn] = useState(today());
    const [request, setRequest] = useState<Request | null>(null);
    const summary = useQuery({ queryKey: ["summary", filters], queryFn: () => fetchSummary(filters) });
    const result = useQuery({
        queryKey: ["prepayment", loan.key, request],
        queryFn: () => fetchPrepayment(loan.key, request!.amountCents, request!.on),
        enabled: request !== null,
    });
    const scpiRate = summary.data?.by_envelope.find((group) => group.key === "scpi")?.rate_percent ?? null;

    function submit(event: FormEvent) {
        event.preventDefault();
        const cents = Math.round(Number(amount.replace(",", ".")) * 100);
        if (cents > 0) setRequest({ amountCents: cents, on });
    }

    const yearlyGap =
        result.data && scpiRate !== null
            ? (result.data.amount_cents * (Number(loan.annual_rate_percent) - Number(scpiRate))) / 100
            : null;

    return (
        <div className="stack">
            <h3>Simuler un remboursement anticipé</h3>
            <form onSubmit={submit} className={styles.form}>
                <label>
                    <span className="eyebrow">Montant remboursé (€)</span>
                    <input
                        className={fieldStyles.control}
                        inputMode="decimal"
                        value={amount}
                        onChange={(event) => setAmount(event.target.value)}
                        aria-label="Montant remboursé"
                    />
                </label>
                <label>
                    <span className="eyebrow">Le</span>
                    <input
                        className={fieldStyles.control}
                        type="date"
                        value={on}
                        onChange={(event) => setOn(event.target.value)}
                        aria-label="Date du remboursement"
                    />
                </label>
                <Button type="submit">Simuler</Button>
            </form>
            {result.isError && <p role="alert">{result.error.message}</p>}
            {result.data && (
                <div className={styles.facts}>
                    <div className={styles.fact}>
                        <span className="eyebrow">Capital restant dû après</span>
                        <span className={styles.factValue}>{formatEuros(result.data.balance_after_cents)}</span>
                    </div>
                    <div className={styles.fact}>
                        <span className="eyebrow">Nouvelle fin</span>
                        <span className={styles.factValue}>
                            {result.data.new_end_on ? formatDate(result.data.new_end_on) : "Soldé"}
                        </span>
                        <span className="muted">{result.data.months_saved} mois gagnés</span>
                    </div>
                    <div className={styles.fact}>
                        <span className="eyebrow">Intérêts économisés</span>
                        <span className={styles.factValue}>{formatEuros(result.data.interest_saved_cents)}</span>
                    </div>
                    <div className={styles.fact}>
                        <span className="eyebrow">Indemnité de remboursement</span>
                        <span className={styles.factValue}>{formatEuros(result.data.penalty_cents)}</span>
                    </div>
                    <div className={styles.fact}>
                        <span className="eyebrow">Gain net</span>
                        <span className={`${styles.factValue} ${result.data.net_saving_cents >= 0 ? "positive" : "negative"}`}>
                            {formatEuros(result.data.net_saving_cents)}
                        </span>
                    </div>
                </div>
            )}
            {result.data && (
                <p className="muted">
                    Rembourser évite {formatPercent(loan.annual_rate_percent)} d'intérêts par an sur la somme.
                    {scpiRate !== null && yearlyGap !== null && (
                        <>
                            {" "}
                            Gardée placée en SCPI à {formatPercent(scpiRate)} par an, elle rapporterait{" "}
                            {yearlyGap >= 0
                                ? `${formatEuros(Math.round(yearlyGap))} de moins que ce que coûte le crédit`
                                : `${formatEuros(Math.round(-yearlyGap))} de plus que ce que coûte le crédit`}{" "}
                            la première année.
                        </>
                    )}{" "}
                    Le montant porte sur l'ensemble du prêt, quelle que soit ta quote-part.
                </p>
            )}
        </div>
    );
}
