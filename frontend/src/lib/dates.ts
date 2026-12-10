import { format, parseISO } from "date-fns";

export function formatIsoDate(iso: string | null | undefined): string {
  if (!iso) return "—";
  try {
    return format(parseISO(iso), "dd MMM yyyy");
  } catch {
    return iso;
  }
}

export function formatShortDate(iso: string): string {
  try {
    return format(parseISO(iso), "dd MMM");
  } catch {
    return iso;
  }
}
