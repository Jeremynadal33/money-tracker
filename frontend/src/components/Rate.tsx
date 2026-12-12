import { METHOD_LABELS, labelOf } from "@/lib/labels";
import { formatPercent } from "@/lib/format";

const APPROXIMATE = new Set(["xirr_estimated", "approx"]);

/** An annual return with how it was computed, as a tooltip and a marker when approximate. */
export function Rate({ value, method, coverage }: { value: string | null; method?: string; coverage?: string | null }) {
    const parts = [method ? labelOf(METHOD_LABELS, method) : null, coverage ? `calculé sur ${coverage} %` : null];
    const title = parts.filter(Boolean).join(" · ");
    const tone = value === null ? "muted" : Number(value) >= 0 ? "positive" : "negative";
    return (
        <span className={tone} title={title || undefined}>
            {formatPercent(value, true)}
            {method && APPROXIMATE.has(method) && <span aria-label="estimé"> ≈</span>}
        </span>
    );
}
