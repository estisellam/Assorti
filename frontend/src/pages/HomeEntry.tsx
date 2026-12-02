import { useEffect, useState } from "react";

import { DashboardSkeleton } from "../components/dashboard/DashboardSkeleton";
import { getClothingItems } from "../services/clothingItemService";
import { DashboardPage } from "./DashboardPage";
import { OnboardingPage } from "./OnboardingPage";

/**
 * Home for a signed-in user. A wardrobe with no garments is the first-login
 * state, so that visit shows onboarding. Any other count, or a failed count,
 * keeps the existing home screen.
 */
export function HomeEntry() {
  const [total, setTotal] = useState<number | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    let isMounted = true;

    getClothingItems()
      .then((response) => {
        if (isMounted) {
          setTotal(response.total);
        }
      })
      .catch(() => {
        if (isMounted) {
          setTotal(null);
        }
      })
      .finally(() => {
        if (isMounted) {
          setIsLoading(false);
        }
      });

    return () => {
      isMounted = false;
    };
  }, []);

  if (isLoading) {
    return <DashboardSkeleton />;
  }

  if (total === 0) {
    return <OnboardingPage />;
  }

  return <DashboardPage />;
}
