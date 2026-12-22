import { type Side, type TradeFilters, useTradeSymbols } from "@/api/trades";
import { Input } from "@/components/ui/input";
import { MultiSelect, type Option } from "@/components/ui/multi-select";
import { SegmentedFilter } from "@/components/ui/segmented";
import { symbolText } from "@/lib/symbol";

const SIDES: Side[] = ["BUY", "SELL"];

type TradeFiltersBarProps = {
  filters: TradeFilters;
  accounts: Option[];
  onChange: (filters: TradeFilters) => void;
};

export function TradeFiltersBar({ filters, accounts, onChange }: TradeFiltersBarProps) {
  const symbols = useTradeSymbols();
  const date = (key: "from" | "to", label: string) => (
    <div className="w-36">
      <Input
        type="date"
        aria-label={label}
        title={label}
        value={filters[key] ?? ""}
        onChange={(event) => onChange({ ...filters, [key]: event.target.value || undefined })}
      />
    </div>
  );
  return (
    <div className="flex flex-wrap items-center gap-2">
      {date("from", "From date")}
      <span className="text-sm text-muted-foreground">to</span>
      {date("to", "To date")}
      <MultiSelect
        noun="accounts"
        options={accounts}
        selected={filters.accounts}
        onChange={(selected) => onChange({ ...filters, accounts: selected })}
      />
      <MultiSelect
        noun="symbols"
        options={(symbols.data ?? []).map((symbol) => ({
          value: symbol.symbol_id,
          label: symbolText(symbol),
        }))}
        selected={filters.symbols}
        onChange={(selected) => onChange({ ...filters, symbols: selected })}
      />
      <SegmentedFilter
        label="Side"
        options={SIDES}
        value={filters.side}
        onChange={(side) => onChange({ ...filters, side })}
      />
    </div>
  );
}
