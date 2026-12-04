// Sonner wiring (EDITOR_UI §4.13): save-failure toasts live here so no
// screen ever hand-rolls error UI.
import { toast } from "sonner";

/** One call site for "the Pi didn't take that" (ARCH §5.1). */
export function toastSaveFailed(what: string) {
  toast.error(`Couldn't save ${what} — is the dashboard running?`, {
    description: "Your edit was kept locally; it will retry.",
  });
}

export function toastPushFailed() {
  toast.error("Push failed — the board will refresh on its next cycle.");
}
