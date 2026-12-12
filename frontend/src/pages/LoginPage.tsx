import { useState, type FormEvent } from "react";
import { Navigate, useNavigate } from "react-router";
import { ApiError } from "@/api/client";
import { useAuth } from "@/auth/AuthContext";
import { Button } from "@/components/Button";
import { Card } from "@/components/Card";
import { Field } from "@/components/Field";
import styles from "./LoginPage.module.css";

export function LoginPage() {
    const { authenticated, login } = useAuth();
    const navigate = useNavigate();
    const [password, setPassword] = useState("");
    const [error, setError] = useState<string | null>(null);
    const [submitting, setSubmitting] = useState(false);

    if (authenticated) return <Navigate to="/" replace />;

    async function handleSubmit(event: FormEvent) {
        event.preventDefault();
        setError(null);
        setSubmitting(true);
        try {
            await login(password);
            navigate("/", { replace: true });
        } catch (e) {
            setError(e instanceof ApiError ? e.message : "Erreur inattendue, réessayer");
        } finally {
            setSubmitting(false);
        }
    }

    return (
        <div className={styles.screen}>
            <Card className={styles.card}>
                <form className={styles.form} onSubmit={handleSubmit}>
                    <h1>Patrimoine</h1>
                    <Field
                        label="Mot de passe"
                        type="password"
                        autoFocus
                        value={password}
                        onChange={(e) => setPassword(e.target.value)}
                        required
                    />
                    <Button type="submit" disabled={submitting}>
                        Se connecter
                    </Button>
                    {error && (
                        <p role="alert" className={styles.error}>
                            {error}
                        </p>
                    )}
                </form>
            </Card>
        </div>
    );
}
