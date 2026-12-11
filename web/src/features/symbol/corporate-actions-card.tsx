import { Split as SplitIcon, Trash2 } from "lucide-react";
import {
  type Conflict,
  type Split,
  useCorporateActions,
  useRemoveSplit,
  useResolveConflict,
} from "@/api/corporate-actions";
import type { Instrument } from "@/api/market";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorText } from "@/components/ui/error-text";
import { CardError, CardSkeleton } from "@/features/symbol/card-states";
import { SplitForm } from "@/features/symbol/split-form";
import { formatSplit } from "@/lib/format";

function source(split: Split): string {
  if (split.establishment === "manual") {
    return "Entered by hand";
  }
  const reported = `Reported by ${split.reported_by}`;
  return split.establishment === "resolution" ? `${reported}, chosen over a conflict` : reported;
}

function SplitTable({ splits, symbolId }: { splits: Split[]; symbolId: string }) {
  const remove = useRemoveSplit(symbolId);
  return (
    <div className="space-y-2">
      <div className="overflow-x-auto rounded-lg border">
        <table className="w-full text-sm">
          <thead className="border-b text-xs text-muted-foreground">
            <tr>
              <th scope="col" className="px-3 py-2 text-left font-medium">
                Ex-date
              </th>
              <th scope="col" className="px-3 py-2 text-left font-medium">
                Split
              </th>
              <th scope="col" className="px-3 py-2 text-left font-medium">
                Source
              </th>
              <th scope="col">
                <span className="sr-only">Actions</span>
              </th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {splits.map((split) => (
              <tr key={split.id}>
                <td className="px-3 py-2 tabular-nums">{split.ex_date}</td>
                <td className="px-3 py-2 tabular-nums">
                  {formatSplit(split.old_shares, split.new_shares)}
                </td>
                <td className="px-3 py-2">
                  {source(split)}
                  <span className="block text-xs text-muted-foreground">
                    Recorded {split.recorded_on}
                  </span>
                </td>
                <td className="px-1 py-1 text-right">
                  {split.establishment === "manual" && (
                    <Button
                      variant="ghost"
                      size="icon"
                      aria-label={`Remove the split of ${split.ex_date}`}
                      disabled={remove.isPending}
                      onClick={() => remove.mutate(split.id)}
                    >
                      <Trash2 aria-hidden="true" />
                    </Button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <ErrorText>{remove.error?.message}</ErrorText>
    </div>
  );
}

type ConflictListProps = { conflicts: Conflict[]; splits: Split[]; symbolId: string };

function ConflictList({ conflicts, splits, symbolId }: ConflictListProps) {
  const resolve = useResolveConflict(symbolId);
  return (
    <div className="space-y-2 rounded-lg border border-negative/40 p-3">
      <div>
        <h3 className="text-sm font-medium">Reports that disagree</h3>
        <p className="text-xs text-muted-foreground">
          Keep what is recorded, or use the reported split instead.
        </p>
      </div>
      <ul className="divide-y">
        {conflicts.map((conflict) => {
          const recorded = splits.find((split) => split.ex_date === conflict.ex_date);
          return (
            <li key={conflict.id} className="flex flex-wrap items-center gap-x-4 gap-y-2 py-2">
              <div className="min-w-0 flex-1 text-sm">
                <p>
                  {conflict.reported_by} reports{" "}
                  <span className="font-medium">
                    {formatSplit(conflict.old_shares, conflict.new_shares)}
                  </span>{" "}
                  on {conflict.ex_date}
                </p>
                <p className="text-xs text-muted-foreground">
                  {recorded
                    ? `Recorded: ${formatSplit(recorded.old_shares, recorded.new_shares)}`
                    : "Nothing recorded on this date"}
                  {` · reported ${conflict.reported_on}`}
                </p>
              </div>
              <div className="flex gap-2">
                <Button
                  variant="secondary"
                  disabled={resolve.isPending}
                  onClick={() => resolve.mutate({ id: conflict.id, resolution: "keep_current" })}
                >
                  {recorded ? "Keep recorded" : "Reject"}
                </Button>
                <Button
                  disabled={resolve.isPending}
                  onClick={() => resolve.mutate({ id: conflict.id, resolution: "use_reported" })}
                >
                  Use reported
                </Button>
              </div>
            </li>
          );
        })}
      </ul>
      <ErrorText>{resolve.error?.message}</ErrorText>
    </div>
  );
}

export function CorporateActionsCard({ instrument }: { instrument: Instrument }) {
  const actions = useCorporateActions(instrument.symbol_id);
  const data = actions.data;

  return (
    <section className="space-y-3 rounded-xl border bg-card p-4">
      <div>
        <h2 className="text-sm font-medium">Splits</h2>
        <p className="text-xs text-muted-foreground">
          Each split on record and where it came from.
        </p>
      </div>

      {actions.isError ? (
        <CardError
          icon={SplitIcon}
          title="Splits unavailable"
          error={actions.error}
          onRetry={() => void actions.refetch()}
        />
      ) : data === undefined ? (
        <CardSkeleton />
      ) : (
        <>
          {data.conflicts.length > 0 && (
            <ConflictList
              conflicts={data.conflicts}
              splits={data.splits}
              symbolId={instrument.symbol_id}
            />
          )}
          {data.splits.length === 0 ? (
            <EmptyState
              icon={SplitIcon}
              title="No splits recorded"
              description="Splits the provider reports appear here. Enter one it misses below."
            />
          ) : (
            <SplitTable splits={data.splits} symbolId={instrument.symbol_id} />
          )}
        </>
      )}

      <SplitForm symbolId={instrument.symbol_id} />
    </section>
  );
}
