import type { ButtonHTMLAttributes } from "react";
import styles from "./Button.module.css";

type Props = ButtonHTMLAttributes<HTMLButtonElement> & {
    variant?: "primary" | "secondary";
    size?: "normal" | "small";
};

export function Button({ variant = "primary", size = "normal", className = "", ...props }: Props) {
    return (
        <button
            className={`${styles.button} ${styles[variant]} ${size === "small" ? styles.small : ""} ${className}`}
            {...props}
        />
    );
}
