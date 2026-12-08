import { NavLink } from "react-router-dom";
import { useTranslation } from "react-i18next";

import { useAuth } from "../../contexts/AuthContext";
import { routes } from "../../routes/paths";
import { LanguageToggle } from "../common/LanguageToggle";
import { Logo } from "../common/Logo";
import styles from "./Sidebar.module.css";

const navItems = [
  { key: "nav.home", path: routes.dashboard },
  { key: "nav.wardrobe", path: routes.wardrobe },
  { key: "nav.outfits", path: routes.outfits },
  { key: "nav.calendar", path: routes.calendar },
  { key: "nav.adele", path: routes.stylist },
] as const;

export function Sidebar() {
  const { t } = useTranslation();
  const { logout, user } = useAuth();
  const displayName = user?.display_name ?? "Assortie";

  return (
    <aside className={styles.sidebar} aria-label={t("nav.primary")}>
      <div className={styles.brandRow}>
        <Logo className={styles.brand} />
        <div className={styles.languageMobile}>
          <LanguageToggle />
        </div>
      </div>

      <nav className={styles.nav}>
        {navItems.map((item) => (
          <NavLink
            aria-label={t(item.key)}
            className={({ isActive }) =>
              [styles.navLink, isActive ? styles.navLinkActive : ""]
                .filter(Boolean)
                .join(" ")
            }
            key={item.key}
            end={item.path === routes.dashboard}
            to={item.path}
          >
            {t(item.key)}
          </NavLink>
        ))}
      </nav>

      <div className={styles.footer}>
        <NavLink
          aria-label={t("nav.viewProfile", { name: displayName })}
          className={styles.profileLink}
          to={routes.profile}
        >
          {displayName}
        </NavLink>

        <button
          aria-label={t("nav.logout")}
          className={styles.logoutButton}
          onClick={logout}
          type="button"
        >
          {t("nav.logout")}
        </button>

        <div className={styles.footerLanguage}>
          <LanguageToggle />
        </div>

        <NavLink className={styles.footerLink} to={routes.accessibility}>
          {t("nav.accessibility")}
        </NavLink>
      </div>
    </aside>
  );
}
