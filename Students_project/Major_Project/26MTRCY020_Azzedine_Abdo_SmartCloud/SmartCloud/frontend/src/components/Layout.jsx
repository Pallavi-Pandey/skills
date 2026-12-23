
import { useState } from "react";
import { Outlet } from "react-router-dom";
import Sidebar from "./Sidebar";
import Topbar from "./Topbar";

export default function Layout() {
  const [collapsed, setCollapsed] = useState(false);

  return (
    <div className="min-h-screen bg-[#070d19] text-white">
      {/* Sidebar */}
      <Sidebar
        collapsed={collapsed}
        onToggle={() => setCollapsed((previous) => !previous)}
      />

      {/* Main Content */}
      <div
        className={`min-h-screen transition-all duration-300 ${
          collapsed ? "ml-[82px]" : "ml-[260px]"
        }`}
      >
        {/* Top Navigation */}
        <Topbar />

        {/* Page Content */}
        <main className="min-h-[calc(100vh-76px)]">
          <Outlet />
        </main>

        {/* Footer */}
        <footer className="border-t border-slate-800/70 px-8 py-5 text-center text-xs text-slate-500">
          © 2026 SmartCloud Platform. All rights reserved.
        </footer>
      </div>
    </div>
  );
}
