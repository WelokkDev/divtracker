import { CalendarRange } from "lucide-react";
import { useId, useState } from "react";
import type { HistoryPeriod } from "@/api/market";
import { Button } from "@/components/ui/button";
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

type DateFieldProps = {
  label: string;
  value: string;
  onChange: (value: string) => void;
};

function DateField({ label, value, onChange }: DateFieldProps) {
  const id = useId();
  return (
    <div className="w-40 space-y-1">
      <label htmlFor={id} className="block text-xs text-muted-foreground">
        {label}
      </label>
      <Input id={id} type="date" value={value} onChange={(event) => onChange(event.target.value)} />
    </div>
  );
}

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
          <DateField label="From" value={from} onChange={setFrom} />
          <DateField label="To" value={to} onChange={setTo} />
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
