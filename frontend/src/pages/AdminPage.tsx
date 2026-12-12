import { useQuery } from "@tanstack/react-query";
import { fetchIssues } from "@/api/endpoints";
import { Card } from "@/components/Card";
import { ReferencesCard } from "./admin/ReferencesCard";
import { RunsCard } from "./admin/RunsCard";
import { SourcesCard } from "./admin/SourcesCard";
import { useRuns } from "./admin/useRuns";

export function AdminPage() {
    const runs = useRuns();
    const issues = useQuery({ queryKey: ["issues"], queryFn: fetchIssues });
    const running = new Set(runs.data?.filter((run) => run.status === "running").map((run) => run.source));

    return (
        <div className="stack">
            <h1>Admin</h1>
            <SourcesCard running={running} />
            {issues.data && issues.data.length > 0 && (
                <Card>
                    <h2 style={{ fontSize: 26, marginBottom: 12 }}>À vérifier</h2>
                    <ul style={{ margin: 0, paddingLeft: 20, display: "flex", flexDirection: "column", gap: 4 }}>
                        {issues.data.map((issue, index) => (
                            <li key={index}>{issue.message}</li>
                        ))}
                    </ul>
                </Card>
            )}
            <ReferencesCard />
            <RunsCard runs={runs.data ?? []} />
        </div>
    );
}
