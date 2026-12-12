import { Navigate, Outlet } from "react-router";
import { useAuth } from "./AuthContext";

export function RequireAuth() {
    const { authenticated, loading } = useAuth();
    if (loading) return null;
    return authenticated ? <Outlet /> : <Navigate to="/login" replace />;
}
