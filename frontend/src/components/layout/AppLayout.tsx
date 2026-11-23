import { Outlet } from "react-router-dom";

import { BottomNav } from "./BottomNav";
import { Sidebar } from "./Sidebar";
import styles from "./AppLayout.module.css";

export function AppLayout() {
  return (
    <div className={styles.shell}>
      <a className="skipLink" href="#main-content">
        Skip to content
      </a>
      <Sidebar />
      <main className={styles.main} id="main-content">
        <div className={styles.content}>
          <Outlet />
        </div>
      </main>
      <BottomNav />
    </div>
  );
}
