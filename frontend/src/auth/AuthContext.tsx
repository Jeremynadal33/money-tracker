import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import * as api from "@/api/endpoints";
import { setUnauthorizedHandler } from "@/api/client";

type AuthState = {
    authenticated: boolean;
    loading: boolean;
    login: (password: string) => Promise<void>;
    logout: () => Promise<void>;
};

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
    const [authenticated, setAuthenticated] = useState(false);
    const [loading, setLoading] = useState(true);

    useEffect(() => {
        api.probeSession()
            .then(() => setAuthenticated(true))
            .catch(() => setAuthenticated(false))
            .finally(() => setLoading(false));
    }, []);

    useEffect(() => {
        setUnauthorizedHandler(() => setAuthenticated(false));
        return () => setUnauthorizedHandler(null);
    }, []);

    const login = useCallback(async (password: string) => {
        await api.login(password);
        setAuthenticated(true);
    }, []);

    const logout = useCallback(async () => {
        try {
            await api.logout();
        } finally {
            setAuthenticated(false);
        }
    }, []);

    const value = useMemo(() => ({ authenticated, loading, login, logout }), [authenticated, loading, login, logout]);
    return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
    const context = useContext(AuthContext);
    if (!context) throw new Error("useAuth must be used inside AuthProvider");
    return context;
}
