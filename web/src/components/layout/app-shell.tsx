import { Link } from "@tanstack/react-router";
import {
  ArrowDownUp,
  ArrowLeftRight,
  Bookmark,
  DollarSign,
  LayoutDashboard,
  Settings,
  Upload,
} from "lucide-react";
import type { ReactNode } from "react";
import { DemoBanner } from "@/components/layout/demo-banner";

const NAV_ITEMS = [
  { label: "Holdings", to: "/holdings", icon: LayoutDashboard },
  { label: "Income", to: "/income", icon: DollarSign },
  { label: "Trades", to: "/trades", icon: ArrowLeftRight },
  { label: "Transfers", to: "/transfers", icon: ArrowDownUp },
  { label: "Watchlist", to: "/watchlist", icon: Bookmark },
  { label: "Import", to: "/import", icon: Upload },
  { label: "Settings", to: "/settings", icon: Settings },
] as const;

/** Sidebar on desktop, bottom tab bar on phones. */
export function AppShell({ children }: { children: ReactNode }) {
  return (
    <div className="flex min-h-screen">
      <aside className="fixed inset-y-0 left-0 z-10 hidden w-60 flex-col border-r bg-card lg:flex">
        <div className="border-b px-4 py-5">
          <Link to="/holdings" className="text-lg font-semibold">
            divtracker
          </Link>
        </div>
        <nav aria-label="Main" className="flex-1 space-y-1 overflow-y-auto px-2 py-3">
          {NAV_ITEMS.map((item) => (
            <Link
              key={item.to}
              to={item.to}
              className="flex items-center gap-3 rounded-lg px-3 py-2 text-sm transition-colors"
              activeProps={{ className: "bg-primary/10 font-medium text-primary" }}
              inactiveProps={{
                className: "text-muted-foreground hover:bg-secondary hover:text-foreground",
              }}
            >
              <item.icon aria-hidden="true" className="size-4 shrink-0" />
              {item.label}
            </Link>
          ))}
        </nav>
      </aside>

      <main className="min-w-0 flex-1 pb-[calc(4rem+env(safe-area-inset-bottom))] lg:ml-60 lg:pb-0">
        <DemoBanner />
        <div className="p-4 lg:p-6">{children}</div>
      </main>

      <nav
        aria-label="Main"
        className="fixed inset-x-0 bottom-0 z-10 flex border-t bg-card pb-[env(safe-area-inset-bottom)] lg:hidden"
      >
        {NAV_ITEMS.map((item) => (
          <Link
            key={item.to}
            to={item.to}
            className="flex min-w-0 flex-1 flex-col items-center gap-1 py-2 text-[11px] transition-colors"
            activeProps={{ className: "text-primary" }}
            inactiveProps={{ className: "text-muted-foreground" }}
          >
            <item.icon aria-hidden="true" className="size-5 shrink-0" />
            <span className="max-w-full truncate">{item.label}</span>
          </Link>
        ))}
      </nav>
    </div>
  );
}
