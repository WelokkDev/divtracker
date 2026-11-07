import { Button } from "@/components/ui/button";
import { type ThemePreference, useTheme } from "@/hooks/use-theme";

const OPTIONS: { value: ThemePreference; label: string }[] = [
  { value: "dark", label: "Dark" },
  { value: "light", label: "Light" },
  { value: "system", label: "System" },
];

export function ThemePicker() {
  const { preference, dark, setPreference } = useTheme();

  return (
    <section
      aria-labelledby="appearance-heading"
      className="space-y-3 rounded-xl border bg-card p-4"
    >
      <div>
        <h2 id="appearance-heading" className="text-base font-medium">
          Appearance
        </h2>
        <p className="text-sm text-muted-foreground">Choose how divtracker looks on this device.</p>
      </div>
      <fieldset aria-labelledby="appearance-heading" className="flex gap-2">
        {OPTIONS.map((option) => (
          <Button
            key={option.value}
            variant={preference === option.value ? "default" : "secondary"}
            aria-pressed={preference === option.value}
            onClick={() => setPreference(option.value)}
          >
            {option.label}
          </Button>
        ))}
      </fieldset>
      {preference === "system" && (
        <p className="text-xs text-muted-foreground">
          Following your system setting — currently {dark ? "dark" : "light"}
        </p>
      )}
    </section>
  );
}
