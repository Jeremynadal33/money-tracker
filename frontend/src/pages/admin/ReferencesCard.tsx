import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
    createOwner,
    createReference,
    deleteReference,
    exportUrl,
    fetchContracts,
    fetchOwners,
    fetchReferences,
    fetchSupports,
    updateReference,
} from "@/api/endpoints";
import type { ReferenceRow } from "@/api/types";
import { Button } from "@/components/Button";
import { Card } from "@/components/Card";
import fieldStyles from "@/components/Field.module.css";
import { SegmentedControl } from "@/components/SegmentedControl";
import { formatDate, formatEuros, formatPreciseEuros } from "@/lib/format";
import { ASSET_CLASS_LABELS, labelOf } from "@/lib/labels";
import { OwnershipsTable } from "./OwnershipsTable";
import { ReferenceForm } from "./ReferenceForm";
import { TABLES, type FieldSpec, type TableSpec } from "./referenceTables";

const ALL = { owner: "household", valuation: "withdrawal" } as const;
const SUPPORTS_TAB = "supports";
const OPEN_PERIOD_START = "2000-01-01";

function useRefreshAll() {
    const queryClient = useQueryClient();
    // A reference change rebuilds gold: every figure may move
    return () => void queryClient.invalidateQueries();
}

function Cell({ field, value }: { field: FieldSpec; value: unknown }) {
    const contracts = useQuery({ queryKey: ["contracts", ALL], queryFn: () => fetchContracts(ALL), enabled: field.type === "contract" });
    const owners = useQuery({ queryKey: ["owners"], queryFn: fetchOwners, enabled: field.type === "owner" });
    if (value === null || value === undefined || value === "") return <span className="muted">—</span>;
    switch (field.type) {
        case "date":
            return <>{formatDate(String(value))}</>;
        case "euros":
            return <>{formatPreciseEuros(Number(value))}</>;
        case "select":
            return <>{labelOf(field.options ?? {}, String(value))}</>;
        case "contract": {
            const contract = contracts.data?.find((c) => c.key === value);
            return <>{contract ? `${contract.provider} · ${contract.label}` : String(value)}</>;
        }
        case "owner":
            return <>{owners.data?.find((o) => o.id === value)?.name ?? String(value)}</>;
        default: {
            const text = String(value);
            return text.startsWith("http") ? (
                <a href={text} target="_blank" rel="noreferrer">
                    lien
                </a>
            ) : (
                <>{text}</>
            );
        }
    }
}

function ReferenceTable({ spec }: { spec: TableSpec }) {
    const refreshAll = useRefreshAll();
    const rows = useQuery({ queryKey: ["references", spec.name], queryFn: () => fetchReferences(spec.name) });
    const [editing, setEditing] = useState<ReferenceRow | "new" | null>(null);
    const remove = useMutation({ mutationFn: (id: number) => deleteReference(spec.name, id), onSuccess: refreshAll });

    async function save(payload: Record<string, unknown>) {
        if (editing === "new") await createReference(spec.name, payload);
        else if (editing) await updateReference(spec.name, editing.id, payload);
        refreshAll();
    }

    return (
        <div className="stack" style={{ gap: 12 }}>
            {spec.help && <p className="muted" style={{ margin: 0 }}>{spec.help}</p>}
            <div className="toolbar">
                <Button size="small" onClick={() => setEditing("new")}>
                    Ajouter
                </Button>
                <a href={exportUrl(spec.name)} download>
                    Exporter en CSV
                </a>
            </div>
            <table className="table">
                <thead>
                    <tr>
                        {spec.fields.map((field) => (
                            <th key={field.name}>{field.label}</th>
                        ))}
                        <th />
                    </tr>
                </thead>
                <tbody>
                    {rows.data?.map((row) => (
                        <tr key={row.id}>
                            {spec.fields.map((field) => (
                                <td key={field.name}>
                                    <Cell field={field} value={row[field.name]} />
                                </td>
                            ))}
                            <td className="num">
                                <div className="toolbar" style={{ justifyContent: "flex-end", gap: 6 }}>
                                    <Button size="small" variant="secondary" onClick={() => setEditing(row)}>
                                        Modifier
                                    </Button>
                                    <Button
                                        size="small"
                                        variant="secondary"
                                        onClick={() => {
                                            if (confirm("Supprimer cette ligne ?")) remove.mutate(row.id);
                                        }}
                                    >
                                        Supprimer
                                    </Button>
                                </div>
                            </td>
                        </tr>
                    ))}
                </tbody>
            </table>
            {editing && (
                <ReferenceForm
                    spec={spec}
                    row={editing === "new" ? null : editing}
                    onSubmit={save}
                    onClose={() => setEditing(null)}
                />
            )}
        </div>
    );
}

function SupportsTable() {
    const refreshAll = useRefreshAll();
    const supports = useQuery({ queryKey: ["supports"], queryFn: fetchSupports });
    const classes = useQuery({ queryKey: ["references", "asset_classes"], queryFn: () => fetchReferences("asset_classes") });
    const classify = useMutation({
        mutationFn: async ({ support, assetClass }: { support: string; assetClass: string }) => {
            const today = new Date().toISOString().slice(0, 10);
            const current = classes.data?.find(
                (row) =>
                    row.support === support &&
                    String(row.effective_from) <= today &&
                    (!row.effective_to || String(row.effective_to) >= today),
            );
            if (current) return updateReference("asset_classes", current.id, { asset_class: assetClass });
            return createReference("asset_classes", {
                support,
                asset_class: assetClass,
                effective_from: OPEN_PERIOD_START,
            });
        },
        onSuccess: refreshAll,
    });

    return (
        <div className="stack" style={{ gap: 12 }}>
            <p className="muted" style={{ margin: 0 }}>
                Supports détenus aujourd'hui, les non classés en premier. Changer la classe modifie la période en
                vigueur ; l'onglet « Classes d'actif » permet de dater un changement.
            </p>
            {classify.isError && (
                <p role="alert" className="negative">
                    {classify.error.message}
                </p>
            )}
            <table className="table">
                <thead>
                    <tr>
                        <th>Support</th>
                        <th className="num">Valeur</th>
                        <th>Classe d'actif</th>
                    </tr>
                </thead>
                <tbody>
                    {supports.data?.map((support) => (
                        <tr key={support.support}>
                            <td>{support.support}</td>
                            <td className="num">{formatEuros(support.value_cents)}</td>
                            <td>
                                <select
                                    aria-label={`Classe de ${support.support}`}
                                    className={fieldStyles.control}
                                    value={support.asset_class}
                                    disabled={classify.isPending}
                                    onChange={(event) =>
                                        classify.mutate({ support: support.support, assetClass: event.target.value })
                                    }
                                >
                                    {Object.entries(ASSET_CLASS_LABELS).map(([key, label]) => (
                                        <option key={key} value={key}>
                                            {label}
                                        </option>
                                    ))}
                                </select>
                            </td>
                        </tr>
                    ))}
                </tbody>
            </table>
        </div>
    );
}

function OwnersPanel() {
    const queryClient = useQueryClient();
    const owners = useQuery({ queryKey: ["owners"], queryFn: fetchOwners });
    const [name, setName] = useState("");
    const add = useMutation({
        mutationFn: createOwner,
        onSuccess: () => {
            setName("");
            void queryClient.invalidateQueries({ queryKey: ["owners"] });
        },
    });
    return (
        <div className="toolbar">
            <span className="eyebrow">Titulaires</span>
            {owners.data?.map((owner) => (
                <span key={owner.id}>
                    {owner.name}
                    {owner.is_default && <span className="muted"> (par défaut)</span>}
                </span>
            ))}
            <form
                className="toolbar"
                onSubmit={(event) => {
                    event.preventDefault();
                    if (name.trim()) add.mutate(name.trim());
                }}
            >
                <input
                    className={fieldStyles.control}
                    aria-label="Nouveau titulaire"
                    placeholder="Nouveau titulaire"
                    value={name}
                    onChange={(event) => setName(event.target.value)}
                />
                <Button size="small" type="submit">
                    Ajouter
                </Button>
            </form>
            {add.isError && <span className="negative">{add.error.message}</span>}
        </div>
    );
}

export function ReferencesCard() {
    const [tab, setTab] = useState(SUPPORTS_TAB);
    const spec = TABLES.find((table) => table.name === tab);
    return (
        <Card>
            <h2 style={{ fontSize: 26, marginBottom: 12 }}>Référentiels</h2>
            <div className="stack" style={{ gap: 16 }}>
                <SegmentedControl
                    label="Référentiel"
                    value={tab}
                    options={[
                        { value: SUPPORTS_TAB, label: "Supports" },
                        ...TABLES.map((table) => ({ value: table.name, label: table.label })),
                    ]}
                    onChange={setTab}
                />
                {tab === "ownerships" && <OwnersPanel />}
                {tab === "ownerships" ? (
                    <OwnershipsTable help={spec?.help} />
                ) : spec ? (
                    <ReferenceTable key={spec.name} spec={spec} />
                ) : (
                    <SupportsTable />
                )}
            </div>
        </Card>
    );
}
