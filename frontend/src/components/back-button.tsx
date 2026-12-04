import { ChevronLeft } from "lucide-react";
import { useNavigate } from "react-router-dom";

import { IconButton } from "@/components/icon-button";

/** Back chevron used by every non-root screen (recurring: extract per
 *  EDITOR_UI §0 rule 3). */
function BackButton({ to = "/" }: { to?: string }) {
  const navigate = useNavigate();
  return (
    <IconButton
      aria-label="Back"
      onClick={() => {
        void navigate(to);
      }}
    >
      <ChevronLeft aria-hidden />
    </IconButton>
  );
}

export { BackButton };
