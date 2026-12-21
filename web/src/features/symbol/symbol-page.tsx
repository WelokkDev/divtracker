import { useSuspenseQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { Compass } from "lucide-react";
import { instrumentQuery } from "@/api/market";
import { buttonClass } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { TabNav, tabClass } from "@/components/ui/tabs";
import { DeactivateButton, InactiveNotice } from "@/features/symbol/active-controls";
import { CorporateActionsCard } from "@/features/symbol/corporate-actions-card";
import { DividendCard } from "@/features/symbol/dividend-card";
import { PriceCard } from "@/features/symbol/price-card";
import { ProfileCard } from "@/features/symbol/profile-card";
import { SymbolHeader } from "@/features/symbol/symbol-header";

export type SymbolTab = "overview" | "actions";

const TABS: { tab: SymbolTab; label: string }[] = [
  { tab: "overview", label: "Overview" },
  { tab: "actions", label: "Corporate actions" },
];

type SymbolPageProps = { symbolId: string; tab: SymbolTab };

export function SymbolPage({ symbolId, tab }: SymbolPageProps) {
  const { data: instrument } = useSuspenseQuery(instrumentQuery(symbolId));
  return (
    <div className="space-y-4">
      <SymbolHeader instrument={instrument} />
      {!instrument.active && <InactiveNotice instrument={instrument} />}
      <div className="flex items-center border-b">
        <TabNav label="Symbol sections">
          {TABS.map((item) => (
            <Link
              key={item.tab}
              to="/symbols/$symbolId"
              params={{ symbolId }}
              search={{ tab: item.tab === "overview" ? undefined : item.tab }}
              replace
              aria-current={item.tab === tab ? "page" : undefined}
              className={tabClass(item.tab === tab)}
            >
              {item.label}
            </Link>
          ))}
        </TabNav>
        {instrument.active && <DeactivateButton instrument={instrument} />}
      </div>
      {tab === "actions" ? (
        <CorporateActionsCard instrument={instrument} />
      ) : (
        <>
          <PriceCard instrument={instrument} />
          <DividendCard instrument={instrument} />
          <ProfileCard profile={instrument.profile} />
        </>
      )}
    </div>
  );
}

export function InstrumentNotFound() {
  return (
    <EmptyState
      icon={Compass}
      title="Instrument not found"
      description="Nothing is tracked under this symbol."
      action={
        <Link to="/watchlist" className={buttonClass()}>
          Go to Watchlists
        </Link>
      }
    />
  );
}
