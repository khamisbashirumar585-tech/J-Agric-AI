import { lazy, Suspense } from "react";
import { BrowserRouter, HashRouter, Link, Route, Routes } from "react-router-dom";

// The single-file build uses #/ addresses so it works from any host, or from a file on the phone.
const Router = import.meta.env.VITE_ROUTER === "hash" ? HashRouter : BrowserRouter;
import PublicLayout from "./components/PublicLayout";
import { RequireRole } from "./lib/auth";
import { AuthProvider } from "./lib/auth";

const LandingPage = lazy(() => import("./pages/LandingPage"));
const AuthPage = lazy(() => import("./pages/AuthPage"));
const FarmerRegistrationPage = lazy(() => import("./pages/FarmerRegistrationPage"));
const FarmerDashboardPage = lazy(() => import("./pages/FarmerDashboardPage"));
const ComplaintPage = lazy(() => import("./pages/ComplaintPage"));
const TrackComplaintPage = lazy(() => import("./pages/TrackComplaintPage"));
const AiAssistantPage = lazy(() => import("./pages/AiAssistantPage"));
const OfficerPortalPage = lazy(() => import("./pages/OfficerPortalPage"));
const AdministrationPage = lazy(() => import("./pages/AdministrationPage"));
const StaffPage = lazy(() => import("./pages/StaffPage"));
const ProgrammeAdminPage = lazy(() => import("./pages/ProgrammeAdminPage"));
const ProgrammesPage = lazy(() => import("./pages/ProgrammesPage"));
const NotificationsPage = lazy(() => import("./pages/NotificationsPage"));
const AccountPage = lazy(() => import("./pages/AccountPage"));
const StatusPage = lazy(() => import("./pages/StatusPage"));

function NotFound() {
  return (
    <section className="notice-page">
      <div className="notice-card">
        <h1>Page not found</h1>
        <p>The page you are looking for does not exist or has moved.</p>
        <Link className="button button-primary" to="/">Go to the home page</Link>
      </div>
    </section>
  );
}

export default function App() {
  return (
    <Router>
      <AuthProvider>
        <Suspense fallback={<div className="page-loading" role="status">Loading…</div>}>
          <Routes>
            <Route element={<PublicLayout />}>
              <Route index element={<LandingPage />} />
              <Route path="/login" element={<AuthPage />} />
              <Route path="/status" element={<StatusPage />} />
              <Route path="/farmer/register" element={<FarmerRegistrationPage />} />
              <Route path="/complaints/new" element={<ComplaintPage />} />
              <Route path="/complaints/track" element={<TrackComplaintPage />} />
              <Route path="/ai-assistant" element={<AiAssistantPage />} />
              <Route path="/programmes" element={<ProgrammesPage />} />
              <Route path="/dashboard" element={<RequireRole roles={["farmer"]}><FarmerDashboardPage /></RequireRole>} />
              <Route path="/notifications" element={<RequireRole><NotificationsPage /></RequireRole>} />
              <Route path="/account" element={<RequireRole><AccountPage /></RequireRole>} />
              <Route path="/officer" element={<RequireRole roles={["extension_officer"]}><OfficerPortalPage /></RequireRole>} />
              <Route path="/lga" element={<RequireRole roles={["lga_admin"]}><AdministrationPage mode="lga" /></RequireRole>} />
              <Route path="/state" element={<RequireRole roles={["state_admin", "super_admin"]}><AdministrationPage mode="state" /></RequireRole>} />
              <Route path="/admin/staff" element={<RequireRole roles={["lga_admin", "state_admin", "super_admin"]}><StaffPage /></RequireRole>} />
              <Route path="/admin/programmes" element={<RequireRole roles={["state_admin", "super_admin"]}><ProgrammeAdminPage /></RequireRole>} />
              <Route path="*" element={<NotFound />} />
            </Route>
          </Routes>
        </Suspense>
      </AuthProvider>
    </Router>
  );
}
