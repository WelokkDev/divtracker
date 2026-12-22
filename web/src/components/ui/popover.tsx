import { type ReactNode, useEffect, useRef, useState } from "react";
import { buttonClass } from "@/components/ui/button";

type PopoverProps = {
  label: ReactNode;
  children: ReactNode;
  align?: "start" | "end";
};

export function Popover({ label, children, align = "start" }: PopoverProps) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) {
      return;
    }
    const close = (event: Event) => {
      const outside = !(event.target instanceof Node && ref.current?.contains(event.target));
      if (outside || (event instanceof KeyboardEvent && event.key === "Escape")) {
        setOpen(false);
      }
    };
    document.addEventListener("pointerdown", close);
    document.addEventListener("keydown", close);
    return () => {
      document.removeEventListener("pointerdown", close);
      document.removeEventListener("keydown", close);
    };
  }, [open]);

  return (
    <div ref={ref} className="relative">
      <button
        type="button"
        aria-expanded={open}
        onClick={() => setOpen(!open)}
        className={buttonClass("secondary")}
      >
        {label}
      </button>
      {open && (
        <div
          className={`absolute top-full z-10 mt-1 max-h-80 min-w-48 overflow-y-auto rounded-lg border bg-card p-1 shadow-lg ${align === "end" ? "right-0" : "left-0"}`}
        >
          {children}
        </div>
      )}
    </div>
  );
}

type CheckItemProps = { checked: boolean; onChange: () => void; children: ReactNode };

export function CheckItem({ checked, onChange, children }: CheckItemProps) {
  return (
    <label className="flex cursor-pointer items-center gap-2 rounded-md px-2 py-1.5 text-sm whitespace-nowrap hover:bg-secondary">
      <input type="checkbox" checked={checked} onChange={onChange} />
      {children}
    </label>
  );
}

type MenuItemProps = { pressed?: boolean; onClick: () => void; children: ReactNode };

export function MenuItem({ pressed, onClick, children }: MenuItemProps) {
  return (
    <button
      type="button"
      aria-pressed={pressed}
      onClick={onClick}
      className={`w-full rounded-md px-2 py-1.5 text-left text-sm hover:bg-secondary ${pressed ? "font-medium" : "text-muted-foreground"}`}
    >
      {children}
    </button>
  );
}
