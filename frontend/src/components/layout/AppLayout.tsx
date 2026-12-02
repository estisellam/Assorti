import { Outlet } from "react-router-dom";
import { useTranslation } from "react-i18next";

import { BackgroundAnalysisNotice } from "./BackgroundAnalysisNotice";
import { BottomNav } from "./BottomNav";
import { Sidebar } from "./Sidebar";
import styles from "./AppLayout.module.css";

export function AppLayout() {
  const { t } = useTranslation();

  return (
    <div className={styles.shell}>
      <a className="skipLink" href="#main-content">
        {t("nav.skip")}
      </a>
      <Sidebar />
      <main className={styles.main} id="main-content">
        <div className={styles.content}>
          <BackgroundAnalysisNotice />
          <Outlet />
        </div>
      </main>
      <BottomNav />
    </div>
  );
}
