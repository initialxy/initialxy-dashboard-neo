import * as React from "react";
import { cn } from "@/lib/utils";

import { Button } from "@/components/ui/button";

/** Circular card-bg/border/shadow button (back, gear). EDITOR_UI §4.2. */
function IconButton({
  className,
  variant = "elevated",
  ...props
}: React.ComponentProps<typeof Button>) {
  return (
    <Button
      variant={variant}
      size="icon"
      className={cn("size-9 rounded-full", className)}
      {...props}
    />
  );
}

export { IconButton };
