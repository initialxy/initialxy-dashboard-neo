// Project-owned `cn`: tailwind-merge with this project's design tokens
// registered (EDITOR_UI §1). Without this, the merge engine doesn't know our
// custom type scale (text-title/lead/body/caption/micro) or token colors
// (text-primary-foreground, …) and silently drops the "wrong" ones.
import { createCn } from "cn/config";

const cn = createCn({
  extend: {
    classGroups: {
      // custom type scale from globals.css @theme
      "font-size": [{ text: ["title", "lead", "body", "caption", "micro", "display"] }],
      // token shadows: without these, tailwind-merge classifies `shadow-card`
      // as a shadow COLOR and silently keeps the base `shadow-sm`/`shadow-xs`
      shadow: [{ shadow: ["card", "accent"] }],
      // shadcn/shadcn-neutral token colors (globals.css --color-*)
      "text-color": [
        {
          text: [
            "background",
            "foreground",
            "card",
            "card-foreground",
            "popover",
            "popover-foreground",
            "primary",
            "primary-foreground",
            "secondary",
            "secondary-foreground",
            "muted",
            "muted-foreground",
            "accent",
            "accent-foreground",
            "destructive",
            "destructive-foreground",
            "success",
            "warning",
            "warning-text",
          ],
        },
      ],
    },
  },
});

export { cn };
