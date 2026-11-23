import {
  CalendarDays,
  ChevronRight,
  Home,
  LogOut,
  MessageCircleHeart,
  Shirt,
  Sparkles,
} from "lucide-react";
import { NavLink } from "react-router-dom";

import { useAuth } from "../../contexts/AuthContext";
import { routes } from "../../routes/paths";
import { resolveMediaUrl } from "../../utils/imageUrl";
import { Logo } from "../common/Logo";
import styles from "./Sidebar.module.css";

const navItems = [
  { label: "Home", path: routes.dashboard, icon: Home },
  { label: "Wardrobe", path: routes.wardrobe, icon: Shirt },
  { label: "Outfits", path: routes.outfits, icon: Sparkles },
  { label: "Calendar", path: routes.calendar, icon: CalendarDays },
  { label: "Adèle", path: routes.stylist, icon: MessageCircleHeart },
];

export function Sidebar() {
  const { logout, user } = useAuth();
  const displayName = user?.display_name ?? "Assortie";
  const initial = displayName.charAt(0).toUpperCase();
  const avatarUrl = resolveMediaUrl(user?.avatar_url ?? null);

  return (
    <aside className={styles.sidebar} aria-label="Primary navigation">
      <Logo className={styles.brand} />

      <nav className={styles.nav}>
        {navItems.map((item) => {
          const Icon = item.icon;
          return (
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
              <Icon aria-hidden="true" size={25} />
              <span>{item.label}</span>
            </NavLink>
          );
        })}
      </nav>

      <div className={styles.footer}>
        <div className={styles.divider} />
        <NavLink
          aria-label={`${displayName}, view profile`}
          className={styles.profile}
          to={routes.profile}
        >
          <span className={styles.avatar}>
            {avatarUrl ? <img alt={`${displayName} profile`} src={avatarUrl} /> : initial}
          </span>
          <div className={styles.profileText}>
            <div className={styles.profileName}>{displayName}</div>
            <div className={styles.profileLink}>View profile</div>
          </div>
          <ChevronRight aria-hidden="true" color="var(--color-blush)" size={18} />
        </NavLink>

        <button
          aria-label="Log out"
          className={styles.logoutButton}
          onClick={logout}
          type="button"
        >
          <LogOut aria-hidden="true" size={18} />
          <span>Log out</span>
        </button>

        <NavLink className={styles.footerLink} to={routes.accessibility}>
          Accessibility statement
        </NavLink>
      </div>
    </aside>
  );
}
