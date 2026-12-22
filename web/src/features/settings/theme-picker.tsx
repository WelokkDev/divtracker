import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { type ThemePreference, useTheme } from "@/hooks/use-theme";

const OPTIONS: { value: ThemePreference; label: string }[] = [
  { value: "dark", label: "Dark" },
  { value: "light", label: "Light" },
  { value: "system", label: "System" },
];

export function ThemePicker() {
  const { preference, dark, setPreference } = useTheme();

  return (
    <Card title="Appearance" description="Choose how divtracker looks on this device.">
      <fieldset aria-label="Appearance" className="flex gap-2">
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
    </Card>
  );
}
