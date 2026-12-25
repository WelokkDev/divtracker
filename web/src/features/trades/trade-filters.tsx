import { type Side, type TradeFilters, useTradeSymbols } from "@/api/trades";
import { DateRange } from "@/components/date-range";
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
  return (
    <div className="flex flex-wrap items-center gap-2">
      <DateRange value={filters} onChange={onChange} />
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
