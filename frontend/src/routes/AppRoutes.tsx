import { lazy, Suspense } from "react";
import { Navigate, Route, Routes } from "react-router-dom";

import { FullPageLoader } from "../components/common/FullPageLoader";
import { AppLayout } from "../components/layout/AppLayout";
import { ProtectedRoute } from "./ProtectedRoute";
import { routes } from "./paths";

const LoginPage = lazy(() =>
  import("../pages/LoginPage").then((module) => ({ default: module.LoginPage })),
);
const RegisterPage = lazy(() =>
  import("../pages/RegisterPage").then((module) => ({ default: module.RegisterPage })),
);
const DashboardPage = lazy(() =>
  import("../pages/DashboardPage").then((module) => ({
    default: module.DashboardPage,
  })),
);
const WardrobePage = lazy(() =>
  import("../pages/WardrobePage").then((module) => ({
    default: module.WardrobePage,
  })),
);
const OutfitsPage = lazy(() =>
  import("../pages/OutfitsPage").then((module) => ({
    default: module.OutfitsPage,
  })),
);
const StylistPage = lazy(() =>
  import("../pages/StylistPage").then((module) => ({
    default: module.StylistPage,
  })),
);
const CalendarPage = lazy(() =>
  import("../pages/CalendarPage").then((module) => ({
    default: module.CalendarPage,
  })),
);
const ProfilePage = lazy(() =>
  import("../pages/ProfilePage").then((module) => ({
    default: module.ProfilePage,
  })),
);
const AccessibilityPage = lazy(() =>
  import("../pages/AccessibilityPage").then((module) => ({
    default: module.AccessibilityPage,
  })),
);

export function AppRoutes() {
  return (
    <Suspense fallback={<FullPageLoader label="Preparing Assortie" />}>
      <Routes>
        <Route path={routes.login} element={<LoginPage />} />
        <Route path={routes.register} element={<RegisterPage />} />
        <Route path={routes.accessibility} element={<AccessibilityPage />} />
        <Route element={<ProtectedRoute />}>
          <Route element={<AppLayout />}>
            <Route index element={<DashboardPage />} />
            <Route path="wardrobe" element={<WardrobePage />} />
            <Route path="wardrobe/new" element={<WardrobePage />} />
            <Route path="wardrobe/:id" element={<WardrobePage />} />
            <Route path="wardrobe/:id/edit" element={<WardrobePage />} />
            <Route path="outfits" element={<OutfitsPage />} />
            <Route path="outfits/new" element={<OutfitsPage />} />
            <Route path="outfits/:id" element={<OutfitsPage />} />
            <Route path="outfits/:id/edit" element={<OutfitsPage />} />
            <Route path="stylist" element={<StylistPage />} />
            <Route path="calendar" element={<CalendarPage />} />
            <Route path="profile" element={<ProfilePage />} />
            <Route path="*" element={<Navigate to={routes.dashboard} replace />} />
          </Route>
        </Route>
      </Routes>
    </Suspense>
  );
}
