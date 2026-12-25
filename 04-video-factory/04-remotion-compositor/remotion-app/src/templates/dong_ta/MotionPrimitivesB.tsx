import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { evolvePath } from "@remotion/paths";
import { makePie } from "@remotion/shapes";
import { noise2D } from "@remotion/noise";
import { Activity, Flame, TrendingUp } from "lucide-react";
import { ClubCrest } from "../../components/BroadcastMotion";
import { type DongTaTheme, resolveMapAsset } from "./themes";

export type PrimitiveBProps = {
  data: Record<string, unknown>;
  theme: DongTaTheme;
  headingFont: string;
  bodyFont: string;
  badgeUrls?: Record<string, string>;
};

const box = (t: DongTaTheme): React.CSSProperties => ({
  width: "100%",
  backgroundColor: t.surface,
  backdropFilter: "blur(8px)",
  WebkitBackdropFilter: "blur(8px)",
  border: `1.5px solid ${t.border}`,
  borderRadius: 14,
  padding: "18px 22px",
  boxSizing: "border-box",
  boxShadow: "0 16px 40px rgba(0,0,0,0.45)",
});

/* 5. MOMENTUM_SPARKLINE (Live-drawn SVG trend curve via evolvePath + glowing spring points) */
export const MomentumSparklineGraphic: React.FC<PrimitiveBProps> = ({ data, theme, headingFont, bodyFont }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const headline = String(data.headline || "ĐÀ BÙNG NỔ BÀN THẮNG").toUpperCase();
  const endLabel = String(data.end_label || "+11 BÀN").toUpperCase();
  const subNote = String(data.sub_note || "");
  const pts = (Array.isArray(data.sparkline_points) ? data.sparkline_points : [1, 2, 2, 4, 6]).map(Number);

  const w = 540, h = 148;
  const maxV = Math.max(1, ...pts), minV = Math.min(0, ...pts), span = Math.max(1, maxV - minV);
  const coords = pts.map((v, i) => ({ x: 24 + (i / Math.max(1, pts.length - 1)) * (w - 48), y: h - 22 - ((v - minV) / span) * (h - 46) }));
  const lineD = coords.map((c, i) => `${i === 0 ? "M" : "L"} ${c.x.toFixed(1)} ${c.y.toFixed(1)}`).join(" ");
  const areaD = `${lineD} L ${coords[coords.length - 1].x.toFixed(1)} ${h - 14} L ${coords[0].x.toFixed(1)} ${h - 14} Z`;
  const prog = interpolate(frame, [0, 16], [0.18, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const ev = evolvePath(prog, lineD);

  return (
    <div style={box(theme)}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <TrendingUp size={26} color={theme.primary} />
          <span style={{ fontFamily: headingFont, fontSize: 32, fontWeight: 700, color: "#FFFFFF" }}>{headline}</span>
        </div>
        <span style={{ fontFamily: headingFont, fontSize: 36, fontWeight: 700, color: theme.highlight }}>{endLabel}</span>
      </div>
      <svg viewBox={`0 0 ${w} ${h}`} style={{ width: "100%", height: 148, display: "block" }}>
        <path d={areaD} fill={theme.glow} opacity={prog * 0.7} />
        <path d={lineD} fill="none" stroke={theme.primary} strokeWidth={6} strokeLinecap="round" strokeLinejoin="round" strokeDasharray={ev.strokeDasharray} strokeDashoffset={ev.strokeDashoffset} />
        {coords.map((c, i) => {
          const pop = spring({ frame: Math.max(0, frame - i * 2), fps, config: { damping: 14, stiffness: 220 } });
          return <circle key={i} cx={c.x} cy={c.y} r={(i === coords.length - 1 ? 10 : 7) * pop} fill={i === coords.length - 1 ? theme.highlight : "#FFFFFF"} stroke={theme.primary} strokeWidth={3} />;
        })}
      </svg>
      {subNote ? <div style={{ marginTop: 8, fontFamily: bodyFont, fontSize: 26, fontWeight: 800, color: "#E2E8F0" }}>{subNote}</div> : null}
    </div>
  );
};

/* 6. ODOMETER_STAT (Giant 104px rolling counter + highlighter marker sweep) */
export const OdometerStatGraphic: React.FC<PrimitiveBProps> = ({ data, theme, headingFont, bodyFont }) => {
  const frame = useCurrentFrame();
  const target = Number(data.stat_value ?? 5);
  const decimals = Number(data.decimals ?? (Number.isInteger(target) ? 0 : 2));
  const prefix = String(data.stat_prefix || ""), suffix = String(data.stat_suffix || "");
  const headline = String(data.headline || "").toUpperCase();
  const highlightPhrase = String(data.highlight_phrase || "").toUpperCase();

  const prog = interpolate(frame, [0, 14], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const val = target * (1 - Math.pow(1 - prog, 3));
  const cur = decimals > 0 ? val.toFixed(decimals) : String(Math.round(val));
  const sweep = interpolate(frame, [3, 14], [0.15, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });

  return (
    <div style={{ ...box(theme), textAlign: "center" }}>
      <div style={{ display: "inline-flex", alignItems: "center", gap: 8, marginBottom: 6 }}>
        <Flame size={24} color={theme.primary} />
        <span style={{ fontFamily: bodyFont, fontSize: 24, fontWeight: 800, color: "#CBD5E1", letterSpacing: "0.05em" }}>{headline}</span>
      </div>
      <div style={{ fontFamily: headingFont, fontSize: 104, fontWeight: 700, color: theme.highlight, lineHeight: 0.96, fontVariantNumeric: "tabular-nums" }}>
        {prefix}{cur}{suffix}
      </div>
      {highlightPhrase ? (
        <div style={{ position: "relative", display: "inline-block", marginTop: 10, padding: "6px 18px" }}>
          <div style={{ position: "absolute", inset: 0, backgroundColor: theme.primary, borderRadius: 6, transformOrigin: "left center", transform: `scaleX(${sweep})` }} />
          <span style={{ position: "relative", fontFamily: bodyFont, fontSize: 28, fontWeight: 800, color: "#090D16" }}>{highlightPhrase}</span>
        </div>
      ) : null}
    </div>
  );
};

/* 7. FORM_RADAR (SVG makePie sweeping arc + staggered W/D/L streak pills) */
export const FormRadarGraphic: React.FC<PrimitiveBProps> = ({ data, theme, headingFont, bodyFont }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const headline = String(data.headline || "PHONG ĐỘ THỰC TẾ").toUpperCase();
  const piePct = Number(data.pie_pct ?? 80);
  const pieLabel = String(data.pie_label || "BẤT BẠI").toUpperCase();
  const streak = (Array.isArray(data.streak_items) ? data.streak_items : ["W", "W", "W", "D", "W"]).map((x) => String(x).toUpperCase());
  const subNote = String(data.sub_note || "");

  const prog = interpolate(frame, [0, 16], [0.15, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const pie = makePie({ radius: 56, progress: Math.min(1, (piePct / 100) * prog) });

  return (
    <div style={box(theme)}>
      <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 10 }}>
        <Activity size={26} color={theme.primary} />
        <span style={{ fontFamily: headingFont, fontSize: 32, fontWeight: 700, color: "#FFFFFF" }}>{headline}</span>
      </div>
      <div style={{ display: "flex", alignItems: "center", gap: 20 }}>
        <div style={{ position: "relative", width: 118, height: 118, flexShrink: 0 }}>
          <svg viewBox="0 0 112 112" style={{ width: 118, height: 118 }}>
            <circle cx={56} cy={56} r={54} fill="rgba(255,255,255,0.10)" />
            <path d={pie.path} fill={theme.primary} />
            <circle cx={56} cy={56} r={38} fill={theme.deepBg} />
          </svg>
          <div style={{ position: "absolute", inset: 0, display: "flex", alignItems: "center", justifyContent: "center" }}>
            <span style={{ fontFamily: headingFont, fontSize: 34, fontWeight: 700, color: "#FFFFFF" }}>{Math.round(piePct * prog)}%</span>
          </div>
        </div>
        <div style={{ flex: 1, display: "flex", flexDirection: "column", gap: 8 }}>
          <span style={{ fontFamily: bodyFont, fontSize: 26, fontWeight: 800, color: theme.highlight }}>{pieLabel}</span>
          <div style={{ display: "flex", gap: 8 }}>
            {streak.map((res, i) => {
              const pop = spring({ frame: Math.max(0, frame - i * 2), fps, config: { damping: 14, stiffness: 240 } });
              const bg = res === "W" ? "#10B981" : res === "D" ? "#64748B" : theme.alert;
              return (
                <div key={i} style={{ width: 52, height: 48, borderRadius: 8, backgroundColor: bg, color: "#FFFFFF", fontFamily: headingFont, fontSize: 28, fontWeight: 700, display: "flex", alignItems: "center", justifyContent: "center", transform: `scale(${pop})` }}>
                  {res}
                </div>
              );
            })}
          </div>
          {subNote ? <span style={{ fontFamily: bodyFont, fontSize: 25, fontWeight: 700, color: "#E2E8F0" }}>{subNote}</span> : null}
        </div>
      </div>
    </div>
  );
};

/* 8. VERDICT_STAMP (Beat 5 — Converging crests + spring slammed ribbon + 3-frame noise2D shake + CTA) */
export const VerdictStampGraphic: React.FC<PrimitiveBProps> = ({ data, theme, headingFont, bodyFont, badgeUrls }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const badge = String(data.badge || "CỬA TRÊN ĐẦY RỦI RO").toUpperCase();
  const cta = String(data.question_cta || "Fan cửa trên dám chắc thắng gọn không?");
  const homeTeam = String(data.home_team || "INTER").toUpperCase();
  const awayTeam = String(data.away_team || "LAZIO").toUpperCase();

  const slam = spring({ frame, fps, config: { damping: 13, stiffness: 260, mass: 0.6 } });
  const sx = frame <= 3 ? noise2D("vX", frame, 3) * 8 : 0;
  const sy = frame <= 3 ? noise2D("vY", 4, frame) * 6 : 0;
  const offset = interpolate(slam, [0, 1], [32, 0]);

  return (
    <div style={{ ...box(theme), textAlign: "center", transform: `translate(${sx}px, ${sy}px)` }}>
      <div style={{ display: "flex", alignItems: "center", justifyContent: "center", gap: 34, marginBottom: 12 }}>
        <div style={{ transform: `translateX(${-offset}px)` }}>
          <ClubCrest src={resolveMapAsset(data.home_badge, badgeUrls)} label={homeTeam} accentColor={theme.primary} size={74} />
        </div>
        <span style={{ fontFamily: headingFont, fontSize: 38, fontWeight: 700, color: theme.alert }}>VS</span>
        <div style={{ transform: `translateX(${offset}px)` }}>
          <ClubCrest src={resolveMapAsset(data.away_badge, badgeUrls)} label={awayTeam} accentColor={theme.highlight} size={74} />
        </div>
      </div>
      <div style={{ display: "inline-block", backgroundColor: theme.alert, color: "#FFFFFF", fontFamily: headingFont, fontSize: 48, fontWeight: 700, letterSpacing: "0.03em", padding: "12px 26px 8px", borderRadius: 8, border: `2px solid ${theme.highlight}`, transform: `skewX(-5deg) scale(${interpolate(slam, [0, 1], [1.24, 1])})`, lineHeight: 1.08 }}>
        <div style={{ transform: "skewX(5deg)" }}>{badge}</div>
      </div>
      <div style={{ marginTop: 12, backgroundColor: "rgba(255,255,255,0.10)", border: `1.5px solid ${theme.primary}`, borderRadius: 10, padding: "10px 18px", fontFamily: bodyFont, fontSize: 27, fontWeight: 800, color: theme.highlight, lineHeight: 1.2 }}>
        {cta}
      </div>
    </div>
  );
};
