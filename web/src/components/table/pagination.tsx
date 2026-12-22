import {
  ChevronLeft,
  ChevronRight,
  ChevronsLeft,
  ChevronsRight,
  type LucideIcon,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/select";

const PAGE_SIZES = [25, 50, 100, 200] as const;

type PaginationProps = {
  page: number;
  pageSize: number;
  total: number;
  noun: string;
  onPage: (page: number) => void;
  onPageSize: (pageSize: number) => void;
};

export function Pagination({ page, pageSize, total, noun, onPage, onPageSize }: PaginationProps) {
  const pages = Math.max(1, Math.ceil(total / pageSize));
  const first = total === 0 ? 0 : (page - 1) * pageSize + 1;
  const last = Math.min(page * pageSize, total);
  const step = (label: string, Icon: LucideIcon, to: number, disabled: boolean) => (
    <Button
      variant="ghost"
      size="icon"
      aria-label={label}
      disabled={disabled}
      onClick={() => onPage(to)}
    >
      <Icon aria-hidden="true" />
    </Button>
  );
  return (
    <div className="flex flex-wrap items-center justify-between gap-2 text-sm text-muted-foreground">
      <p>
        Showing {first}–{last} of {total} {noun}
      </p>
      <div className="flex items-center gap-1">
        <Select
          aria-label={`${noun} per page`}
          value={pageSize}
          onChange={(event) => onPageSize(Number(event.target.value))}
        >
          {PAGE_SIZES.map((size) => (
            <option key={size} value={size}>
              {size} per page
            </option>
          ))}
        </Select>
        {step("First page", ChevronsLeft, 1, page <= 1)}
        {step("Previous page", ChevronLeft, page - 1, page <= 1)}
        <span className="px-2 tabular-nums">
          {page} / {pages}
        </span>
        {step("Next page", ChevronRight, page + 1, page >= pages)}
        {step("Last page", ChevronsRight, pages, page >= pages)}
      </div>
    </div>
  );
}
