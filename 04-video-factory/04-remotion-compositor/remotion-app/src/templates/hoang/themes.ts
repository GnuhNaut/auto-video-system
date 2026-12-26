import type { FontFaceEntry } from "../../types";

export const HOANG_PALETTE = {
  bgDeep: "#081224",
  surface: "rgba(8, 18, 36, 0.84)",
  surfaceSoft: "rgba(15, 29, 56, 0.78)",
  border: "rgba(56, 189, 248, 0.34)",
  borderSoft: "rgba(148, 163, 184, 0.24)",
  inkLight: "#F8FAFC",
  inkMuted: "#CBD5E1",
  cobalt: "#0EA5E9",
  amber: "#F59E0B",
  drawSlate: "#94A3B8",
} as const;

export function resolveHoangAsset(
  rawRef: unknown,
  urlMap?: Record<string, string>
): string | undefined {
  const ref = String(rawRef || "").trim();
  if (!ref) return undefined;
  if (ref.startsWith("http://") || ref.startsWith("https://")) return ref;
  if (!urlMap) return undefined;
  if (urlMap[ref]) return urlMap[ref];
  const stem = ref.replace(/\.(png|svg|jpg|jpeg|webp)$/i, "").toLowerCase();
  return urlMap[stem];
}

export function buildHoangFontCss(fontUrls?: FontFaceEntry[]): string {
  if (!fontUrls || fontUrls.length === 0) return "";
  const rules: string[] = [];
  for (const f of fontUrls) {
    const safeFamily = f.family.replace(/"/g, "");
    const safeUrl = f.url.replace(/"/g, "");
    const low = safeFamily.toLowerCase();
    const weight = low.includes("black")
      ? 900
      : low.includes("extrabold")
      ? 800
      : low.includes("bold")
      ? 700
      : low.includes("semibold")
      ? 600
      : 400;
    rules.push(
      `@font-face { font-family: "${safeFamily}"; src: url("${safeUrl}"); font-weight: ${weight}; font-style: normal; font-display: block; }`
    );
    const compact = low.replace(/[^a-z0-9]/g, "");
    const canonical = compact.startsWith("oswald")
      ? "Oswald"
      : compact.startsWith("bevietnampro")
      ? "Be Vietnam Pro"
      : compact.startsWith("jetbrains")
      ? "JetBrains Mono"
      : null;
    if (canonical && canonical.toLowerCase() !== low) {
      rules.push(
        `@font-face { font-family: "${canonical}"; src: url("${safeUrl}"); font-weight: ${weight}; font-style: normal; font-display: block; }`
      );
    }
  }
  return rules.join("\n");
}
