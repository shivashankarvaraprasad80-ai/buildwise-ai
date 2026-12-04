import React, { Suspense, lazy } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider } from "./context/AuthContext";
import { AppShell } from "./components/layout/AppShell";
import { ProtectedRoute } from "./components/layout/ProtectedRoute";
import { LoadingSpinner } from "./components/ui/Common";
import { ErrorBoundary } from "./components/ui/ErrorBoundary";
import { LoginPage } from "./pages/LoginPage";
import { RegisterPage } from "./pages/RegisterPage";
import { ForgotPasswordPage } from "./pages/ForgotPasswordPage";
import { ResetPasswordPage } from "./pages/ResetPasswordPage";

const DashboardPage = lazy(() =>
  import("./pages/DashboardPage").then((m) => ({ default: m.DashboardPage }))
);
const HousePlannerPage = lazy(() =>
  import("./pages/HousePlannerPage").then((m) => ({ default: m.HousePlannerPage }))
);
const CostEstimatorPage = lazy(() =>
  import("./pages/CostEstimatorPage").then((m) => ({ default: m.CostEstimatorPage }))
);
const MaterialAdvisorPage = lazy(() =>
  import("./pages/MaterialAdvisorPage").then((m) => ({ default: m.MaterialAdvisorPage }))
);
const AiAssistantPage = lazy(() =>
  import("./pages/AiAssistantPage").then((m) => ({ default: m.AiAssistantPage }))
);
const MonitoringPage = lazy(() =>
  import("./pages/MonitoringPage").then((m) => ({ default: m.MonitoringPage }))
);
const Studio3DPage = lazy(() =>
  import("./pages/Studio3DPage").then((m) => ({ default: m.Studio3DPage }))
);

export const App: React.FC = () => {
  return (
    <ErrorBoundary fallbackTitle="BuildWise AI encountered a display error">
      <AuthProvider>
        <BrowserRouter>
          <Suspense
            fallback={
              <div className="flex min-h-[50vh] items-center justify-center">
                <LoadingSpinner label="Loading BuildWise AI module..." />
              </div>
            }
          >
            <Routes>
              <Route path="/login" element={<LoginPage />} />
              <Route path="/register" element={<RegisterPage />} />
              <Route path="/forgot-password" element={<ForgotPasswordPage />} />
              <Route path="/reset-password" element={<ResetPasswordPage />} />

              <Route element={<ProtectedRoute />}>
                <Route element={<AppShell />}>
                  <Route path="/" element={<DashboardPage />} />
                  <Route path="/planner" element={<HousePlannerPage />} />
                  <Route path="/studio" element={<Studio3DPage />} />
                  <Route path="/estimator" element={<CostEstimatorPage />} />
                  <Route path="/materials" element={<MaterialAdvisorPage />} />
                  <Route path="/assistant" element={<AiAssistantPage />} />
                  <Route path="/monitoring" element={<MonitoringPage />} />
                </Route>
              </Route>

              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </Suspense>
        </BrowserRouter>
      </AuthProvider>
    </ErrorBoundary>
  );
};

export default App;
