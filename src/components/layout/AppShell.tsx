"use client";

import { Suspense, useState } from "react";
import { Sidebar } from "./Sidebar";
import { Topbar } from "./Topbar";

/** Page frame: fixed sidebar on desktop, slide-in drawer on mobile. */
export function AppShell({ children }: { children: React.ReactNode }) {
  const [sidebarOpen, setSidebarOpen] = useState(false);

  return (
    <div className="min-h-screen">
      <Suspense fallback={<aside className="fixed inset-y-0 left-0 z-40 hidden w-64 border-r border-slate-200 bg-white lg:block" />}>
        <Sidebar open={sidebarOpen} onClose={() => setSidebarOpen(false)} />
      </Suspense>
      <div className="lg:pl-64">
        <Suspense fallback={<header className="sticky top-0 z-20 h-16 border-b border-slate-200 bg-white/80" />}>
          <Topbar onMenuClick={() => setSidebarOpen(true)} />
        </Suspense>
        <main className="mx-auto max-w-7xl p-4 sm:p-6 lg:p-8">{children}</main>
      </div>
    </div>
  );
}

