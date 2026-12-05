// Pure list mutations shared by the editor screens (Q7.1). The add/edit
// screens and the edit screen's delete flow all reshape the stocks/tasks
// arrays by hand; these are the only shapes they take. Unit-tested in the
// 5.4 suite (vitest).

/** Append to the end — the add flow. */
export function appendItem<T>(items: readonly T[], value: T): T[] {
  return [...items, value];
}

/** Replace the item at `index`; position/order is preserved (FR-12). */
export function replaceAt<T>(items: readonly T[], index: number, value: T): T[] {
  return items.map((item, i) => (i === index ? value : item));
}

/** Replace every item matching `predicate` with `value` — e.g. swapping a
 *  stock's symbol in place while keeping its ord. */
export function replaceWhere<T>(
  items: readonly T[],
  predicate: (item: T) => boolean,
  value: T,
): T[] {
  return items.map((item) => (predicate(item) ? value : item));
}

/** Remove every item matching `predicate` — the edit screen's deletes. */
export function removeWhere<T>(items: readonly T[], predicate: (item: T) => boolean): T[] {
  return items.filter((item) => !predicate(item));
}

/** Remove the item at `index` (tasks have no ids — position is the key). */
export function removeAt<T>(items: readonly T[], index: number): T[] {
  return items.filter((_, i) => i !== index);
}
