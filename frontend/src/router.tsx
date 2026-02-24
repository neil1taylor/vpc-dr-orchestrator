import { lazy, Suspense } from "react";
import { Routes, Route } from "react-router-dom";
import { Loading } from "@carbon/react";

const HomePage = lazy(() => import("./pages/HomePage"));
const ApplicationsPage = lazy(() => import("./pages/ApplicationsPage"));
const ApplicationDetailPage = lazy(() => import("./pages/ApplicationDetailPage"));
const RecoverPage = lazy(() => import("./pages/RecoverPage"));
const TestPage = lazy(() => import("./pages/TestPage"));
const ReportsPage = lazy(() => import("./pages/ReportsPage"));
const AlertsPage = lazy(() => import("./pages/AlertsPage"));
const RunbooksPage = lazy(() => import("./pages/RunbooksPage"));
const SettingsPage = lazy(() => import("./pages/SettingsPage"));
const MSPDashboardPage = lazy(() => import("./pages/MSPDashboardPage"));
const MobileStatusPage = lazy(() => import("./pages/MobileStatusPage"));
const NotFoundPage = lazy(() => import("./pages/NotFoundPage"));

export function AppRouter() {
  return (
    <Suspense fallback={<Loading withOverlay />}>
      <Routes>
        <Route path="/" element={<HomePage />} />
        <Route path="/applications" element={<ApplicationsPage />} />
        <Route path="/applications/:id" element={<ApplicationDetailPage />} />
        <Route path="/recover" element={<RecoverPage />} />
        <Route path="/test" element={<TestPage />} />
        <Route path="/reports" element={<ReportsPage />} />
        <Route path="/alerts" element={<AlertsPage />} />
        <Route path="/runbooks" element={<RunbooksPage />} />
        <Route path="/settings" element={<SettingsPage />} />
        <Route path="/msp" element={<MSPDashboardPage />} />
        <Route path="/mobile" element={<MobileStatusPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Routes>
    </Suspense>
  );
}
