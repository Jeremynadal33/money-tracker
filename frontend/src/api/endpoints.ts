import { request } from "./client";
import type {
    Contract,
    ContractDetail,
    Contribution,
    HistoryPoint,
    Installment,
    Issue,
    Loan,
    Owner,
    Ownership,
    OwnershipPayload,
    PrepaymentInput,
    ReferenceRow,
    Run,
    Simulation,
    Source,
    Summary,
    Support,
    Valuation,
} from "./types";

export type Filters = { owner: string; valuation: Valuation };

const json = (body: unknown): RequestInit => ({
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
});

function query(params: Record<string, string | undefined>): string {
    const entries = Object.entries(params).filter((entry): entry is [string, string] => entry[1] !== undefined);
    return entries.length ? `?${new URLSearchParams(entries)}` : "";
}

export const login = (password: string) =>
    request("/auth/login", { method: "POST", body: new URLSearchParams({ password }) });
export const logout = () => request("/auth/logout", { method: "POST" });
export const probeSession = () => request("/auth/me", undefined, { notifyUnauthorized: false });

export const fetchSummary = (f: Filters) => request<Summary>(`/portfolio/summary${query(f)}`);
export const fetchHistory = (f: Filters, groupBy?: "provider" | "envelope") =>
    request<HistoryPoint[]>(`/portfolio/history${query({ ...f, group_by: groupBy })}`);
export const fetchContributions = (owner: string, period: "month" | "year", groupBy: "provider" | "asset_class") =>
    request<Contribution[]>(`/portfolio/contributions${query({ owner, period, group_by: groupBy })}`);
export const fetchLoans = (owner: string) => request<Loan[]>(`/portfolio/loans${query({ owner })}`);
export const fetchLoanSchedule = (key: string, owner: string) =>
    request<Installment[]>(`/portfolio/loans/${encodeURIComponent(key)}/schedule${query({ owner })}`);
export const simulateLoan = (key: string, prepayments: PrepaymentInput[]) =>
    request<Simulation>(`/portfolio/loans/${encodeURIComponent(key)}/simulation`, {
        method: "POST",
        ...json({ prepayments }),
    });
export const fetchContracts = (f: Filters) => request<Contract[]>(`/contracts${query(f)}`);
export const fetchContract = (key: string, f: Filters) =>
    request<ContractDetail>(`/contracts/${encodeURIComponent(key)}${query(f)}`);

export const fetchSources = () => request<Source[]>("/admin/sources");
export const fetchRuns = () => request<Run[]>("/admin/runs");
export const fetchIssues = () => request<Issue[]>("/admin/issues");
export const fetchSupports = () => request<Support[]>("/admin/supports");
export const fetchOwners = () => request<Owner[]>("/admin/owners");
export const createOwner = (name: string) => request<Owner>("/admin/owners", { method: "POST", ...json({ name }) });

export const refreshSource = (name: string) => request<Run>(`/admin/sources/${name}/refresh`, { method: "POST" });
export const pasteSource = (name: string, text: string) =>
    request<Run>(`/admin/sources/${name}/paste`, { method: "POST", ...json({ text }) });
export function uploadSource(name: string, file: File): Promise<Run> {
    const body = new FormData();
    body.append("file", file);
    return request<Run>(`/admin/sources/${name}/upload`, { method: "POST", body });
}

export const fetchReferences = (table: string) => request<ReferenceRow[]>(`/admin/references/${table}`);
export const createReference = (table: string, row: Record<string, unknown>) =>
    request<ReferenceRow>(`/admin/references/${table}`, { method: "POST", ...json(row) });
export const updateReference = (table: string, id: number, row: Record<string, unknown>) =>
    request<ReferenceRow>(`/admin/references/${table}/${id}`, { method: "PUT", ...json(row) });
export const deleteReference = (table: string, id: number) =>
    request(`/admin/references/${table}/${id}`, { method: "DELETE" });
export const exportUrl = (table: string) => `/api/v1/admin/references/${table}/export`;

export const fetchOwnerships = () => request<Ownership[]>("/admin/ownerships");
export const createOwnership = (body: OwnershipPayload) =>
    request<Ownership>("/admin/ownerships", { method: "POST", ...json(body) });
export const updateOwnership = (id: number, body: OwnershipPayload) =>
    request<Ownership>(`/admin/ownerships/${id}`, { method: "PUT", ...json(body) });
export const deleteOwnership = (id: number) => request(`/admin/ownerships/${id}`, { method: "DELETE" });
