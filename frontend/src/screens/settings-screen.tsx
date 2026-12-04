// Screen 2 · Settings (TODO 6.5): saved-on-change segmented controls +
// Push (reprint trigger only, FR-11). EDITOR_UI §5.
import { useTheme } from "next-themes";

import { AppScreen } from "@/components/app-screen";
import { BackButton } from "@/components/back-button";
import { SegmentedControl } from "@/components/segmented-control";
import { SettingsCard, SettingsRow } from "@/components/settings-card";
import { Button } from "@/components/ui/button";
import { useDashboard } from "@/hooks/use-dashboard";
import type { Settings } from "@/hooks/use-dashboard";

type ThemeChoice = "system" | "light" | "dark";

function SettingsScreen() {
  const { doc, saveSettings, reprint } = useDashboard();
  const { theme, setTheme } = useTheme();

  if (!doc) {
    return (
      <AppScreen title="Settings" leading={<BackButton />}>
        <div />
      </AppScreen>
    );
  }

  const settings: Settings = doc.settings ?? { clockFormat: "24h", chartPeriod: "1D" };

  return (
    <AppScreen
      title="Settings"
      leading={<BackButton />}
      footer={
        <Button variant="default" size="xl" className="w-full shadow-accent" onClick={reprint}>
          Push to Dashboard
        </Button>
      }
    >
      <SettingsCard>
        <SettingsRow
          label="Clock format"
          sub="24h or 12h on the board"
          control={
            <SegmentedControl
              value={settings.clockFormat}
              onChange={(clockFormat) => {
                saveSettings({ ...settings, clockFormat });
              }}
              options={[
                { value: "24h", label: "15:52" },
                { value: "12h", label: "3:52 PM" },
              ]}
            />
          }
        />
        <SettingsRow
          label="Chart period"
          sub="Sparkline window"
          control={
            <SegmentedControl
              compact
              value={settings.chartPeriod}
              onChange={(chartPeriod) => {
                saveSettings({ ...settings, chartPeriod });
              }}
              options={[
                { value: "1D", label: "1D" },
                { value: "7D", label: "7D" },
                { value: "30D", label: "30D" },
              ]}
            />
          }
        />
        <SettingsRow
          label="Appearance"
          sub="Editor theme (FR-14)"
          control={
            <SegmentedControl
              compact
              value={(theme as ThemeChoice | undefined) ?? "system"}
              onChange={(next) => {
                setTheme(next);
              }}
              options={[
                { value: "system", label: "Auto" },
                { value: "light", label: "Light" },
                { value: "dark", label: "Dark" },
              ]}
            />
          }
        />
      </SettingsCard>
    </AppScreen>
  );
}

export { SettingsScreen };
