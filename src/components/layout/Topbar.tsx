"use client";

import { usePathname } from "next/navigation";
import { Bell, Menu, Search } from "lucide-react";
import { allNavItems, isActive } from "@/lib/nav";

export function Topbar({ onMenuClick }: { onMenuClick: () => void }) {
  const pathname = usePathname();
  const current = allNavItems.find((item) => isActive(pathname, item.href));

  return (
    <header className="sticky top-0 z-20 flex h-16 items-center gap-3 border-b border-slate-200 bg-white/80 px-4 backdrop-blur sm:px-6 lg:px-8">
      <button
        onClick={onMenuClick}
        className="rounded-lg p-2 text-slate-600 hover:bg-slate-100 lg:hidden"
        aria-label="Open menu"
      >
        <Menu className="size-5" />
      </button>

      <h1 className="text-base font-semibold text-slate-900 sm:text-lg">
        {current?.label ?? "AI Teacher"}
      </h1>

      <div className="ml-auto flex items-center gap-2 sm:gap-3">
        <div className="relative hidden md:block">
          <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-slate-400" />
          <input
            type="search"
            placeholder="Search..."
            className="h-9 w-56 rounded-lg border border-slate-200 bg-slate-50 pr-3 pl-9 text-sm outline-none focus:border-brand-blue focus:bg-white focus:ring-2 focus:ring-brand-blue/20"
          />
        </div>

        <button
          className="relative rounded-lg p-2 text-slate-600 hover:bg-slate-100"
          aria-label="Notifications"
        >
          <Bell className="size-5" />
          <span className="absolute top-1.5 right-1.5 size-2 rounded-full bg-brand-violet ring-2 ring-white" />
        </button>

        <div className="flex items-center gap-2.5">
          <span className="flex size-9 items-center justify-center rounded-full bg-linear-to-br from-brand-violet to-brand-cyan text-sm font-semibold text-white">
            AD
          </span>
          <span className="hidden leading-tight sm:block">
            <span className="block text-sm font-medium text-slate-900">Admin</span>
            <span className="block text-xs text-slate-500">admin@aiteacher.io</span>
          </span>
        </div>
      </div>
    </header>
  );
}

