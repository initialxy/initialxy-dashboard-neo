import * as React from "react";

import { cn } from "@/lib/utils";
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";

/**
 * Single-select control, two visual variants over one ToggleGroup primitive:
 * `track` (settings segmented control) and `chips` (due-date pills).
 * EDITOR_UI §4.10.
 *
 * The track variant paints one shared thumb that slides between options
 * (TODO N3.4) instead of swapping item backgrounds instantly: the thumb's
 * box is measured from the selected item's rect, so it stays correct for any
 * item width, and it transitions with the iOS easing curve.
 */
interface SegmentedControlProps<T extends string> {
  value: T;
  options: { value: T; label: string }[];
  onChange: (value: T) => void;
  variant?: "track" | "chips";
  /** track: narrow spans for 3-option controls. */
  compact?: boolean;
  className?: string;
}

interface ThumbBox {
  left: number;
  width: number;
}

function SegmentedControl<T extends string>({
  value,
  options,
  onChange,
  variant = "track",
  compact = false,
  className,
}: SegmentedControlProps<T>) {
  const trackRef = React.useRef<HTMLDivElement>(null);
  const itemRects = React.useRef<Map<string, DOMRect>>(new Map());
  const [thumb, setThumb] = React.useState<ThumbBox | null>(null);

  React.useLayoutEffect(() => {
    if (variant !== "track") return;
    const measure = () => {
      const track = trackRef.current;
      const rect = itemRects.current.get(value);
      if (!track || !rect) return;
      const box = track.getBoundingClientRect();
      setThumb({ left: rect.left - box.left, width: rect.width });
    };
    measure();
    const track = trackRef.current;
    if (!track) return;
    // item widths are class-fixed today, but font loading / reflow can still
    // move them — keep the thumb glued to the selected item
    const observer = new ResizeObserver(measure);
    observer.observe(track);
    return () => {
      observer.disconnect();
    };
  }, [value, variant]);

  if (variant === "chips") {
    // spacing={2} keeps the primitive's data-[spacing=0] square/joined
    // overrides off and gives the mock's 8 px pill gaps.
    return (
      <ToggleGroup
        type="single"
        spacing={2}
        value={value}
        onValueChange={(next) => {
          if (next) onChange(next as T);
        }}
        className={cn(className)}
      >
        {options.map((opt) => (
          <ToggleGroupItem
            key={opt.value}
            value={opt.value}
            className="h-9 rounded-full border border-border bg-card px-4 text-body font-bold text-secondary-foreground shadow-card data-[state=on]:border-primary data-[state=on]:text-primary"
          >
            {opt.label}
          </ToggleGroupItem>
        ))}
      </ToggleGroup>
    );
  }
  return (
    // spacing={2} defeats shadcn's data-[spacing=0] rounded-none overrides —
    // the mock's inner selector is a 6 px rounded chip in a 2 px-padded track.
    <div ref={trackRef} className="inline-block">
      <ToggleGroup
        type="single"
        spacing={2}
        value={value}
        onValueChange={(next) => {
          if (next) onChange(next as T);
        }}
        className={cn("relative rounded-lg bg-muted p-0.5", className)}
      >
        {/* sliding thumb — items are `relative` so their labels paint above */}
        <div
          aria-hidden
          className={cn(
            "absolute top-0.5 bottom-0.5 rounded-md bg-card shadow-card transition-[left,width] duration-250 ease-ios motion-reduce:transition-none",
            thumb ? "opacity-100" : "opacity-0",
          )}
          style={thumb ? { left: thumb.left, width: thumb.width } : undefined}
        />
        {options.map((opt) => (
          <ToggleGroupItem
            key={opt.value}
            value={opt.value}
            ref={(el) => {
              if (el) {
                itemRects.current.set(opt.value, el.getBoundingClientRect());
              } else {
                itemRects.current.delete(opt.value);
              }
            }}
            className={cn(
              "relative rounded-md text-caption font-bold text-secondary-foreground data-[state=on]:text-foreground",
              compact ? "w-13 py-2" : "w-20 py-2",
            )}
          >
            {opt.label}
          </ToggleGroupItem>
        ))}
      </ToggleGroup>
    </div>
  );
}

export { SegmentedControl };
