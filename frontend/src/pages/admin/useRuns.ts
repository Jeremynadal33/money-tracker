import { useEffect, useRef } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { fetchRuns } from "@/api/endpoints";

/** Runs of the sources, polled while one is running; every query is refreshed when it ends. */
export function useRuns() {
    const queryClient = useQueryClient();
    const runs = useQuery({
        queryKey: ["runs"],
        queryFn: fetchRuns,
        refetchInterval: (query) => (query.state.data?.some((run) => run.status === "running") ? 2000 : false),
    });
    const running = runs.data?.some((run) => run.status === "running") ?? false;
    const wasRunning = useRef(running);
    useEffect(() => {
        if (wasRunning.current && !running) void queryClient.invalidateQueries();
        wasRunning.current = running;
    }, [running, queryClient]);
    return runs;
}
