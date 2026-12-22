import { CalendarRange } from "lucide-react";
import { useState } from "react";
import type { HistoryPeriod } from "@/api/market";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Segment, Segmented } from "@/components/ui/segmented";

const PRESETS = [
  { value: "MTD", label: "MTD" },
  { value: "3M", label: "3m" },
  { value: "6M", label: "6m" },
  { value: "YTD", label: "YTD" },
  { value: "1Y", label: "1y" },
  { value: "ALL", label: "all" },
];

type RangeControlsProps = {
  period: HistoryPeriod;
  onChange: (period: HistoryPeriod) => void;
};

export function RangeControls({ period, onChange }: RangeControlsProps) {
  const [open, setOpen] = useState(false);
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const custom = "from" in period;
  const valid = from !== "" && to !== "" && from <= to;

  return (
    <div className="space-y-2">
      <Segmented label="Price history period">
        {PRESETS.map(({ value, label }) => (
          <Segment
            key={value}
            active={"range" in period && period.range === value}
            onClick={() => {
              setOpen(false);
              onChange({ range: value });
            }}
          >
            {label}
          </Segment>
        ))}
        <Segment
          active={open || custom}
          aria-label="Custom date range"
          onClick={() => setOpen(!open)}
        >
          <CalendarRange aria-hidden="true" />
        </Segment>
      </Segmented>

      {open && (
        <form
          className="flex flex-wrap items-end gap-2"
          onSubmit={(event) => {
            event.preventDefault();
            if (valid) {
              onChange({ from, to });
            }
          }}
        >
          <div className="w-40">
            <Field label="From">
              {(id) => (
                <Input
                  id={id}
                  type="date"
                  value={from}
                  onChange={(event) => setFrom(event.target.value)}
                />
              )}
            </Field>
          </div>
          <div className="w-40">
            <Field label="To">
              {(id) => (
                <Input
                  id={id}
                  type="date"
                  value={to}
                  onChange={(event) => setTo(event.target.value)}
                />
              )}
            </Field>
          </div>
          <Button type="submit" disabled={!valid}>
            Apply
          </Button>
          {!valid && (from !== "" || to !== "") && (
            <p className="text-xs text-muted-foreground">
              Both dates are required, and From must be on or before To.
            </p>
          )}
        </form>
      )}
    </div>
  );
}
