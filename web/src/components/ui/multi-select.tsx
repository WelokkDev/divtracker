import { ChevronDown } from "lucide-react";
import { CheckItem, MenuItem, Popover } from "@/components/ui/popover";

export type Option = { value: string; label: string };

type MultiSelectProps = {
  /** Plural, as in "All accounts". */
  noun: string;
  options: readonly Option[];
  selected: readonly string[];
  onChange: (selected: string[]) => void;
};

/** Nothing selected means all. */
export function MultiSelect({ noun, options, selected, onChange }: MultiSelectProps) {
  const label =
    selected.length === 0
      ? `All ${noun}`
      : selected.length === 1
        ? (options.find((option) => option.value === selected[0])?.label ?? `1 of ${noun}`)
        : `${selected.length} ${noun}`;
  return (
    <Popover
      label={
        <>
          {label}
          <ChevronDown aria-hidden="true" />
        </>
      }
    >
      {options.length === 0 && <p className="px-2 py-1.5 text-sm text-muted-foreground">None</p>}
      {options.map((option) => (
        <CheckItem
          key={option.value}
          checked={selected.includes(option.value)}
          onChange={() =>
            onChange(
              selected.includes(option.value)
                ? selected.filter((value) => value !== option.value)
                : [...selected, option.value],
            )
          }
        >
          {option.label}
        </CheckItem>
      ))}
      {selected.length > 0 && <MenuItem onClick={() => onChange([])}>Clear</MenuItem>}
    </Popover>
  );
}
