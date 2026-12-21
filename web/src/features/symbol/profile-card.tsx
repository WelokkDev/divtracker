import type { ReactNode } from "react";
import type { Profile } from "@/api/market";
import { formatPercent } from "@/lib/format";

function fields(profile: Profile): [string, ReactNode][] {
  const rows: [string, ReactNode | null][] = [
    ["Sector", profile.sector],
    ["Industry", profile.industry],
    ["Category", profile.category],
    ["Fund family", profile.fund_family],
    ["Expense ratio", profile.expense_ratio && formatPercent(profile.expense_ratio)],
    ["Inception", profile.inception_date],
    [
      "Website",
      profile.website && (
        <a
          href={profile.website}
          target="_blank"
          rel="noreferrer"
          className="underline-offset-4 hover:underline"
        >
          {profile.website.replace(/^https?:\/\//, "")}
        </a>
      ),
    ],
  ];
  return rows.filter((row): row is [string, ReactNode] => Boolean(row[1]));
}

/** The header shows the exchange and asset type; this card shows the rest. */
export function ProfileCard({ profile }: { profile: Profile | null }) {
  const rows = profile ? fields(profile) : [];
  return (
    <section className="space-y-3 rounded-xl border bg-card p-4">
      <h2 className="text-sm font-medium">Profile</h2>
      {rows.length === 0 && !profile?.description ? (
        <p className="text-sm text-muted-foreground">The provider has not described it yet.</p>
      ) : (
        <>
          {rows.length > 0 && (
            <dl className="grid grid-cols-2 gap-x-4 gap-y-2 sm:grid-cols-4">
              {rows.map(([label, value]) => (
                <div key={label} className="min-w-0">
                  <dt className="text-xs text-muted-foreground">{label}</dt>
                  <dd className="truncate text-sm">{value}</dd>
                </div>
              ))}
            </dl>
          )}
          {profile?.description && (
            <p className="text-sm text-muted-foreground">{profile.description}</p>
          )}
        </>
      )}
    </section>
  );
}
