import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { ThemeProvider } from "next-themes";
import App from "./App";
import "./styles/globals.css";

const container = document.getElementById("root");
if (!container) throw new Error("root element missing");

// iOS Safari can ignore `user-scalable=no` for pinch-zoom; the legacy
// gesture events are the reliable blocker there (owner: no pinch-zoom).
document.addEventListener("gesturestart", (event) => {
  event.preventDefault();
});
document.addEventListener("gesturechange", (event) => {
  event.preventDefault();
});

createRoot(container).render(
  <StrictMode>
    <ThemeProvider attribute="class" defaultTheme="system" enableSystem disableTransitionOnChange>
      <App />
    </ThemeProvider>
  </StrictMode>,
);
