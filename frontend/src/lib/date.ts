// Local-today helper: `YYYY-MM-DD` in the phone's own timezone
// (`toLocaleDateString("en-CA")` is the ISO-shaped local date).
function todayISO(): string {
  return new Date().toLocaleDateString("en-CA");
}

export { todayISO };
