import type { ReactNode } from "react";

/**
 * Responsive list: a real table layout from 768px up, stacked labelled cards
 * below it (no horizontal scrolling at 375px). One DOM structure; ARIA roles
 * keep table semantics even where CSS overrides `display`.
 */
const ROW =
  "block border-b border-line px-4 py-3 md:table-row md:border-b md:px-0 md:py-0 md:hover:bg-surface/60 max-md:mb-3 max-md:rounded-card max-md:border max-md:bg-surface/40";
const CELL =
  "flex items-start justify-between gap-4 py-1 break-words before:shrink-0 before:font-mono before:text-[10px] before:tracking-widest before:text-muted before:uppercase before:content-[attr(data-label)] md:table-cell md:px-3 md:py-3 md:align-top md:before:content-none";

export interface Column<T> {
  key: string;
  header: string;
  cell: (row: T) => ReactNode;
  /** Cells without a label (e.g. action buttons) span the card width. */
  unlabeled?: boolean;
  className?: string;
}

export function DataTable<T>({
  columns,
  rows,
  rowKey,
  rowTestId,
  label,
  testId,
  rowAttrs,
}: {
  columns: readonly Column<T>[];
  rows: readonly T[];
  rowKey: (row: T) => string;
  rowTestId: string;
  label: string;
  testId: string;
  rowAttrs?: (row: T) => Record<string, string | undefined>;
}) {
  return (
    <div role="table" aria-label={label} className="block w-full md:table md:border-collapse" data-testid={testId}>
      <div role="rowgroup" className="hidden md:table-header-group">
        <div role="row" className="md:table-row">
          {columns.map((c) => (
            <div
              key={c.key}
              role="columnheader"
              className="border-b border-line-strong px-3 py-2.5 text-left font-mono text-[10px] font-normal tracking-widest text-muted uppercase md:table-cell"
            >
              {c.header}
            </div>
          ))}
        </div>
      </div>
      <div role="rowgroup" className="block md:table-row-group">
        {rows.map((row) => (
          <div key={rowKey(row)} role="row" data-testid={rowTestId} className={ROW} {...rowAttrs?.(row)}>
            {columns.map((c) => (
              <div
                key={c.key}
                role="cell"
                data-col={c.key}
                {...(c.unlabeled ? {} : { "data-label": c.header })}
                className={`${CELL} ${c.unlabeled ? "max-md:pt-2" : ""} ${c.className ?? ""}`}
              >
                {c.cell(row)}
              </div>
            ))}
          </div>
        ))}
      </div>
    </div>
  );
}
