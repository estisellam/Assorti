import { useMemo, useState } from "react";

import { DashboardSkeleton } from "../components/dashboard/DashboardSkeleton";
import { CategoryStrip } from "../components/dashboard/CategoryStrip";
import { QuoteBanner } from "../components/dashboard/QuoteBanner";
import { RecentOutfits } from "../components/dashboard/RecentOutfits";
import {
  RightRail,
  type DashboardFiltersState,
} from "../components/dashboard/RightRail";
import { SearchBar } from "../components/dashboard/SearchBar";
import { StatsOverview } from "../components/dashboard/StatsOverview";
import { TopHeader } from "../components/layout/TopHeader";
import { useAuth } from "../contexts/AuthContext";
import { useDashboardData } from "../hooks/useDashboardData";
import type { CategorySummary } from "../types/dashboard";
import type { Outfit } from "../types/outfit";
import styles from "./DashboardPage.module.css";

const defaultDashboardFilters: DashboardFiltersState = {
  color: "",
  favoritesOnly: false,
  occasion: "",
  season: "",
};

function normalize(value: string | null | undefined): string {
  return value?.trim().toLowerCase() ?? "";
}

function matchesColor(value: string | null, selectedColor: string): boolean {
  if (!selectedColor) {
    return true;
  }

  const normalizedValue = normalize(value).replace("grey", "gray");
  const normalizedColor = selectedColor.toLowerCase();

  if (normalizedColor === "multi-color") {
    return (
      normalizedValue.includes("multi") ||
      normalizedValue.includes("print") ||
      normalizedValue.includes("/") ||
      normalizedValue.includes(",")
    );
  }

  return normalizedValue.includes(normalizedColor);
}

export function DashboardPage() {
  const { user } = useAuth();
  const { data, error, isLoading } = useDashboardData();
  const [searchTerm, setSearchTerm] = useState("");
  const [filters, setFilters] = useState<DashboardFiltersState>(
    defaultDashboardFilters,
  );

  const normalizedSearch = searchTerm.trim().toLowerCase();

  const filteredItems = useMemo(() => {
    if (!data) {
      return [];
    }

    return data.clothingItems.filter((item) => {
      const searchable = [
        item.name,
        item.brand,
        item.category_name,
        item.color,
        item.season,
        item.occasion,
        item.notes,
      ]
        .filter(Boolean)
        .join(" ")
        .toLowerCase();

      const matchesSearch =
        !normalizedSearch || searchable.includes(normalizedSearch);
      const matchesSeason =
        !filters.season || normalize(item.season) === normalize(filters.season);
      const matchesOccasion =
        !filters.occasion ||
        normalize(item.occasion) === normalize(filters.occasion);
      const matchesFavorite = !filters.favoritesOnly || item.is_favorite;

      return (
        matchesSearch &&
        matchesSeason &&
        matchesOccasion &&
        matchesFavorite &&
        matchesColor(item.color, filters.color)
      );
    });
  }, [data, filters, normalizedSearch]);

  const filteredCategories = useMemo<CategorySummary[]>(() => {
    if (!data) {
      return [];
    }

    if (
      !normalizedSearch &&
      !filters.season &&
      !filters.occasion &&
      !filters.favoritesOnly &&
      !filters.color
    ) {
      return data.categories;
    }

    return data.categories
      .map((categorySummary) => {
        const matchingItems = filteredItems.filter(
          (item) => item.category_id === categorySummary.category.id,
        );

        return {
          category: categorySummary.category,
          imagePath:
            matchingItems.find((item) => item.image_path)?.image_path ?? null,
          itemCount: matchingItems.length,
        };
      })
      .filter(({ itemCount }) => itemCount > 0);
  }, [data, filteredItems, filters, normalizedSearch]);

  const filteredOutfits = useMemo<Outfit[]>(() => {
    if (!data) {
      return [];
    }

    return data.recentOutfits.filter((outfit) => {
      const searchable = [
        outfit.name,
        outfit.description,
        outfit.occasion,
        outfit.season,
        ...outfit.clothing_items.flatMap((item) => [
          item.name,
          item.brand,
          item.category_name,
          item.color,
        ]),
      ]
        .filter(Boolean)
        .join(" ")
        .toLowerCase();

      const matchesSearch =
        !normalizedSearch || searchable.includes(normalizedSearch);
      const matchesSeason =
        !filters.season || normalize(outfit.season) === normalize(filters.season);
      const matchesOccasion =
        !filters.occasion ||
        normalize(outfit.occasion) === normalize(filters.occasion);
      const matchesFavorite = !filters.favoritesOnly || outfit.is_favorite;
      const matchesSelectedColor =
        !filters.color ||
        outfit.clothing_items.some((item) => matchesColor(item.color, filters.color));

      return (
        matchesSearch &&
        matchesSeason &&
        matchesOccasion &&
        matchesFavorite &&
        matchesSelectedColor
      );
    });
  }, [data, filters, normalizedSearch]);

  const hasActiveDashboardFilters =
    Boolean(normalizedSearch) ||
    Boolean(filters.season) ||
    Boolean(filters.occasion) ||
    filters.favoritesOnly ||
    Boolean(filters.color);

  function focusDashboardFilters(): void {
    document.getElementById("dashboard-filters")?.scrollIntoView({
      behavior: "smooth",
      block: "start",
    });
  }

  if (isLoading) {
    return <DashboardSkeleton />;
  }

  return (
    <div className={styles.layout}>
      <div className={styles.mainColumn}>
        <TopHeader displayName={user?.display_name ?? "there"} />
        <SearchBar
          onChange={setSearchTerm}
          onFilterClick={focusDashboardFilters}
          value={searchTerm}
        />

        {error || !data ? (
          <div className={styles.error} role="alert">
            {error || "Dashboard data is unavailable."}
          </div>
        ) : (
          <>
            <StatsOverview stats={data.stats} />
            <CategoryStrip categories={filteredCategories} />
            <RecentOutfits outfits={filteredOutfits} />
            {hasActiveDashboardFilters &&
            filteredCategories.length === 0 &&
            filteredOutfits.length === 0 ? (
              <p className={styles.emptySearch}>
                No dashboard results match your filters.
              </p>
            ) : null}
            <QuoteBanner />
          </>
        )}
      </div>

      <RightRail
        filters={filters}
        onChange={setFilters}
        onClear={() => setFilters(defaultDashboardFilters)}
      />
    </div>
  );
}
