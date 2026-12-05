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
    {/* No `disableTransitionOnChange`: it injects a global
        `transition:none!important` style on every theme swap, which swallowed
        the segmented thumb's slide (EDITOR_UI §4.10) on the Appearance row —
        the theme click is the only control whose value changes in the same
        commit. Without it, the `press` utility's 120 ms color ease reads as a
        soft theme cross-fade instead of a flash. NB: a `//` line among JSX
        children is JSX *text*, rendered at the top of the app — keep this a
        JSX comment. */}
    <ThemeProvider attribute="class" defaultTheme="system" enableSystem>
      <App />
    </ThemeProvider>
  </StrictMode>,
);
