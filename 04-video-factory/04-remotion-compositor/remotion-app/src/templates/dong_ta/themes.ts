import type { FontFaceEntry } from "../../types";

export type DongTaThemeId =
  | "emerald_editorial"
  | "telemetry_alert"
  | "tactical_cyber"
  | "tempo_heat";

export type DongTaTheme = {
  id: DongTaThemeId;
  primary: string;
  alert: string;
  highlight: string;
  surface: string;
  border: string;
  glow: string;
  deepBg: string;
};

export const DONG_TA_THEMES: Record<DongTaThemeId, DongTaTheme> = {
  emerald_editorial: {
    id: "emerald_editorial",
    primary: "#10B981",
    alert: "#E11D48",
    highlight: "#FACC15",
    surface: "rgba(7, 22, 16, 0.72)",
    border: "rgba(16, 185, 129, 0.42)",
    glow: "rgba(16, 185, 129, 0.35)",
    deepBg: "#06140F",
  },
  telemetry_alert: {
    id: "telemetry_alert",
    primary: "#F59E0B",
    alert: "#EF4444",
    highlight: "#FDE047",
    surface: "rgba(12, 16, 26, 0.72)",
    border: "rgba(245, 158, 11, 0.44)",
    glow: "rgba(245, 158, 11, 0.35)",
    deepBg: "#090D16",
  },
  tactical_cyber: {
    id: "tactical_cyber",
    primary: "#06B6D4",
    alert: "#F43F5E",
    highlight: "#22C55E",
    surface: "rgba(8, 18, 30, 0.72)",
    border: "rgba(6, 182, 212, 0.44)",
    glow: "rgba(6, 182, 212, 0.35)",
    deepBg: "#06101B",
  },
  tempo_heat: {
    id: "tempo_heat",
    primary: "#F97316",
    alert: "#E11D48",
    highlight: "#FACC15",
    surface: "rgba(22, 10, 12, 0.72)",
    border: "rgba(249, 115, 22, 0.44)",
    glow: "rgba(249, 115, 22, 0.35)",
    deepBg: "#13080A",
  },
};

export function getDongTaTheme(rawId: unknown): DongTaTheme {
  const key = String(rawId || "telemetry_alert").trim() as DongTaThemeId;
  return DONG_TA_THEMES[key] ?? DONG_TA_THEMES.telemetry_alert;
}

export function resolveMapAsset(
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

export function buildDongTaFontCss(fontUrls?: FontFaceEntry[]): string {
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
      : null;
    if (canonical && canonical.toLowerCase() !== low) {
      rules.push(
        `@font-face { font-family: "${canonical}"; src: url("${safeUrl}"); font-weight: ${weight}; font-style: normal; font-display: block; }`
      );
    }
  }
  return rules.join("\n");
}
