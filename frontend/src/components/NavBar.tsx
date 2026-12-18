import { Link, NavLink, useLocation } from "react-router";
import { useQuery } from "@tanstack/react-query";
import { fetchOwners } from "@/api/endpoints";
import { useAuth } from "@/auth/AuthContext";
import { useFilters } from "@/state/filters";
import { Button } from "./Button";
import { SegmentedControl } from "./SegmentedControl";
import styles from "./NavBar.module.css";

const LINKS = [
    { to: "/", label: "Tableau de bord" },
    { to: "/patrimoine-net", label: "Patrimoine net" },
    { to: "/versements", label: "Versements" },
    { to: "/contrats", label: "Contrats" },
    { to: "/admin", label: "Admin" },
];

export function NavBar() {
    const { logout } = useAuth();
    const [filters, setFilters] = useFilters();
    const { search } = useLocation();
    const owners = useQuery({ queryKey: ["owners"], queryFn: fetchOwners });

    return (
        <header className={styles.bar}>
            <nav className={styles.inner}>
                <Link to={{ pathname: "/", search }} className={styles.brand}>
                    <span className={styles.logo}>€</span>
                    <span className={styles.name}>Patrimoine</span>
                </Link>
                <div className={styles.links}>
                    {LINKS.map((link) => (
                        <NavLink
                            key={link.to}
                            to={{ pathname: link.to, search }}
                            end={link.to === "/"}
                            className={({ isActive }) => `${styles.link} ${isActive ? styles.active : ""}`}
                        >
                            {link.label}
                        </NavLink>
                    ))}
                </div>
                <span className={styles.spacer} />
                <div className={styles.controls}>
                    <select
                        aria-label="Titulaire"
                        className={styles.select}
                        value={filters.owner}
                        onChange={(event) => setFilters({ owner: event.target.value })}
                    >
                        <option value="household">Foyer</option>
                        {owners.data?.map((owner) => (
                            <option key={owner.id} value={String(owner.id)}>
                                {owner.name}
                            </option>
                        ))}
                    </select>
                    <SegmentedControl
                        label="Valorisation des SCPI"
                        value={filters.valuation}
                        options={[
                            { value: "withdrawal", label: "SCPI : retrait" },
                            { value: "purchase", label: "SCPI : achat" },
                        ]}
                        onChange={(valuation) => setFilters({ valuation })}
                    />
                </div>
                <Button variant="secondary" className={styles.logout} onClick={() => void logout()}>
                    Déconnexion
                </Button>
            </nav>
        </header>
    );
}
