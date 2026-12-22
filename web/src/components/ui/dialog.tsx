import { type ReactNode, useEffect, useId, useRef } from "react";

type DialogProps = {
  title: string;
  children: ReactNode;
  onClose: () => void;
  wide?: boolean;
};

/** Opens when rendered; stop rendering it to close. */
export function Dialog({ title, children, onClose, wide = false }: DialogProps) {
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = useId();

  useEffect(() => {
    ref.current?.showModal();
  }, []);

  return (
    <dialog
      ref={ref}
      aria-labelledby={titleId}
      onClose={onClose}
      className={`m-auto w-[calc(100%-2rem)] rounded-xl border bg-card p-5 text-foreground shadow-lg backdrop:bg-background/80 ${wide ? "max-w-lg" : "max-w-sm"}`}
    >
      <h2 id={titleId} className="text-base font-semibold">
        {title}
      </h2>
      <div className="mt-4">{children}</div>
    </dialog>
  );
}
