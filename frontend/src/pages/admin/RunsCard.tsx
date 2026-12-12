import type { Run } from "@/api/types";
import { Badge } from "@/components/Badge";
import { Card } from "@/components/Card";
import { formatDateTime } from "@/lib/format";
import { TRIGGER_LABELS, labelOf } from "@/lib/labels";

const TONES = { running: "warning", success: "good", failed: "critical" } as const;
const STATUS = { running: "En cours", success: "Réussi", failed: "Échec" };

export function RunsCard({ runs }: { runs: Run[] }) {
    return (
        <Card>
            <h2 style={{ fontSize: 26, marginBottom: 12 }}>Exécutions</h2>
            {runs.length === 0 ? (
                <p className="muted">Aucune exécution depuis l'app.</p>
            ) : (
                <table className="table">
                    <thead>
                        <tr>
                            <th>Début</th>
                            <th>Source</th>
                            <th>Déclencheur</th>
                            <th>Statut</th>
                            <th>Détail</th>
                        </tr>
                    </thead>
                    <tbody>
                        {runs.map((run) => (
                            <tr key={run.id}>
                                <td>{formatDateTime(run.started_at)}</td>
                                <td>{run.source}</td>
                                <td>{labelOf(TRIGGER_LABELS, run.trigger)}</td>
                                <td>
                                    <Badge tone={TONES[run.status]}>{STATUS[run.status]}</Badge>
                                </td>
                                <td className="muted" style={{ wordBreak: "break-word" }}>
                                    {run.detail}
                                </td>
                            </tr>
                        ))}
                    </tbody>
                </table>
            )}
        </Card>
    );
}
