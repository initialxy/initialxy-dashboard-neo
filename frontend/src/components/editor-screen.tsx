// The shared add/edit screen chrome (Q7.1): BackButton + title, Cancel
// tail button, capacity-warning slot, sticky save footer, and the
// save-then-return-home tail. The stock/task screens keep only their
// composer and save logic. EDITOR_UI §5.
import * as React from "react";
import { useNavigate } from "react-router-dom";

import { AppScreen } from "@/components/app-screen";
import { BackButton } from "@/components/back-button";
import { Button } from "@/components/ui/button";

interface EditorScreenProps {
  title: string;
  saveLabel: string;
  /** False disables the footer save button. */
  canSave: boolean;
  /** Runs on save; the frame navigates home afterwards. */
  onSave: () => void;
  /** First content block (search bar / title composer). */
  composer: React.ReactNode;
  /** Rendered between composer and the rest — the capacity warning slot
   *  (pass the `CapacityWarning` itself, or undefined when not shown). */
  capacity?: React.ReactNode;
  children?: React.ReactNode;
}

function EditorScreen({
  title,
  saveLabel,
  canSave,
  onSave,
  composer,
  capacity,
  children,
}: EditorScreenProps) {
  const navigate = useNavigate();
  return (
    <AppScreen
      title={title}
      leading={<BackButton />}
      trailing={
        <button
          type="button"
          className="press text-title font-semibold text-primary"
          onClick={() => {
            void navigate("/");
          }}
        >
          Cancel
        </button>
      }
      footer={
        <Button
          variant="default"
          size="xl"
          className="w-full shadow-accent"
          disabled={!canSave}
          onClick={() => {
            onSave();
            void navigate("/");
          }}
        >
          {saveLabel}
        </Button>
      }
    >
      {composer}
      {capacity ? <div className="mt-3">{capacity}</div> : null}
      {children}
    </AppScreen>
  );
}

export { EditorScreen };
