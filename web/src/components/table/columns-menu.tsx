import { Columns3 } from "lucide-react";
import type { TableConfig } from "@/components/table/table-config";
import { CheckItem, MenuItem, Popover } from "@/components/ui/popover";

export function ColumnsMenu<T>({ config }: { config: TableConfig<T> }) {
  return (
    <Popover
      align="end"
      label={
        <>
          <Columns3 aria-hidden="true" />
          Columns
        </>
      }
    >
      {config.presets.map((preset) => (
        <MenuItem
          key={preset.id}
          pressed={config.preset === preset.id}
          onClick={() => config.applyPreset(preset)}
        >
          {preset.label}
        </MenuItem>
      ))}
      <div className="my-1 border-t" />
      {config.columns.map((column) => (
        <CheckItem
          key={column.id}
          checked={!config.hidden.has(column.id)}
          onChange={() => config.toggle(column.id)}
        >
          {column.header}
        </CheckItem>
      ))}
      <div className="my-1 border-t" />
      <MenuItem onClick={config.reset}>Reset layout</MenuItem>
    </Popover>
  );
}
