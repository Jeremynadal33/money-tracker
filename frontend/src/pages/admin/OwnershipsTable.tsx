import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { deleteOwnership, exportUrl, fetchContracts, fetchOwners, fetchOwnerships } from "@/api/endpoints";
import type { Ownership } from "@/api/types";
import { Button } from "@/components/Button";
import { formatDate } from "@/lib/format";
import { OwnershipForm } from "./OwnershipForm";

const ALL = { owner: "household", valuation: "withdrawal" } as const;

export function OwnershipsTable({ help }: { help?: string }) {
    const queryClient = useQueryClient();
    const ownerships = useQuery({ queryKey: ["ownerships"], queryFn: fetchOwnerships });
    const contracts = useQuery({ queryKey: ["contracts", ALL], queryFn: () => fetchContracts(ALL) });
    const owners = useQuery({ queryKey: ["owners"], queryFn: fetchOwners });
    const [editing, setEditing] = useState<Ownership | "new" | null>(null);
    // A share change rebuilds gold: every figure may move
    const refreshAll = () => void queryClient.invalidateQueries();
    const remove = useMutation({ mutationFn: deleteOwnership, onSuccess: refreshAll });

    const contractLabel = (key: string) => {
        if (key.startsWith("loan:")) return `Crédit · ${key.slice("loan:".length)}`;
        const contract = contracts.data?.find((c) => c.key === key);
        return contract ? `${contract.provider} · ${contract.label}` : key;
    };
    const ownerName = (id: number) => owners.data?.find((o) => o.id === id)?.name ?? String(id);

    return (
        <div className="stack" style={{ gap: 12 }}>
            {help && (
                <p className="muted" style={{ margin: 0 }}>
                    {help}
                </p>
            )}
            <div className="toolbar">
                <Button size="small" onClick={() => setEditing("new")}>
                    Ajouter
                </Button>
                <a href={exportUrl("ownerships")} download>
                    Exporter en CSV
                </a>
            </div>
            {remove.isError && (
                <p role="alert" className="negative" style={{ margin: 0 }}>
                    {remove.error.message}
                </p>
            )}
            <table className="table">
                <thead>
                    <tr>
                        <th>Contrat</th>
                        <th>Titulaires</th>
                        <th>Du</th>
                        <th>Au (inclus)</th>
                        <th />
                    </tr>
                </thead>
                <tbody>
                    {ownerships.data?.map((ownership) => (
                        <tr key={ownership.id}>
                            <td>{contractLabel(ownership.contract_key)}</td>
                            <td>
                                {ownership.shares
                                    .map((share) => `${ownerName(share.owner_id)} ${Number(share.share_percent)} %`)
                                    .join(" · ")}
                            </td>
                            <td>{formatDate(ownership.effective_from)}</td>
                            <td>{ownership.effective_to ? formatDate(ownership.effective_to) : <span className="muted">—</span>}</td>
                            <td className="num">
                                <div className="toolbar" style={{ justifyContent: "flex-end", gap: 6 }}>
                                    <Button size="small" variant="secondary" onClick={() => setEditing(ownership)}>
                                        Modifier
                                    </Button>
                                    <Button
                                        size="small"
                                        variant="secondary"
                                        onClick={() => {
                                            if (confirm("Supprimer cette quote-part ?")) remove.mutate(ownership.id);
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
                <OwnershipForm
                    ownership={editing === "new" ? null : editing}
                    onSaved={refreshAll}
                    onClose={() => setEditing(null)}
                />
            )}
        </div>
    );
}
