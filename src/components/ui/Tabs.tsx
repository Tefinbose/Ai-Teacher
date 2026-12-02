"use client";

import { useState } from "react";
import { cn } from "@/lib/utils";

export type Tab = { label: string; content: React.ReactNode };

/** Minimal tabs: pass labels + content. */
export function Tabs({ tabs }: { tabs: Tab[] }) {
  const [active, setActive] = useState(0);

  return (
    <div>
      <div className="mb-5 inline-flex rounded-xl border border-slate-200 bg-white p-1">
        {tabs.map((tab, i) => (
          <button
            key={tab.label}
            onClick={() => setActive(i)}
            className={cn(
              "rounded-lg px-4 py-1.5 text-sm font-medium transition-colors",
              i === active ? "bg-brand-blue text-white shadow-sm" : "text-slate-600 hover:text-slate-900",
            )}
          >
            {tab.label}
          </button>
        ))}
      </div>
      {tabs[active].content}
    </div>
  );
}

