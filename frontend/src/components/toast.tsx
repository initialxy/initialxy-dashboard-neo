// Sonner wiring (EDITOR_UI §4.13): save-failure toasts live here so no
// screen ever hand-rolls error UI.
import { toast } from "sonner";

/** One call site for "the Pi didn't take that" (ARCH §5.1). */
export function toastSaveFailed(what: string) {
  // Q4.3: the copy must describe exactly what happens — the edit is rolled
  // back to the last server-confirmed state (use-dashboard.tsx), not retried.
  toast.error(`Couldn't save ${what} — is the dashboard running?`, {
    description: "Your edit was reverted. Please try again.",
  });
}

export function toastPushFailed() {
  toast.error("Push failed — the board will refresh on its next cycle.");
}
