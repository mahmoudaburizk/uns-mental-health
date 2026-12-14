import { Navigate, Outlet } from "react-router-dom";
import { homeFor, useAuth } from "../context/AuthContext";
import { Loading } from "./ui";

/** Only lets in logged-in users whose role is in `roles`; others go to their own home. */
export default function ProtectedRoute({ roles }) {
  const { user, loading } = useAuth();
  if (loading) return <Loading />;
  if (!user) return <Navigate to="/login" replace />;
  if (roles && !roles.includes(user.role)) return <Navigate to={homeFor(user.role)} replace />;
  return <Outlet />;
}
