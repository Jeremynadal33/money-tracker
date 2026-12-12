import type { ReactNode } from "react";
import { Card } from "./Card";
import styles from "./Kpi.module.css";

export function Kpi({ label, value, hint }: { label: string; value: ReactNode; hint?: ReactNode }) {
    return (
        <Card className={styles.kpi}>
            <span className="eyebrow">{label}</span>
            <span className={styles.value}>{value}</span>
            {hint && <span className={styles.hint}>{hint}</span>}
        </Card>
    );
}
