import { BrowserRouter, Route } from "react-router-dom";

import { ScreenStack } from "@/components/screen-stack";
import { DashboardProvider } from "@/hooks/use-dashboard";
import { Toaster } from "@/components/ui/sonner";
import { EditScreen } from "@/screens/edit-screen";
import { SettingsScreen } from "@/screens/settings-screen";
import { StockScreen } from "@/screens/stock-screen";
import { TaskScreen } from "@/screens/task-screen";

// Four screens (EDITOR_UI §5). Same-origin PWA served by the Pi; deep links
// work because the server falls back to index.html for non-API routes.
// ScreenStack renders the routes as an iOS-style push/pop stack (TODO N3.1).
export default function App() {
  return (
    <DashboardProvider>
      <BrowserRouter>
        <ScreenStack>
          <Route path="/" element={<EditScreen />} />
          <Route path="/settings" element={<SettingsScreen />} />
          <Route path="/stock/new" element={<StockScreen />} />
          <Route path="/stock/:symbol" element={<StockScreen />} />
          <Route path="/task/new" element={<TaskScreen />} />
          <Route path="/task/:id" element={<TaskScreen />} />
        </ScreenStack>
        <Toaster position="top-center" />
      </BrowserRouter>
    </DashboardProvider>
  );
}
