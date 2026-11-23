import { Camera, CalendarDays, Home, MessageCircleHeart, Shirt } from "lucide-react";
import { NavLink, useNavigate } from "react-router-dom";

import { routes } from "../../routes/paths";
import styles from "./BottomNav.module.css";

export function BottomNav() {
  const navigate = useNavigate();

  return (
    <nav className={styles.bar} aria-label="Primary navigation">
      <NavLink
        aria-label="Home"
        className={({ isActive }) => [styles.link, isActive ? styles.linkActive : ""].join(" ")}
        end
        to={routes.dashboard}
      >
        <Home aria-hidden="true" size={22} />
        <span>Home</span>
      </NavLink>
      <NavLink
        aria-label="Wardrobe"
        className={({ isActive }) => [styles.link, isActive ? styles.linkActive : ""].join(" ")}
        to={routes.wardrobe}
      >
        <Shirt aria-hidden="true" size={22} />
        <span>Wardrobe</span>
      </NavLink>
      <button
        aria-label="Add a piece from a photo"
        className={styles.camera}
        onClick={() => navigate(`${routes.wardrobe}/new`)}
        type="button"
      >
        <Camera aria-hidden="true" size={22} />
      </button>
      <NavLink
        aria-label="Calendar"
        className={({ isActive }) => [styles.link, isActive ? styles.linkActive : ""].join(" ")}
        to={routes.calendar}
      >
        <CalendarDays aria-hidden="true" size={22} />
        <span>Calendar</span>
      </NavLink>
      <NavLink
        aria-label="Adèle"
        className={({ isActive }) => [styles.link, isActive ? styles.linkActive : ""].join(" ")}
        to={routes.stylist}
      >
        <MessageCircleHeart aria-hidden="true" size={22} />
        <span>Adèle</span>
      </NavLink>
    </nav>
  );
}
