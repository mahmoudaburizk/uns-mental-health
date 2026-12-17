import { Navigate, Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import ProtectedRoute from "./components/ProtectedRoute";
import { Loading } from "./components/ui";
import { homeFor, useAuth } from "./context/AuthContext";
import Account from "./pages/Account";
import AdminHome from "./pages/admin/AdminHome";
import { Login, Register } from "./pages/Auth";
import Chat from "./pages/Chat";
import Community from "./pages/Community";
import Dashboard from "./pages/Dashboard";
import ExerciseDetail from "./pages/ExerciseDetail";
import Exercises from "./pages/Exercises";
import Landing from "./pages/Landing";
import Mood from "./pages/Mood";
import NotFound from "./pages/NotFound";
import PostDetail from "./pages/PostDetail";
import Progress from "./pages/Progress";
import FlagDetail from "./pages/therapist/FlagDetail";
import Flags from "./pages/therapist/Flags";

// Pages for visitors only (landing, login, register): a signed-in user is sent to their home page.
function PublicOnly({ children }) {
  const { user, loading } = useAuth();
  if (loading) return <Loading />;
  return user ? <Navigate to={homeFor(user.role)} replace /> : children;
}

// All screens of the app and who may open each one (user, therapist or admin).
export default function App() {
  return (
    <Routes>
      <Route path="/" element={<PublicOnly><Landing /></PublicOnly>} />
      <Route path="/login" element={<PublicOnly><Login /></PublicOnly>} />
      <Route path="/register" element={<PublicOnly><Register /></PublicOnly>} />

      {/* Screens inside the shared layout (top bar + bottom navigation) */}
      <Route element={<Layout />}>
        <Route element={<ProtectedRoute roles={["user"]} />}>
          <Route path="/dashboard" element={<Dashboard />} />
          
          <Route path="/chat/:sessionId?" element={<Chat />} />
          <Route path="/exercises" element={<Exercises />} />
          <Route path="/exercises/:id" element={<ExerciseDetail />} />
          <Route path="/mood" element={<Mood />} />
          <Route path="/progress" element={<Progress />} />
          <Route path="/community" element={<Community />} />
          <Route path="/community/:id" element={<PostDetail />} />
          <Route path="/account" element={<Account />} />
        </Route>
        <Route element={<ProtectedRoute roles={["therapist"]} />}>
          <Route path="/therapist" element={<Flags />} />
          <Route path="/therapist/flags/:id" element={<FlagDetail />} />
        </Route>
        <Route element={<ProtectedRoute roles={["admin"]} />}>
          <Route path="/admin-home" element={<AdminHome />} />
        </Route>
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  );
}
