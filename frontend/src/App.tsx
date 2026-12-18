import { BrowserRouter, Navigate, Route, Routes } from "react-router";
import { AuthProvider } from "@/auth/AuthContext";
import { RequireAuth } from "@/auth/RequireAuth";
import { AppLayout } from "@/components/AppLayout";
import { AdminPage } from "@/pages/AdminPage";
import { ContractDetailPage } from "@/pages/ContractDetailPage";
import { ContractsPage } from "@/pages/ContractsPage";
import { ContributionsPage } from "@/pages/ContributionsPage";
import { DashboardPage } from "@/pages/DashboardPage";
import { LoansPage } from "@/pages/LoansPage";
import { LoginPage } from "@/pages/LoginPage";

export function App() {
    return (
        <BrowserRouter>
            <AuthProvider>
                <Routes>
                    <Route path="/login" element={<LoginPage />} />
                    <Route element={<RequireAuth />}>
                        <Route element={<AppLayout />}>
                            <Route path="/" element={<DashboardPage />} />
                            <Route path="/versements" element={<ContributionsPage />} />
                            <Route path="/contrats" element={<ContractsPage />} />
                            <Route path="/contrats/:key" element={<ContractDetailPage />} />
                            <Route path="/credits" element={<LoansPage />} />
                            <Route path="/admin" element={<AdminPage />} />
                        </Route>
                    </Route>
                    <Route path="*" element={<Navigate to="/" replace />} />
                </Routes>
            </AuthProvider>
        </BrowserRouter>
    );
}
