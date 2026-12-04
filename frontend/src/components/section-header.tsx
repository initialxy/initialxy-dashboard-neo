import { Button } from "@/components/ui/button";

/** Uppercase label + mono counter + optional add action. EDITOR_UI §4.3. */
interface SectionHeaderProps {
  label: string;
  count?: number;
  /** Board capacity — rendered as ` · n / max` (FR-3 vocabulary). */
  max?: number;
  onAdd?: () => void;
}

function SectionHeader({ label, count, max, onAdd }: SectionHeaderProps) {
  return (
    <div className="mt-5 mb-3 flex items-baseline justify-between px-4 first:mt-2">
      <h2 className="text-body font-extrabold tracking-label text-secondary-foreground uppercase">
        {label}
        {count !== undefined && max !== undefined ? (
          <>
            {" "}
            · {count}
            <span className="font-mono text-caption font-semibold text-muted-foreground">
              {" "}
              / {max}
            </span>
          </>
        ) : null}
      </h2>
      {onAdd ? (
        <Button variant="link" size="sm" className="text-body font-bold" onClick={onAdd}>
          + Add
        </Button>
      ) : null}
    </div>
  );
}

export { SectionHeader };
