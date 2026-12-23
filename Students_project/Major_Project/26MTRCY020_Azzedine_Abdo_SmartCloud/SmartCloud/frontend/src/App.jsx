
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";

import Layout from "./components/Layout";

import Dashboard from "./pages/Dashboard";
import LoadBalancer from "./pages/LoadBalancer";
import Instances from "./pages/Instances";
import AutoScaling from "./pages/AutoScaling";
import Bursting from "./pages/Bursting";
import Health from "./pages/Health";
import RollingUpdates from "./pages/RollingUpdates";
import LoadTesting from "./pages/LoadTesting";
import Analytics from "./pages/Analytics";
import CostManagement from "./pages/CostManagement";
import Settings from "./pages/Settings";

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<Layout />}>
          <Route path="/" element={<Dashboard />} />

          <Route
            path="/load-balancer"
            element={<LoadBalancer />}
          />

          <Route
            path="/instances"
            element={<Instances />}
          />

          <Route
            path="/autoscaling"
            element={<AutoScaling />}
          />

          <Route
            path="/bursting"
            element={<Bursting />}
          />

          <Route
            path="/health"
            element={<Health />}
          />

          <Route
            path="/rolling-updates"
            element={<RollingUpdates />}
          />

          <Route
            path="/load-testing"
            element={<LoadTesting />}
          />

          <Route
            path="/analytics"
            element={<Analytics />}
          />

          <Route
            path="/cost"
            element={<CostManagement />}
          />

          <Route
            path="/settings"
            element={<Settings />}
          />

          <Route
            path="*"
            element={<Navigate to="/" replace />}
          />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
