import { Navigate, Outlet } from "react-router-dom";

import { useAuth } from "../contexts/AuthContext";
import { ConsentPage } from "../pages/ConsentPage";
import { routes } from "./paths";

export function ConsentGate() {
  const { user } = useAuth();

  if (!user) {
    return <Navigate to={routes.login} replace />;
  }

  if (!user.terms_accepted_at) {
    return <ConsentPage />;
  }

  return <Outlet />;
}
