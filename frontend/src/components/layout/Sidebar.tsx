import { NavLink } from "react-router-dom";

import { useAuth } from "../../contexts/AuthContext";
import { routes } from "../../routes/paths";
import { Logo } from "../common/Logo";
import styles from "./Sidebar.module.css";

const navItems = [
  { label: "Home", path: routes.dashboard },
  { label: "Wardrobe", path: routes.wardrobe },
  { label: "Outfits", path: routes.outfits },
  { label: "Calendar", path: routes.calendar },
  { label: "Adèle", path: routes.stylist },
];

export function Sidebar() {
  const { logout, user } = useAuth();
  const displayName = user?.display_name ?? "Assortie";

  return (
    <aside className={styles.sidebar} aria-label="Primary navigation">
      <Logo className={styles.brand} />

      <nav className={styles.nav}>
        {navItems.map((item) => (
          <NavLink
            aria-label={item.label}
            className={({ isActive }) =>
              [styles.navLink, isActive ? styles.navLinkActive : ""]
                .filter(Boolean)
                .join(" ")
            }
            key={item.label}
            end={item.path === routes.dashboard}
            to={item.path}
          >
            {item.label}
          </NavLink>
        ))}
      </nav>

      <div className={styles.footer}>
        <NavLink
          aria-label={`${displayName}, view profile`}
          className={styles.profileLink}
          to={routes.profile}
        >
          {displayName}
        </NavLink>

        <button
          aria-label="Log out"
          className={styles.logoutButton}
          onClick={logout}
          type="button"
        >
          Log out
        </button>

        <NavLink className={styles.footerLink} to={routes.accessibility}>
          Accessibility
        </NavLink>
      </div>
    </aside>
  );
}
