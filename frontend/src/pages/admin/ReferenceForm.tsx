import { useState, type FormEvent } from "react";
import { useQuery } from "@tanstack/react-query";
import { fetchContract, fetchContracts, fetchOwners } from "@/api/endpoints";
import type { ReferenceRow } from "@/api/types";
import { Button } from "@/components/Button";
import { Modal } from "@/components/Modal";
import fieldStyles from "@/components/Field.module.css";
import type { FieldSpec, TableSpec } from "./referenceTables";

const ALL = { owner: "household", valuation: "withdrawal" } as const;
type Values = Record<string, string>;
type Allocation = { support: string; percent: string };

function initialValues(spec: TableSpec, row: ReferenceRow | null): Values {
    const values: Values = {};
    for (const field of spec.fields) {
        const raw = row?.[field.name];
        if (raw === null || raw === undefined) values[field.name] = "";
        else if (field.type === "euros") values[field.name] = String(Number(raw) / 100);
        else values[field.name] = String(raw);
    }
    return values;
}

function toPayload(spec: TableSpec, values: Values): Record<string, unknown> {
    const payload: Record<string, unknown> = {};
    for (const field of spec.fields) {
        const value = values[field.name].trim().replace(",", ".");
        if (value === "") payload[field.name] = null;
        else if (field.type === "euros") payload[field.name] = Math.round(Number(value) * 100);
        else if (field.type === "int" || field.type === "owner") payload[field.name] = Number(value);
        else payload[field.name] = value;
    }
    return payload;
}

function Input({ field, value, onChange }: { field: FieldSpec; value: string; onChange: (value: string) => void }) {
    const contracts = useQuery({ queryKey: ["contracts", ALL], queryFn: () => fetchContracts(ALL), enabled: field.type === "contract" });
    const owners = useQuery({ queryKey: ["owners"], queryFn: fetchOwners, enabled: field.type === "owner" });
    const common = { className: fieldStyles.control, value, required: !field.optional, "aria-label": field.label };
    if (field.type === "select" || field.type === "contract" || field.type === "owner") {
        const options: [string, string][] =
            field.type === "select"
                ? Object.entries(field.options ?? {})
                : field.type === "contract"
                  ? (contracts.data ?? []).map((c) => [c.key, `${c.provider} · ${c.label}`])
                  : (owners.data ?? []).map((o) => [String(o.id), o.name]);
        return (
            <select {...common} onChange={(event) => onChange(event.target.value)}>
                <option value="">—</option>
                {options.map(([key, label]) => (
                    <option key={key} value={key}>
                        {label}
                    </option>
                ))}
            </select>
        );
    }
    return (
        <input
            {...common}
            type={field.type === "date" ? "date" : "text"}
            inputMode={field.type === "text" || field.type === "date" ? undefined : "decimal"}
            onChange={(event) => onChange(event.target.value)}
        />
    );
}

function AllocationsEditor({
    contractKey,
    allocations,
    onChange,
}: {
    contractKey: string;
    allocations: Allocation[];
    onChange: (allocations: Allocation[]) => void;
}) {
    const contract = useQuery({
        queryKey: ["contract", contractKey, ALL],
        queryFn: () => fetchContract(contractKey, ALL),
        enabled: contractKey !== "",
    });
    if (!contractKey || !contract.data) return null;
    const percentOf = (support: string) => allocations.find((a) => a.support === support)?.percent ?? "";
    const total = allocations.reduce((sum, a) => sum + (Number(a.percent.replace(",", ".")) || 0), 0);
    return (
        <fieldset style={{ border: "1px solid var(--color-border)", borderRadius: 9, padding: 12 }}>
            <legend className="eyebrow">Répartition (%) — vide : comme le contrat · total {total} %</legend>
            {contract.data.holdings.map((holding) => (
                <label key={holding.support} style={{ display: "flex", gap: 8, alignItems: "center", fontSize: 13 }}>
                    <input
                        className={fieldStyles.control}
                        style={{ width: 80 }}
                        inputMode="decimal"
                        value={percentOf(holding.support)}
                        onChange={(event) => {
                            const others = allocations.filter((a) => a.support !== holding.support);
                            const percent = event.target.value;
                            onChange(percent ? [...others, { support: holding.support, percent }] : others);
                        }}
                    />
                    {holding.support}
                </label>
            ))}
        </fieldset>
    );
}

type Props = {
    spec: TableSpec;
    row: ReferenceRow | null;
    onSubmit: (payload: Record<string, unknown>) => Promise<unknown>;
    onClose: () => void;
};

export function ReferenceForm({ spec, row, onSubmit, onClose }: Props) {
    const [values, setValues] = useState(() => initialValues(spec, row));
    const [allocations, setAllocations] = useState<Allocation[]>(
        ((row?.allocations as Allocation[] | undefined) ?? []).map((a) => ({ ...a, percent: String(a.percent) })),
    );
    const [error, setError] = useState<string | null>(null);
    const [saving, setSaving] = useState(false);

    async function submit(event: FormEvent) {
        event.preventDefault();
        setSaving(true);
        setError(null);
        const payload = toPayload(spec, values);
        if (spec.name === "scheduled_payments") {
            payload.allocations = allocations.map((a) => ({ support: a.support, percent: a.percent.replace(",", ".") }));
        }
        try {
            await onSubmit(payload);
            onClose();
        } catch (e) {
            setError(e instanceof Error ? e.message : String(e));
        } finally {
            setSaving(false);
        }
    }

    return (
        <Modal title={`${row ? "Modifier" : "Ajouter"} · ${spec.label}`} onClose={onClose}>
            <form onSubmit={submit} style={{ display: "flex", flexDirection: "column", gap: 14 }}>
                {spec.fields.map((field) => (
                    <label key={field.name} className={fieldStyles.field}>
                        <span className="eyebrow">
                            {field.label}
                            {field.optional ? " (facultatif)" : ""}
                        </span>
                        <Input
                            field={field}
                            value={values[field.name]}
                            onChange={(value) => setValues((current) => ({ ...current, [field.name]: value }))}
                        />
                    </label>
                ))}
                {spec.name === "scheduled_payments" && (
                    <AllocationsEditor
                        contractKey={values.contract_key}
                        allocations={allocations}
                        onChange={setAllocations}
                    />
                )}
                {error && (
                    <p role="alert" className="negative" style={{ margin: 0 }}>
                        {error}
                    </p>
                )}
                <div className="toolbar" style={{ justifyContent: "flex-end" }}>
                    <Button type="button" variant="secondary" onClick={onClose}>
                        Annuler
                    </Button>
                    <Button type="submit" disabled={saving}>
                        Enregistrer
                    </Button>
                </div>
            </form>
        </Modal>
    );
}
