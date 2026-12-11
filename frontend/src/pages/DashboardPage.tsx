import { useState } from "react";
import { useTranslation } from "react-i18next";

import { AddAPieceCard } from "../components/dashboard/AddAPieceCard";
import { AskAdeleCard } from "../components/dashboard/AskAdeleCard";
import { DashboardHeader } from "../components/dashboard/DashboardHeader";
import { DashboardSkeleton } from "../components/dashboard/DashboardSkeleton";
import { RecentlyAdded } from "../components/dashboard/RecentlyAdded";
import { TodayStrip } from "../components/dashboard/TodayStrip";
import { TodaysLook } from "../components/dashboard/TodaysLook";
import { WardrobeColorPalette } from "../components/dashboard/WardrobeColorPalette";
import { useAuth } from "../contexts/AuthContext";
import { useToast } from "../contexts/ToastContext";
import { useDashboardData } from "../hooks/useDashboardData";
import styles from "./DashboardPage.module.css";

function isNeedingReview(status: string | null | undefined, reviewNeeded: boolean | undefined): boolean {
  return Boolean(
    reviewNeeded ||
      status === "pending_review" ||
      status === "scene_review" ||
      status === "failed",
  );
}

export function DashboardPage() {
  const { t } = useTranslation();
  const { user } = useAuth();
  const { data, error, isLoading } = useDashboardData();
  const { showToast } = useToast();
  const [lookIndex, setLookIndex] = useState(0);

  if (isLoading) {
    return <DashboardSkeleton />;
  }

  if (error || !data) {
    return (
      <div className={styles.error} role="alert">
        {error || t("home.unavailable")}
      </div>
    );
  }

  const reviewCount = data.clothingItems.filter((item) =>
    isNeedingReview(item.analysis_status, item.review_needed),
  ).length;

  const outfitsWithItems = data.recentOutfits.filter((outfit) => outfit.clothing_items.length > 0);
  const activeLook = outfitsWithItems[lookIndex % Math.max(outfitsWithItems.length, 1)] ?? null;

  function handleAnotherIdea(): void {
    setLookIndex((current) => current + 1);
  }

  function handleWearToday(): void {
    showToast(t("home.markedToday"));
  }

  const hasColors = data.clothingItems.some((item) => item.color);

  return (
    <div className={styles.page}>
      <section className={styles.section}>
        <DashboardHeader
          displayName={user?.display_name ?? t("greeting.there")}
          itemCount={data.stats.clothingItems}
          outfitCount={data.stats.outfits}
        />
      </section>

      <section className={styles.section}>
        <TodayStrip />
      </section>

      <section className={styles.section}>
        <TodaysLook
          onAnotherIdea={handleAnotherIdea}
          onWearToday={handleWearToday}
          outfit={activeLook}
        />
      </section>

      <section className={styles.section}>
        <div className={styles.twoColumn}>
          <AddAPieceCard reviewCount={reviewCount} />
          <AskAdeleCard />
        </div>
      </section>

      {hasColors ? (
        <section className={styles.section}>
          <WardrobeColorPalette clothingItems={data.clothingItems} />
        </section>
      ) : null}

      {data.clothingItems.length > 0 ? (
        <section className={styles.section}>
          <RecentlyAdded items={data.clothingItems} />
        </section>
      ) : null}
    </div>
  );
}
