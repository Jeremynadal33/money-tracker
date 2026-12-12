import styles from "./SegmentedControl.module.css";

type Option<T extends string> = { value: T; label: string };
type Props<T extends string> = { label: string; value: T; options: Option<T>[]; onChange: (value: T) => void };

export function SegmentedControl<T extends string>({ label, value, options, onChange }: Props<T>) {
    return (
        <div role="radiogroup" aria-label={label} className={styles.group}>
            {options.map((option) => (
                <button
                    key={option.value}
                    type="button"
                    role="radio"
                    aria-checked={option.value === value}
                    className={`${styles.option} ${option.value === value ? styles.selected : ""}`}
                    onClick={() => onChange(option.value)}
                >
                    {option.label}
                </button>
            ))}
        </div>
    );
}
