import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { fetchSources, refreshSource } from "@/api/endpoints";
import type { Run, Source } from "@/api/types";
import { Badge } from "@/components/Badge";
import { Button } from "@/components/Button";
import { Card } from "@/components/Card";
import { formatDate, formatDateTime } from "@/lib/format";
import { UpdateModal } from "./UpdateModal";

function RunBadge({ run }: { run: Run | null }) {
    if (!run) return <span className="muted">—</span>;
    if (run.status === "running") return <Badge tone="warning">En cours…</Badge>;
    if (run.status === "failed")
        return (
            <Badge tone="critical" title={run.detail ?? undefined}>
                ✕ Échec {formatDateTime(run.finished_at)}
            </Badge>
        );
    return <Badge tone="good">✓ {formatDateTime(run.finished_at)}</Badge>;
}

function Age({ source }: { source: Source }) {
    if (source.age_days === null) return <Badge tone="critical">✕ Jamais</Badge>;
    const text = source.age_days === 0 ? "Aujourd'hui" : `Il y a ${source.age_days} j`;
    return source.stale ? <Badge tone="warning">! {text}</Badge> : <Badge tone="good">{text}</Badge>;
}

export function SourcesCard({ running }: { running: Set<string> }) {
    const queryClient = useQueryClient();
    const sources = useQuery({ queryKey: ["sources"], queryFn: fetchSources });
    const [open, setOpen] = useState<Source | null>(null);
    const refresh = useMutation({
        mutationFn: refreshSource,
        onSuccess: () => {
            void queryClient.invalidateQueries({ queryKey: ["runs"] });
            void queryClient.invalidateQueries({ queryKey: ["sources"] });
        },
    });

    return (
        <Card>
            <h2 style={{ fontSize: 26, marginBottom: 12 }}>Sources</h2>
            <table className="table cards">
                <thead>
                    <tr>
                        <th>Source</th>
                        <th>Données au</th>
                        <th>Fraîcheur</th>
                        <th>Dernier import</th>
                        <th>Dernière exécution</th>
                        <th />
                    </tr>
                </thead>
                <tbody>
                    {sources.data?.map((source) => (
                        <tr key={source.name}>
                            <td>
                                <strong>{source.label}</strong>
                            </td>
                            <td data-label="Données au">{formatDate(source.valued_on)}</td>
                            <td data-label="Fraîcheur">
                                <Age source={source} />
                                <span className="muted"> / {source.max_age_days} j</span>
                            </td>
                            <td data-label="Dernier import">{formatDateTime(source.last_landed_at)}</td>
                            <td data-label="Exécution">
                                <RunBadge run={source.last_run} />
                            </td>
                            <td className="num actions">
                                {source.mode === "fetch" ? (
                                    <div className="toolbar" style={{ justifyContent: "flex-end" }}>
                                        <Button
                                            size="small"
                                            disabled={running.has(source.name) || refresh.isPending}
                                            onClick={() => refresh.mutate(source.name)}
                                        >
                                            Rafraîchir
                                        </Button>
                                        <Button size="small" variant="secondary" onClick={() => setOpen(source)}>
                                            ?
                                        </Button>
                                    </div>
                                ) : (
                                    <Button size="small" disabled={running.has(source.name)} onClick={() => setOpen(source)}>
                                        {source.mode === "upload" ? "Déposer un relevé" : "Coller le JSON"}
                                    </Button>
                                )}
                            </td>
                        </tr>
                    ))}
                </tbody>
            </table>
            {refresh.isError && (
                <p role="alert" className="negative">
                    {refresh.error.message}
                </p>
            )}
            {open && <UpdateModal source={open} onClose={() => setOpen(null)} />}
        </Card>
    );
}
