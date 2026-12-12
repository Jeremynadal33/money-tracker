import { useCallback, useMemo } from "react";
import { useSearchParams } from "react-router";
import type { Filters } from "@/api/endpoints";
import type { Valuation } from "@/api/types";

const STORAGE_KEY = "money-tracker:filters";
const DEFAULTS: Filters = { owner: "household", valuation: "withdrawal" };

function stored(): Partial<Filters> {
    try {
        return JSON.parse(localStorage.getItem(STORAGE_KEY) ?? "{}");
    } catch {
        return {};
    }
}

/** Owner and SCPI valuation: kept in the URL to share a view, and remembered across visits. */
export function useFilters(): [Filters, (change: Partial<Filters>) => void] {
    const [params, setParams] = useSearchParams();
    const filters = useMemo<Filters>(() => {
        const remembered = { ...DEFAULTS, ...stored() };
        return {
            owner: params.get("owner") ?? remembered.owner,
            valuation: (params.get("valuation") as Valuation | null) ?? remembered.valuation,
        };
    }, [params]);

    const update = useCallback(
        (change: Partial<Filters>) => {
            const next = { ...filters, ...change };
            localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
            setParams(
                (current) => {
                    const copy = new URLSearchParams(current);
                    copy.set("owner", next.owner);
                    copy.set("valuation", next.valuation);
                    return copy;
                },
                { replace: true },
            );
        },
        [filters, setParams],
    );
    return [filters, update];
}
