import { Input } from "@/components/ui/input";

type Range = { from?: string; to?: string };

type DateRangeProps<T extends Range> = { value: T; onChange: (value: T) => void };

export function DateRange<T extends Range>({ value, onChange }: DateRangeProps<T>) {
  const date = (key: "from" | "to", label: string) => (
    <div className="w-36">
      <Input
        type="date"
        aria-label={label}
        title={label}
        value={value[key] ?? ""}
        onChange={(event) => onChange({ ...value, [key]: event.target.value || undefined })}
      />
    </div>
  );
  return (
    <>
      {date("from", "From date")}
      <span className="text-sm text-muted-foreground">to</span>
      {date("to", "To date")}
    </>
  );
}
