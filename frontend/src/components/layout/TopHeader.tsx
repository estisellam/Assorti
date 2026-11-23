import { Bell, Menu, Search, Sparkle } from "lucide-react";
import { useState } from "react";

import { getFirstName } from "../../utils/format";
import styles from "./TopHeader.module.css";

interface TopHeaderProps {
  displayName: string;
}

export function TopHeader({ displayName }: TopHeaderProps) {
  const [statusMessage, setStatusMessage] = useState("");

  function focusSearch(): void {
    const searchInput = document.querySelector<HTMLInputElement>('input[type="search"]');
    searchInput?.focus();
    setStatusMessage(searchInput ? "Search focused." : "Search is available on wardrobe pages.");
  }

  return (
    <header className={styles.header}>
      <div>
        <p className={styles.eyebrow}>Welcome back,</p>
        <h1 className={styles.title}>
          {getFirstName(displayName)}
          <Sparkle aria-hidden="true" className={styles.spark} size={34} />
        </h1>
      </div>
      <div className={styles.actions}>
        <button
          aria-label="Search"
          className={styles.iconButton}
          onClick={focusSearch}
          type="button"
        >
          <Search aria-hidden="true" size={28} />
        </button>
        <button
          aria-label="Notifications"
          className={styles.iconButton}
          onClick={() => setStatusMessage("No new notifications.")}
          type="button"
        >
          <Bell aria-hidden="true" size={27} />
          <span className={styles.notificationDot} />
        </button>
        <button
          aria-label="Menu"
          className={styles.iconButton}
          onClick={() => setStatusMessage("Primary navigation is available in the sidebar.")}
          type="button"
        >
          <Menu aria-hidden="true" size={30} />
        </button>
        <span className="srOnly" role="status">
          {statusMessage}
        </span>
      </div>
    </header>
  );
}
