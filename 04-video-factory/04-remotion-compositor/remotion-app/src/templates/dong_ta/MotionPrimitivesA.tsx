import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { evolvePath } from "@remotion/paths";
import { noise2D } from "@remotion/noise";
import { AlertTriangle, BatteryLow, Clock, Zap } from "lucide-react";
import type { DongTaTheme } from "./themes";

export type PrimitiveProps = {
  data: Record<string, unknown>;
  theme: DongTaTheme;
  headingFont: string;
  bodyFont: string;
  pivotLocalFrame?: number;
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

/* 1. POLL_SHATTER (Beat 1 Hook + pivotFrame SVG brush slash + 4-frame noise2D camera shake) */
export const PollShatterHero: React.FC<PrimitiveProps> = ({ data, theme, headingFont, bodyFont, pivotLocalFrame = 42 }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const pct = Number(data.poll_pct ?? 82);
  const pollLabel = String(data.poll_label || "TIN CỬA TRÊN THẮNG GỌN").toUpperCase();
  const crowdText = String(data.crowd_text || "");
  const stampText = String(data.stamp_text || "CẢNH BÁO LỆCH PHA").toUpperCase();

  const bar = interpolate(frame, [0, 14], [0.18, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const slash = interpolate(frame, [pivotLocalFrame, pivotLocalFrame + 6], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const shaking = frame >= pivotLocalFrame && frame <= pivotLocalFrame + 4;
  const sx = shaking ? noise2D("shX", frame * 0.9, 1) * 10 : 0;
  const sy = shaking ? noise2D("shY", 2, frame * 0.9) * 8 : 0;

  const slashD = "M 18 158 Q 280 86 540 94 T 870 28";
  const ev = evolvePath(slash, slashD);
  const stSpring = spring({ frame: Math.max(0, frame - (pivotLocalFrame + 2)), fps, config: { damping: 14, stiffness: 260, mass: 0.6 } });

  return (
    <div style={{ ...box(theme), position: "relative", transform: `translate(${sx}px, ${sy}px)` }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", marginBottom: 8 }}>
        <span style={{ fontFamily: bodyFont, fontSize: 24, fontWeight: 800, color: "#CBD5E1", letterSpacing: "0.05em" }}>{pollLabel}</span>
        <span style={{ fontFamily: headingFont, fontSize: 52, fontWeight: 700, color: theme.primary, lineHeight: 1 }}>{Math.round(pct * bar)}%</span>
      </div>
      <div style={{ width: "100%", height: 18, borderRadius: 9, backgroundColor: "rgba(255,255,255,0.14)", overflow: "hidden" }}>
        <div style={{ width: `${pct * bar}%`, height: "100%", backgroundColor: slash > 0.2 ? theme.alert : theme.primary, borderRadius: 9 }} />
      </div>
      <div style={{ marginTop: 12, fontFamily: bodyFont, fontSize: 32, fontWeight: 800, color: slash > 0.25 ? "rgba(255,255,255,0.52)" : "#FFFFFF", lineHeight: 1.24, textAlign: "center" }}>
        “{crowdText}”
      </div>
      {slash > 0 ? (
        <svg viewBox="0 0 900 190" style={{ position: "absolute", inset: 0, width: "100%", height: "100%", pointerEvents: "none" }}>
          <path d={slashD} fill="none" stroke={theme.alert} strokeWidth={14} strokeLinecap="round" strokeDasharray={ev.strokeDasharray} strokeDashoffset={ev.strokeDashoffset} />
        </svg>
      ) : null}
      {frame >= pivotLocalFrame + 2 ? (
        <div style={{ position: "absolute", right: 20, bottom: -22, backgroundColor: theme.alert, color: "#FFFFFF", fontFamily: headingFont, fontSize: 30, fontWeight: 700, letterSpacing: "0.05em", padding: "7px 20px", borderRadius: 6, border: "2px solid #FFFFFF", transform: `rotate(-4deg) scale(${interpolate(stSpring, [0, 1], [1.45, 1])})`, opacity: interpolate(stSpring, [0, 0.3], [0.4, 1], { extrapolateRight: "clamp" }) }}>
          {stampText}
        </div>
      ) : null}
    </div>
  );
};

/* 2. PITCH_FRACTURE (Transparent SVG Tactical Pitch + pulsing missing spine nodes) */
export const PitchFractureGraphic: React.FC<PrimitiveProps> = ({ data, theme, headingFont, bodyFont }) => {
  const frame = useCurrentFrame();
  const headline = String(data.headline || "ĐỨT TRỤC DỌC TUYẾN GIỮA").toUpperCase();
  const teamName = String(data.team_name || "INTER").toUpperCase();
  const formation = String(data.formation || "3-5-2");
  const missing = (Array.isArray(data.missing_positions) ? data.missing_positions : []) as Array<{ label: string; x: number; y: number }>;

  const prog = interpolate(frame, [0, 14], [0.25, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const pitchD = "M 20 14 L 540 14 L 540 246 L 20 246 Z M 280 14 L 280 246 M 20 74 L 94 74 L 94 186 L 20 186 M 540 74 L 466 74 L 466 186 L 540 186";
  const ev = evolvePath(prog, pitchD);
  const pulse = 0.65 + 0.35 * Math.sin(frame * 0.45);
  const healthy = [[75, 130], [165, 62], [165, 130], [165, 198], [325, 65], [325, 195], [455, 95], [455, 165]];

  return (
    <div style={box(theme)}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
          <AlertTriangle size={26} color={theme.alert} />
          <span style={{ fontFamily: headingFont, fontSize: 32, fontWeight: 700, color: "#FFFFFF" }}>{headline}</span>
        </div>
        <span style={{ fontFamily: bodyFont, fontSize: 24, fontWeight: 800, color: theme.primary }}>{teamName} · {formation}</span>
      </div>
      <svg viewBox="0 0 560 260" style={{ width: "100%", height: 220, display: "block" }}>
        <path d={pitchD} fill="rgba(16,185,129,0.08)" stroke="rgba(255,255,255,0.38)" strokeWidth={2.5} strokeDasharray={ev.strokeDasharray} strokeDashoffset={ev.strokeDashoffset} />
        <circle cx={280} cy={130} r={42} fill="none" stroke="rgba(255,255,255,0.3)" strokeWidth={2} />
        {missing.map((m, i) => (
          <line key={`ln-${i}`} x1={165} y1={130} x2={m.x} y2={m.y} stroke={theme.alert} strokeWidth={3.5} strokeDasharray="8 6" opacity={pulse} />
        ))}
        {healthy.map(([x, y], i) => (
          <circle key={`h-${i}`} cx={x} cy={y} r={9} fill="rgba(255,255,255,0.75)" />
        ))}
        {missing.map((m, i) => (
          <g key={`m-${i}`}>
            <circle cx={m.x} cy={m.y} r={22} fill={theme.alert} opacity={0.28 * pulse} />
            <circle cx={m.x} cy={m.y} r={14} fill={theme.alert} stroke="#FFFFFF" strokeWidth={2.5} />
            <text x={m.x} y={m.y + 5} textAnchor="middle" fill="#FFFFFF" fontSize={16} fontWeight={900}>✕</text>
            <text x={m.x} y={m.y + 36} textAnchor="middle" fill="#FFFFFF" fontSize={22} fontWeight={800} fontFamily={bodyFont}>{m.label}</text>
          </g>
        ))}
      </svg>
    </div>
  );
};

/* 3. STAMINA_DRAIN (72H Clock + SVG Battery Draining Emerald -> Red) */
export const StaminaDrainGraphic: React.FC<PrimitiveProps> = ({ data, theme, headingFont, bodyFont }) => {
  const frame = useCurrentFrame();
  const headline = String(data.headline || "QUÁ TẢI THỂ LỰC").toUpperCase();
  const startPct = Number(data.battery_start_pct ?? 100);
  const endPct = Number(data.battery_end_pct ?? 28);
  const metricLabel = String(data.metric_label || "72 GIỜ / TRẬN").toUpperCase();
  const subNote = String(data.sub_note || "");

  const prog = interpolate(frame, [0, 18], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const cur = Math.round(startPct + (endPct - startPct) * (1 - Math.pow(1 - prog, 3)));
  const col = cur > 55 ? "#10B981" : cur > 38 ? theme.primary : theme.alert;
  const blink = cur <= 35 ? 0.65 + 0.35 * Math.sin(frame * 0.55) : 1;

  return (
    <div style={box(theme)}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
          <BatteryLow size={28} color={theme.alert} />
          <span style={{ fontFamily: headingFont, fontSize: 34, fontWeight: 700, color: "#FFFFFF" }}>{headline}</span>
        </div>
        <div style={{ display: "inline-flex", alignItems: "center", gap: 6, backgroundColor: "rgba(239,68,68,0.22)", border: `1.5px solid ${theme.alert}`, borderRadius: 8, padding: "4px 12px" }}>
          <Clock size={20} color={theme.alert} />
          <span style={{ fontFamily: headingFont, fontSize: 26, fontWeight: 700, color: "#FFFFFF" }}>{metricLabel}</span>
        </div>
      </div>
      <div style={{ display: "flex", alignItems: "center", gap: 16 }}>
        <svg viewBox="0 0 420 84" style={{ flex: 1, height: 84 }}>
          <rect x={4} y={8} width={394} height={68} rx={12} fill="rgba(255,255,255,0.08)" stroke="rgba(255,255,255,0.5)" strokeWidth={3} />
          <rect x={402} y={26} width={14} height={32} rx={4} fill="rgba(255,255,255,0.5)" />
          <rect x={14} y={18} width={Math.max(12, 374 * (cur / 100))} height={48} rx={7} fill={col} opacity={blink} />
        </svg>
        <div style={{ fontFamily: headingFont, fontSize: 78, fontWeight: 700, color: col, lineHeight: 1, minWidth: 148, textAlign: "right" }}>{cur}%</div>
      </div>
      {subNote ? <div style={{ marginTop: 10, fontFamily: bodyFont, fontSize: 26, fontWeight: 800, color: "#E2E8F0" }}>{subNote}</div> : null}
    </div>
  );
};

/* 4. COUNTER_ARROWS (3D-Tilted SVG Tactical Grid + 3 Curved Counter Arrows via evolvePath) */
export const CounterArrowsGraphic: React.FC<PrimitiveProps> = ({ data, theme, headingFont, bodyFont }) => {
  const frame = useCurrentFrame();
  const headline = String(data.headline || "PHẢN CÔNG XUYÊN LƯNG").toUpperCase();
  const tag = String(data.tag || "HÀNG THỦ DÂNG CAO").toUpperCase();
  const prog = interpolate(frame, [0, 16], [0.15, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const arrows = ["M 60 190 Q 170 110 265 42", "M 275 200 Q 280 115 280 34", "M 495 190 Q 385 110 295 42"];

  return (
    <div style={box(theme)}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <Zap size={26} color={theme.highlight} />
          <span style={{ fontFamily: headingFont, fontSize: 32, fontWeight: 700, color: "#FFFFFF" }}>{headline}</span>
        </div>
        <span style={{ fontFamily: bodyFont, fontSize: 24, fontWeight: 800, color: theme.alert }}>{tag}</span>
      </div>
      <div style={{ perspective: 900 }}>
        <svg viewBox="0 0 560 220" style={{ width: "100%", height: 186, transform: "rotateX(18deg)" }}>
          <rect x={16} y={14} width={528} height={192} rx={10} fill="rgba(255,255,255,0.06)" stroke="rgba(255,255,255,0.3)" strokeWidth={2} />
          <line x1={16} y1={96} x2={544} y2={96} stroke={theme.alert} strokeWidth={4} strokeDasharray="12 8" />
          {arrows.map((d, i) => {
            const p = Math.min(1, Math.max(0, prog * 1.15 - i * 0.08));
            const ev = evolvePath(p, d);
            const tip = i === 0 ? "265,42 246,45 256,60" : i === 1 ? "280,34 268,52 292,52" : "295,42 314,45 304,60";
            return (
              <g key={i}>
                <path d={d} fill="none" stroke={theme.primary} strokeWidth={7} strokeLinecap="round" strokeDasharray={ev.strokeDasharray} strokeDashoffset={ev.strokeDashoffset} />
                {p > 0.72 ? <polygon points={tip} fill={theme.highlight} opacity={Math.min(1, (p - 0.72) / 0.25)} /> : null}
              </g>
            );
          })}
        </svg>
      </div>
    </div>
  );
};
