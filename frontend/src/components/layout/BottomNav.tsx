import { CalendarDays, Camera, Home, MessageCircleHeart, Shirt, Sparkles } from "lucide-react";
import { useTranslation } from "react-i18next";
import { NavLink, useNavigate } from "react-router-dom";

import { routes } from "../../routes/paths";
import styles from "./BottomNav.module.css";

export function BottomNav() {
  const { t } = useTranslation();
  const navigate = useNavigate();

  return (
    <nav className={styles.bar} aria-label={t("nav.primary")}>
      <NavLink
        aria-label={t("nav.home")}
        className={({ isActive }) => [styles.link, isActive ? styles.linkActive : ""].join(" ")}
        end
        to={routes.dashboard}
      >
        <Home aria-hidden="true" size={22} />
        <span>{t("nav.home")}</span>
      </NavLink>
      <NavLink
        aria-label={t("nav.wardrobe")}
        className={({ isActive }) => [styles.link, isActive ? styles.linkActive : ""].join(" ")}
        to={routes.wardrobe}
      >
        <Shirt aria-hidden="true" size={22} />
        <span>{t("nav.wardrobe")}</span>
      </NavLink>
      <NavLink
        aria-label={t("nav.outfits")}
        className={({ isActive }) => [styles.link, isActive ? styles.linkActive : ""].join(" ")}
        to={routes.outfits}
      >
        <Sparkles aria-hidden="true" size={22} />
        <span>{t("nav.outfits")}</span>
      </NavLink>
      <NavLink
        aria-label={t("nav.calendar")}
        className={({ isActive }) => [styles.link, isActive ? styles.linkActive : ""].join(" ")}
        to={routes.calendar}
      >
        <CalendarDays aria-hidden="true" size={22} />
        <span>{t("nav.calendar")}</span>
      </NavLink>
      <button
        aria-label={t("nav.addPhoto")}
        className={styles.camera}
        onClick={() => navigate(`${routes.wardrobe}/new`)}
        type="button"
      >
        <Camera aria-hidden="true" size={22} />
      </button>
      <NavLink
        aria-label={t("nav.adele")}
        className={({ isActive }) => [styles.link, isActive ? styles.linkActive : ""].join(" ")}
        to={routes.stylist}
      >
        <MessageCircleHeart aria-hidden="true" size={22} />
        <span>{t("nav.adele")}</span>
      </NavLink>
    </nav>
  );
}
