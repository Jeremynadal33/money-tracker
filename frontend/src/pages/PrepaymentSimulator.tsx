import { useState, type FormEvent } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { fetchSummary, simulateLoan } from "@/api/endpoints";
import type { Loan, PrepaymentMode } from "@/api/types";
import { Button } from "@/components/Button";
import fieldStyles from "@/components/Field.module.css";
import { SegmentedControl } from "@/components/SegmentedControl";
import { formatDate, formatEuros, formatPercent, formatPreciseEuros } from "@/lib/format";
import { useFilters } from "@/state/filters";
import styles from "./LoansPage.module.css";

type Row = { id: number; amount: string; on: string; mode: PrepaymentMode };

const today = () => new Date().toISOString().slice(0, 10);
const cents = (amount: string) => Math.round(Number(amount.replace(",", ".")) * 100);
const MODES = [
    { value: "duration" as const, label: "Réduire la durée" },
    { value: "payment" as const, label: "Réduire la mensualité" },
];

function duration(months: number): string {
    const years = Math.floor(months / 12);
    const rest = months % 12;
    return [years ? `${years} an${years > 1 ? "s" : ""}` : "", rest ? `${rest} mois` : ""].filter(Boolean).join(" ") || "—";
}

/** Partial or full early repayments, each lowering either the duration or the installment. */
export function PrepaymentSimulator({ loan }: { loan: Loan }) {
    const [filters] = useFilters();
    const [rows, setRows] = useState<Row[]>([{ id: 1, amount: "10000", on: today(), mode: "duration" }]);
    const [nextId, setNextId] = useState(2);
    const summary = useQuery({ queryKey: ["summary", filters], queryFn: () => fetchSummary(filters) });
    const simulation = useMutation({
        mutationFn: () =>
            simulateLoan(
                loan.key,
                rows.map((row) => ({ on: row.on, amount_cents: cents(row.amount), mode: row.mode })),
            ),
    });
    const scpiRate = summary.data?.by_envelope.find((group) => group.key === "scpi")?.rate_percent ?? null;

    const change = (id: number, patch: Partial<Row>) =>
        setRows((current) => current.map((row) => (row.id === id ? { ...row, ...patch } : row)));

    function add() {
        setRows((current) => [...current, { id: nextId, amount: "5000", on: today(), mode: "duration" }]);
        setNextId(nextId + 1);
    }

    function submit(event: FormEvent) {
        event.preventDefault();
        if (rows.every((row) => cents(row.amount) > 0 && row.on)) simulation.mutate();
    }

    const result = simulation.data;
    const totalRepaid = rows.reduce((sum, row) => sum + Math.max(cents(row.amount), 0), 0);
    const yearlyGap = scpiRate === null ? null : (totalRepaid * (Number(loan.annual_rate_percent) - Number(scpiRate))) / 100;

    return (
        <div className="stack">
            <h3>Simuler des remboursements anticipés</h3>
            <form onSubmit={submit} className="stack">
                {rows.map((row, index) => (
                    <div key={row.id} className={styles.form}>
                        <label>
                            <span className="eyebrow">Montant n° {index + 1} (€)</span>
                            <input
                                className={fieldStyles.control}
                                inputMode="decimal"
                                value={row.amount}
                                onChange={(event) => change(row.id, { amount: event.target.value })}
                                aria-label={`Montant remboursé ${index + 1}`}
                            />
                        </label>
                        <label>
                            <span className="eyebrow">Le</span>
                            <input
                                className={fieldStyles.control}
                                type="date"
                                value={row.on}
                                onChange={(event) => change(row.id, { on: event.target.value })}
                                aria-label={`Date du remboursement ${index + 1}`}
                            />
                        </label>
                        <SegmentedControl
                            label={`Effet du remboursement ${index + 1}`}
                            value={row.mode}
                            options={MODES}
                            onChange={(mode) => change(row.id, { mode })}
                        />
                        {rows.length > 1 && (
                            <Button
                                type="button"
                                variant="secondary"
                                size="small"
                                onClick={() => setRows((current) => current.filter((other) => other.id !== row.id))}
                            >
                                Retirer
                            </Button>
                        )}
                    </div>
                ))}
                <div className={styles.form}>
                    <Button type="button" variant="secondary" onClick={add}>
                        Ajouter un remboursement
                    </Button>
                    <Button type="submit" disabled={simulation.isPending}>
                        Simuler
                    </Button>
                </div>
            </form>
            {simulation.isError && <p role="alert">{simulation.error.message}</p>}
            {result && (
                <>
                    <div className={styles.facts}>
                        <div className={styles.fact}>
                            <span className="eyebrow">Fin du prêt</span>
                            <span className={styles.factValue}>
                                {result.new_end_on ? formatDate(result.new_end_on) : "Soldé"}
                            </span>
                            <span className="muted">
                                au lieu du {formatDate(result.original_end_on)}
                                {result.months_saved !== 0 && ` · ${duration(Math.abs(result.months_saved))} ${result.months_saved > 0 ? "gagnés" : "perdus"}`}
                            </span>
                        </div>
                        <div className={styles.fact}>
                            <span className="eyebrow">Intérêts économisés</span>
                            <span className={styles.factValue}>{formatEuros(result.interest_saved_cents)}</span>
                        </div>
                        <div className={styles.fact}>
                            <span className="eyebrow">Indemnités</span>
                            <span className={styles.factValue}>{formatEuros(result.penalty_cents)}</span>
                        </div>
                        <div className={styles.fact}>
                            <span className="eyebrow">Gain net</span>
                            <span className={`${styles.factValue} ${result.net_saving_cents >= 0 ? "positive" : "negative"}`}>
                                {formatEuros(result.net_saving_cents)}
                            </span>
                        </div>
                    </div>
                    <table className="table">
                        <thead>
                            <tr>
                                <th>Le</th>
                                <th className="num">Montant</th>
                                <th>Effet</th>
                                <th className="num">Restant dû après</th>
                                <th className="num">Mensualité après</th>
                                <th className="num">Durée restante</th>
                                <th className="num">Indemnité</th>
                            </tr>
                        </thead>
                        <tbody>
                            {result.applied.map((item, index) => (
                                <tr key={index}>
                                    <td>{formatDate(item.on)}</td>
                                    <td className="num">{formatEuros(item.amount_cents)}</td>
                                    <td>{item.mode === "duration" ? "Durée réduite" : "Mensualité réduite"}</td>
                                    <td className="num">{formatEuros(item.balance_after_cents)}</td>
                                    <td className="num">{formatPreciseEuros(item.monthly_payment_cents)}</td>
                                    <td className="num">{duration(item.remaining_months)}</td>
                                    <td className="num">{formatEuros(item.penalty_cents)}</td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                    <p className="muted">
                        Rembourser évite {formatPercent(loan.annual_rate_percent)} d'intérêts par an sur la somme.
                        {scpiRate !== null && yearlyGap !== null && (
                            <>
                                {" "}
                                Gardée en SCPI à {formatPercent(scpiRate)} par an, elle rapporterait{" "}
                                {yearlyGap >= 0
                                    ? `${formatEuros(Math.round(yearlyGap))} de moins que ce que coûte le crédit`
                                    : `${formatEuros(Math.round(-yearlyGap))} de plus que ce que coûte le crédit`}{" "}
                                la première année.
                            </>
                        )}{" "}
                        Les montants portent sur l'ensemble du prêt, quelle que soit ta quote-part. Une indemnité
                        s'applique au-delà de 10 000 € remboursés sur 12 mois.
                    </p>
                </>
            )}
        </div>
    );
}
