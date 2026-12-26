import React from "react";
import { Img, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";

/**
 * Reusable Cross-Channel Broadcast Motion Primitives (v2.1, 0-token).
 * Pure Remotion frame-driven animations (no CSS transitions, zero AI neon glow).
 */

export const AnimatedCounter: React.FC<{
  target: number;
  durationFrames?: number;
  delayFrames?: number;
  prefix?: string;
  suffix?: string;
  decimals?: number;
  style?: React.CSSProperties;
}> = ({
  target,
  durationFrames = 16,
  delayFrames = 0,
  prefix = "",
  suffix = "",
  decimals = 0,
  style,
}) => {
  const frame = useCurrentFrame();
  const local = Math.max(0, frame - delayFrames);
  const progress = interpolate(local, [0, Math.max(1, durationFrames)], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  // Ease-out cubic for decisive broadcast stop
  const eased = 1 - Math.pow(1 - progress, 3);
  const current = target * eased;
  const formatted =
    decimals > 0 ? current.toFixed(decimals) : String(Math.round(current));

  return (
    <span style={{ fontVariantNumeric: "tabular-nums", ...style }}>
      {prefix}
      {formatted}
      {suffix}
    </span>
  );
};

export const AnimatedStatBar: React.FC<{
  value: number;
  maxValue: number;
  color: string;
  delayFrames?: number;
  height?: number;
}> = ({ value, maxValue, color, delayFrames = 2, height = 14 }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const prog = spring({
    frame: Math.max(0, frame - delayFrames),
    fps,
    config: { damping: 24, stiffness: 180, mass: 0.7 },
  });
  const pct = Math.min(100, Math.max(4, (value / Math.max(1, maxValue)) * 100)) * prog;

  return (
    <div
      style={{
        width: "100%",
        height,
        backgroundColor: "rgba(255, 255, 255, 0.10)",
        borderRadius: 3,
        overflow: "hidden",
      }}
    >
      <div
        style={{
          width: `${pct}%`,
          height: "100%",
          backgroundColor: color,
          borderRadius: 3,
        }}
      />
    </div>
  );
};

export const ClubCrest: React.FC<{
  src?: string;
  label: string;
  accentColor?: string;
  size?: number;
  surfaceColor?: string;
}> = ({ src, label, accentColor = "#E11D48", size = 64, surfaceColor = "rgba(15, 23, 42, 0.75)" }) => {
  const initials = label
    .trim()
    .split(/\s+/)
    .map((w) => w[0] || "")
    .join("")
    .slice(0, 3)
    .toUpperCase();

  return (
    <div
      style={{
        width: size,
        height: size,
        borderRadius: Math.round(size * 0.2),
        backgroundColor: surfaceColor,
        border: `1.5px solid rgba(255, 255, 255, 0.22)`,
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        padding: Math.round(size * 0.08),
        flexShrink: 0,
        boxSizing: "border-box",
      }}
    >
      {src ? (
        <Img
          src={src}
          style={{
            width: "100%",
            height: "100%",
            objectFit: "contain",
          }}
        />
      ) : (
        <span
          style={{
            fontFamily: '"Oswald", "Be Vietnam Pro", sans-serif',
            fontWeight: 700,
            fontSize: Math.round(size * 0.34),
            color: accentColor,
            letterSpacing: "0.04em",
          }}
        >
          {initials}
        </span>
      )}
    </div>
  );
};

export const EditorialReveal: React.FC<{
  delayFrames?: number;
  distanceY?: number;
  children: React.ReactNode;
  style?: React.CSSProperties;
}> = ({ delayFrames = 0, distanceY = 10, children, style }) => {
  const frame = useCurrentFrame();
  // Cap stagger at <= 2 frames so main text/logos start appearing right at frame 0
  const effDelay = Math.min(2, Math.max(0, delayFrames));
  const local = Math.max(0, frame - effDelay);
  const progress = interpolate(local, [0, 5], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const eased = 1 - Math.pow(1 - progress, 3);
  const translateY = interpolate(eased, [0, 1], [distanceY, 0]);
  // Start visible at frame 0 (opacity 0 -> 1 over 5 frames; lead element starts at 0.35 so frame +0 is never blank)
  const opacity = interpolate(local, [0, 5], [effDelay === 0 ? 0.35 : 0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  return (
    <div
      style={{
        transform: `translateY(${translateY}px)`,
        opacity,
        ...style,
      }}
    >
      {children}
    </div>
  );
};

export const ScoreSlamCard: React.FC<{
  homeTeam: string;
  awayTeam: string;
  homeScore: number;
  awayScore: number;
  homeBadge?: string;
  awayBadge?: string;
  accentColor?: string;
  verdict?: string;
  headingFont: string;
  bodyFont: string;
  crestSurfaceColor?: string;
}> = ({
  homeTeam,
  awayTeam,
  homeScore,
  awayScore,
  homeBadge,
  awayBadge,
  accentColor = "#E11D48",
  verdict,
  headingFont,
  bodyFont,
  crestSurfaceColor,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const slam = spring({
    frame,
    fps,
    config: { damping: 16, stiffness: 260, mass: 0.55 },
  });
  const scoreScale = interpolate(slam, [0, 1], [1.14, 1.0]);
  const scoreOpacity = interpolate(frame, [0, 5], [0.35, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  return (
    <div
      style={{
        width: "100%",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        gap: 16,
      }}
    >
      <div
        style={{
          width: "100%",
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          gap: 14,
        }}
      >
        <div
          style={{
            flex: 1,
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            gap: 8,
            minWidth: 0,
          }}
        >
          <ClubCrest src={homeBadge} label={homeTeam} accentColor={accentColor} size={74} surfaceColor={crestSurfaceColor} />
          <span
            style={{
              fontFamily: headingFont,
              fontSize: 32,
              fontWeight: 700,
              color: "#FFFFFF",
              textTransform: "uppercase",
              letterSpacing: "0.02em",
              textAlign: "center",
            }}
          >
            {homeTeam}
          </span>
        </div>

        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: 14,
            backgroundColor: "rgba(255, 255, 255, 0.06)",
            border: `2px solid ${accentColor}`,
            borderRadius: 8,
            padding: "8px 26px",
            transform: `scale(${scoreScale})`,
            opacity: scoreOpacity,
            fontVariantNumeric: "tabular-nums",
          }}
        >
          <span
            style={{
              fontFamily: headingFont,
              fontSize: 108,
              fontWeight: 700,
              color: "#FFFFFF",
              lineHeight: 0.94,
            }}
          >
            {homeScore}
          </span>
          <span
            style={{
              fontFamily: headingFont,
              fontSize: 64,
              fontWeight: 700,
              color: accentColor,
              lineHeight: 0.94,
            }}
          >
            -
          </span>
          <span
            style={{
              fontFamily: headingFont,
              fontSize: 108,
              fontWeight: 700,
              color: "#FFFFFF",
              lineHeight: 0.94,
            }}
          >
            {awayScore}
          </span>
        </div>

        <div
          style={{
            flex: 1,
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            gap: 8,
            minWidth: 0,
          }}
        >
          <ClubCrest src={awayBadge} label={awayTeam} accentColor="#94A3B8" size={74} surfaceColor={crestSurfaceColor} />
          <span
            style={{
              fontFamily: headingFont,
              fontSize: 32,
              fontWeight: 700,
              color: "#FFFFFF",
              textTransform: "uppercase",
              letterSpacing: "0.02em",
              textAlign: "center",
            }}
          >
            {awayTeam}
          </span>
        </div>
      </div>

      {verdict ? (
        <EditorialReveal delayFrames={2}>
          <div
            style={{
              backgroundColor: accentColor,
              color: "#FFFFFF",
              fontFamily: bodyFont,
              fontSize: 30,
              fontWeight: 800,
              letterSpacing: "0.02em",
              textTransform: "uppercase",
              padding: "10px 26px",
              borderRadius: 6,
              textAlign: "center",
              lineHeight: 1.15,
            }}
          >
            {verdict}
          </div>
        </EditorialReveal>
      ) : null}
    </div>
  );
};
