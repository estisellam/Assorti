import { ChevronRight, Sparkle } from "lucide-react";
import { useNavigate } from "react-router-dom";

import { Card } from "../common/Card";
import { routes } from "../../routes/paths";
import styles from "./QuoteBanner.module.css";

export function QuoteBanner() {
  const navigate = useNavigate();

  return (
    <Card className={styles.banner}>
      <Sparkle aria-hidden="true" className={styles.icon} size={27} />
      <p className={styles.text}>
        Great style starts with knowing what's already in your closet.
      </p>
      <button
        className={styles.action}
        onClick={() => navigate(routes.outfits)}
        type="button"
      >
        Discover outfits
      </button>
      <ChevronRight aria-hidden="true" className={styles.chevron} size={20} />
    </Card>
  );
}
