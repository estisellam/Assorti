import { useState } from "react";

import { AddAPieceCard } from "../components/dashboard/AddAPieceCard";
import { AskAdeleCard } from "../components/dashboard/AskAdeleCard";
import { DashboardHeader } from "../components/dashboard/DashboardHeader";
import { DashboardSkeleton } from "../components/dashboard/DashboardSkeleton";
import { PiecesToReviewCard } from "../components/dashboard/PiecesToReviewCard";
import { RecentlyAdded } from "../components/dashboard/RecentlyAdded";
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
        {error || "Dashboard data is unavailable."}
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
    showToast("Marked as today's look.");
  }

  return (
    <div className={styles.page}>
      <DashboardHeader
        displayName={user?.display_name ?? "there"}
        itemCount={data.stats.clothingItems}
        outfitCount={data.stats.outfits}
      />

      <div className={styles.topGrid}>
        <TodaysLook
          lookCount={outfitsWithItems.length}
          lookIndex={lookIndex % Math.max(outfitsWithItems.length, 1)}
          onAnotherIdea={handleAnotherIdea}
          onWearToday={handleWearToday}
          outfit={activeLook}
        />

        <div className={styles.sideColumn}>
          <AddAPieceCard />
          <PiecesToReviewCard count={reviewCount} />
          <AskAdeleCard />
        </div>
      </div>

      <WardrobeColorPalette clothingItems={data.clothingItems} />

      <RecentlyAdded items={data.clothingItems} />
    </div>
  );
}
