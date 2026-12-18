import { useEffect, useState, type FormEvent } from "react";
import { useQuery } from "@tanstack/react-query";
import { createOwnership, fetchContracts, fetchLoans, fetchOwners, updateOwnership } from "@/api/endpoints";
import type { Ownership } from "@/api/types";
import { Button } from "@/components/Button";
import { Modal } from "@/components/Modal";
import fieldStyles from "@/components/Field.module.css";

const ALL = { owner: "household", valuation: "withdrawal" } as const;
const TOTAL_HUNDREDTHS = 10_000;

type Line = { owner_id: string; share_percent: string };

const hundredths = (percent: string) => Math.round((Number(percent.replace(",", ".")) || 0) * 100);

type Props = { ownership: Ownership | null; onSaved: () => void; onClose: () => void };

export function OwnershipForm({ ownership, onSaved, onClose }: Props) {
    const contracts = useQuery({ queryKey: ["contracts", ALL], queryFn: () => fetchContracts(ALL) });
    const loans = useQuery({ queryKey: ["loans", ALL.owner], queryFn: () => fetchLoans(ALL.owner) });
    const owners = useQuery({ queryKey: ["owners"], queryFn: fetchOwners });
    const [contractKey, setContractKey] = useState(ownership?.contract_key ?? "");
    const [from, setFrom] = useState(ownership?.effective_from ?? "");
    const [to, setTo] = useState(ownership?.effective_to ?? "");
    const [lines, setLines] = useState<Line[]>(
        ownership
            ? ownership.shares.map((s) => ({ owner_id: String(s.owner_id), share_percent: String(Number(s.share_percent)) }))
            : [{ owner_id: "", share_percent: "100" }],
    );
    const defaultOwnerId = owners.data?.find((o) => o.is_default)?.id;
    // A new contract starts at 100 % for the default owner, once the owners are known
    useEffect(() => {
        if (!ownership && defaultOwnerId !== undefined) {
            setLines((current) =>
                current.length === 1 && current[0].owner_id === ""
                    ? [{ ...current[0], owner_id: String(defaultOwnerId) }]
                    : current,
            );
        }
    }, [ownership, defaultOwnerId]);
    const [error, setError] = useState<string | null>(null);
    const [saving, setSaving] = useState(false);

    const total = lines.reduce((sum, line) => sum + hundredths(line.share_percent), 0);
    const ownerIds = lines.map((line) => line.owner_id);
    const duplicated = new Set(ownerIds).size !== ownerIds.length;
    const valid = total === TOTAL_HUNDREDTHS && !duplicated && lines.every((line) => line.owner_id !== "");

    const update = (index: number, change: Partial<Line>) =>
        setLines((current) => current.map((line, i) => (i === index ? { ...line, ...change } : line)));

    async function submit(event: FormEvent) {
        event.preventDefault();
        setSaving(true);
        setError(null);
        const payload = {
            contract_key: contractKey,
            effective_from: from,
            effective_to: to || null,
            shares: lines.map((line) => ({
                owner_id: Number(line.owner_id),
                share_percent: line.share_percent.trim().replace(",", "."),
            })),
        };
        try {
            if (ownership) await updateOwnership(ownership.id, payload);
            else await createOwnership(payload);
            onSaved();
            onClose();
        } catch (e) {
            setError(e instanceof Error ? e.message : String(e));
        } finally {
            setSaving(false);
        }
    }

    return (
        <Modal title={`${ownership ? "Modifier" : "Ajouter"} · Quote-part d'un contrat`} onClose={onClose}>
            <form onSubmit={submit} style={{ display: "flex", flexDirection: "column", gap: 14 }}>
                <label className={fieldStyles.field}>
                    <span className="eyebrow">Contrat</span>
                    <select
                        className={fieldStyles.control}
                        aria-label="Contrat"
                        required
                        disabled={ownership !== null}
                        value={contractKey}
                        onChange={(event) => setContractKey(event.target.value)}
                    >
                        <option value="">—</option>
                        {contracts.data?.map((contract) => (
                            <option key={contract.key} value={contract.key}>
                                {contract.provider} · {contract.label}
                            </option>
                        ))}
                        {loans.data?.map((loan) => (
                            <option key={loan.key} value={`loan:${loan.key}`}>
                                Crédit · {loan.label}
                            </option>
                        ))}
                    </select>
                </label>
                <label className={fieldStyles.field}>
                    <span className="eyebrow">Du</span>
                    <input
                        className={fieldStyles.control}
                        aria-label="Du"
                        type="date"
                        required
                        value={from}
                        onChange={(event) => setFrom(event.target.value)}
                    />
                </label>
                <label className={fieldStyles.field}>
                    <span className="eyebrow">Au (inclus) (facultatif)</span>
                    <input
                        className={fieldStyles.control}
                        aria-label="Au (inclus)"
                        type="date"
                        value={to}
                        onChange={(event) => setTo(event.target.value)}
                    />
                </label>
                <fieldset style={{ border: "1px solid var(--color-border)", borderRadius: 9, padding: 12 }}>
                    <legend className="eyebrow">Titulaires</legend>
                    <div className="stack" style={{ gap: 8 }}>
                        {lines.map((line, index) => (
                            <div key={index} style={{ display: "flex", gap: 8, alignItems: "center" }}>
                                <select
                                    className={fieldStyles.control}
                                    aria-label={`Titulaire ${index + 1}`}
                                    value={line.owner_id}
                                    onChange={(event) => update(index, { owner_id: event.target.value })}
                                >
                                    <option value="">—</option>
                                    {owners.data?.map((owner) => (
                                        <option key={owner.id} value={String(owner.id)}>
                                            {owner.name}
                                        </option>
                                    ))}
                                </select>
                                <input
                                    className={fieldStyles.control}
                                    style={{ width: 90 }}
                                    inputMode="decimal"
                                    aria-label={`Part ${index + 1} (%)`}
                                    value={line.share_percent}
                                    onChange={(event) => update(index, { share_percent: event.target.value })}
                                />
                                <span>%</span>
                                <Button
                                    type="button"
                                    size="small"
                                    variant="secondary"
                                    disabled={lines.length === 1}
                                    onClick={() => setLines((current) => current.filter((_, i) => i !== index))}
                                >
                                    Retirer
                                </Button>
                            </div>
                        ))}
                        <div className="toolbar">
                            <Button
                                type="button"
                                size="small"
                                variant="secondary"
                                onClick={() => setLines((current) => [...current, { owner_id: "", share_percent: "" }])}
                            >
                                Ajouter un titulaire
                            </Button>
                            <span className={valid ? "muted" : "negative"} role="status">
                                Total : {total / 100} % {total === TOTAL_HUNDREDTHS ? "" : "(il faut 100 %)"}
                            </span>
                        </div>
                        {duplicated && (
                            <span className="negative" role="alert">
                                Un titulaire ne peut apparaître qu'une fois.
                            </span>
                        )}
                    </div>
                </fieldset>
                {error && (
                    <p role="alert" className="negative" style={{ margin: 0 }}>
                        {error}
                    </p>
                )}
                <div className="toolbar" style={{ justifyContent: "flex-end" }}>
                    <Button type="button" variant="secondary" onClick={onClose}>
                        Annuler
                    </Button>
                    <Button type="submit" disabled={saving || !valid}>
                        Enregistrer
                    </Button>
                </div>
            </form>
        </Modal>
    );
}
