import { cn } from "@/lib/utils";
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";

/**
 * Single-select control, two visual variants over one ToggleGroup primitive:
 * `track` (settings segmented control) and `chips` (due-date pills).
 * EDITOR_UI §4.10.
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

function SegmentedControl<T extends string>({
  value,
  options,
  onChange,
  variant = "track",
  compact = false,
  className,
}: SegmentedControlProps<T>) {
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
    <ToggleGroup
      type="single"
      spacing={2}
      value={value}
      onValueChange={(next) => {
        if (next) onChange(next as T);
      }}
      className={cn("rounded-lg bg-muted p-0.5", className)}
    >
      {options.map((opt) => (
        <ToggleGroupItem
          key={opt.value}
          value={opt.value}
          className={cn(
            "rounded-md text-caption font-bold text-secondary-foreground data-[state=on]:bg-card data-[state=on]:text-foreground data-[state=on]:shadow-card",
            compact ? "w-13 py-2" : "w-20 py-2",
          )}
        >
          {opt.label}
        </ToggleGroupItem>
      ))}
    </ToggleGroup>
  );
}

export { SegmentedControl };
