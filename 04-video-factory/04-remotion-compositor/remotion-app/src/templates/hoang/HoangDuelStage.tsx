import React from "react";
import { AbsoluteFill, Img, OffthreadVideo, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { HOANG_PALETTE, resolveHoangAsset } from "./themes";

export type PlayerEntry = {
  name: string;
  photo?: string;
  stat?: string;
};

export type HoangStageProps = {
  mediaSrc?: string;
  data: Record<string, unknown>;
  headingFont: string;
  bodyFont: string;
  badgeUrls?: Record<string, string>;
  playerUrls?: Record<string, string>;
  homeTeam: string;
  awayTeam: string;
  homeBadge?: string;
  awayBadge?: string;
};

const HOME_TINT = "#0EA5E9";
const AWAY_TINT = "#F59E0B";

const PitchScrim: React.FC<{ strong?: boolean }> = ({ strong = false }) => (
  <AbsoluteFill
    style={{
      backgroundImage: strong
        ? "linear-gradient(180deg, rgba(6,13,26,0.62) 0%, rgba(6,13,26,0.34) 22%, rgba(6,13,26,0.48) 58%, rgba(6,13,26,0.92) 100%)"
        : "linear-gradient(180deg, rgba(6,13,26,0.34) 0%, rgba(6,13,26,0.0) 20%, rgba(6,13,26,0.0) 68%, rgba(6,13,26,0.74) 100%)",
    }}
  />
);

const CrispCrest: React.FC<{ src?: string; label: string; size: number }> = ({ src, label, size }) => (
  <div
    style={{
      width: size,
      height: size,
      borderRadius: Math.round(size * 0.2),
      backgroundColor: "rgba(248, 250, 252, 0.96)",
      display: "flex",
      alignItems: "center",
      justifyContent: "center",
      padding: Math.round(size * 0.12),
      boxSizing: "border-box",
      boxShadow: "0 4px 14px rgba(0,0,0,0.45)",
      flexShrink: 0,
    }}
  >
    {src ? (
      <Img src={src} style={{ width: "100%", height: "100%", objectFit: "contain" }} />
    ) : (
      <span style={{ fontWeight: 800, fontSize: Math.round(size * 0.34), color: HOANG_PALETTE.bgDeep }}>
        {label.slice(0, 3).toUpperCase()}
      </span>
    )}
  </div>
);

const PlayerCutoutTile: React.FC<{
  player: PlayerEntry;
  playerUrls?: Record<string, string>;
  accent: string;
  height: number;
  headingFont: string;
  bodyFont: string;
  compact?: boolean;
}> = ({ player, playerUrls, accent, height, headingFont, bodyFont, compact = false }) => {
  const src = resolveHoangAsset(player.photo || player.name.toLowerCase().replace(/\s+/g, "_"), playerUrls);
  return (
    <div style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center", minWidth: 0 }}>
      <div
        style={{
          position: "relative",
          width: "100%",
          height,
          display: "flex",
          alignItems: "flex-end",
          justifyContent: "center",
          overflow: "hidden",
        }}
      >
        {/* Subtle bottom team-color studio back-glow (NO boxed border!) */}
        <div
          style={{
            position: "absolute",
            bottom: 0,
            left: "8%",
            right: "8%",
            height: "62%",
            backgroundImage: `linear-gradient(180deg, transparent 0%, ${accent}38 100%)`,
          }}
        />
        {src ? (
          <Img
            src={src}
            style={{
              position: "relative",
              height: "100%",
              width: "auto",
              maxWidth: "100%",
              objectFit: "contain",
              objectPosition: "bottom center",
              filter: "drop-shadow(0 8px 18px rgba(0,0,0,0.72))",
            }}
          />
        ) : null}
      </div>
      {/* Razor-thin TV broadcast name tape (zero rounded AI pill!) */}
      <div
        style={{
          width: "96%",
          backgroundColor: "rgba(6, 13, 26, 0.92)",
          borderTop: `3px solid ${accent}`,
          padding: compact ? "4px 4px 5px" : "6px 8px 7px",
          textAlign: "center",
        }}
      >
        <div
          style={{
            fontFamily: headingFont,
            fontSize: compact ? 24 : 30,
            fontWeight: 700,
            color: "#FFFFFF",
            lineHeight: 1.04,
            whiteSpace: "nowrap",
            overflow: "hidden",
            textOverflow: "ellipsis",
          }}
        >
          {player.name.toUpperCase()}
        </div>
        {player.stat ? (
          <div style={{ fontFamily: bodyFont, fontSize: compact ? 15 : 18, fontWeight: 700, color: accent, marginTop: 2 }}>
            {player.stat}
          </div>
        ) : null}
      </div>
    </div>
  );
};

/* 1. RAW ACTION — 100% unobstructed 1080p match footage */
export const HoangActionScene: React.FC<HoangStageProps> = ({ mediaSrc }) => {
  const frame = useCurrentFrame();
  const zoom = interpolate(frame, [0, 90], [1.0, 1.04], { extrapolateRight: "clamp" });
  return (
    <AbsoluteFill style={{ backgroundColor: HOANG_PALETTE.bgDeep, overflow: "hidden" }}>
      {mediaSrc ? (
        <OffthreadVideo src={mediaSrc} muted style={{ width: "100%", height: "100%", objectFit: "cover", transform: `scale(${zoom})`, filter: "contrast(1.06) saturate(1.06)" }} />
      ) : null}
      <PitchScrim />
    </AbsoluteFill>
  );
};

/* 2. HOOK — Giant Dual Star Cutouts emerging edge-to-edge over live pitch (ZERO floating box!) */
export const HoangHookScene: React.FC<HoangStageProps> = ({
  mediaSrc,
  data,
  headingFont,
  bodyFont,
  badgeUrls,
  playerUrls,
  homeTeam,
  awayTeam,
  homeBadge,
  awayBadge,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const slide = spring({ frame, fps, config: { damping: 16, stiffness: 160 } });
  const zoom = interpolate(frame, [0, 90], [1.04, 1.0], { extrapolateRight: "clamp" });

  const kicker = String(data.kicker || "PREMIER LEAGUE · 11 VS 11").toUpperCase();
  const headline = String(data.headline || `${homeTeam} VS ${awayTeam}`).toUpperCase();
  const subline = String(data.subline || "").toUpperCase();
  const leftStarSrc = resolveHoangAsset(data.home_star_photo || "van_de_ven", playerUrls);
  const rightStarSrc = resolveHoangAsset(data.away_star_photo || "evanilson", playerUrls);

  return (
    <AbsoluteFill style={{ backgroundColor: HOANG_PALETTE.bgDeep, overflow: "hidden" }}>
      {mediaSrc ? (
        <OffthreadVideo src={mediaSrc} muted style={{ width: "100%", height: "100%", objectFit: "cover", transform: `scale(${zoom})`, filter: "brightness(0.74) contrast(1.06)" }} />
      ) : null}
      <PitchScrim strong />

      {/* Giant Opposing Star Cutouts emerging from left & right edges */}
      <div style={{ position: "absolute", top: "24%", left: 0, right: 0, height: 470, display: "flex", justifyContent: "space-between", alignItems: "flex-end", padding: "0 18px" }}>
        {leftStarSrc ? (
          <Img
            src={leftStarSrc}
            style={{
              height: 440,
              width: "auto",
              objectFit: "contain",
              transform: `translateX(${interpolate(slide, [0, 1], [-80, 0])}px)`,
              filter: "drop-shadow(0 12px 26px rgba(0,0,0,0.8))",
            }}
          />
        ) : <div />}
        {rightStarSrc ? (
          <Img
            src={rightStarSrc}
            style={{
              height: 440,
              width: "auto",
              objectFit: "contain",
              transform: `translateX(${interpolate(slide, [0, 1], [80, 0])}px)`,
              filter: "drop-shadow(0 12px 26px rgba(0,0,0,0.8))",
            }}
          />
        ) : <div />}
      </div>

      {/* Edge-to-edge lower editorial matchup banner (ZERO floating rounded card!) */}
      <div
        style={{
          position: "absolute",
          top: "51%",
          left: 0,
          right: 0,
          backgroundImage: "linear-gradient(90deg, rgba(14,165,233,0.92) 0%, rgba(8,18,36,0.95) 26%, rgba(8,18,36,0.95) 74%, rgba(245,158,11,0.92) 100%)",
          borderTop: "3px solid rgba(255,255,255,0.22)",
          borderBottom: "3px solid rgba(255,255,255,0.22)",
          padding: "16px 40px",
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          textAlign: "center",
          gap: 8,
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 18 }}>
          <CrispCrest src={resolveHoangAsset(homeBadge, badgeUrls)} label={homeTeam} size={56} />
          <span style={{ fontFamily: bodyFont, fontSize: 21, fontWeight: 800, color: AWAY_TINT, letterSpacing: "0.1em" }}>
            {kicker}
          </span>
          <CrispCrest src={resolveHoangAsset(awayBadge, badgeUrls)} label={awayTeam} size={56} />
        </div>
        <div style={{ fontFamily: headingFont, fontSize: 64, fontWeight: 700, color: "#FFFFFF", lineHeight: 0.98 }}>
          {headline}
        </div>
        {subline ? (
          <div style={{ fontFamily: bodyFont, fontSize: 24, fontWeight: 800, color: "#E2E8F0" }}>
            {subline}
          </div>
        ) : null}
      </div>
    </AbsoluteFill>
  );
};

/* 3. DUEL — Full-Width 11v11 Real Player Cutout Lineup Showdown (1v1 Giant Face-Off OR Full 3v3/4v4 Formation Shelves!) */
export const HoangDuelScene: React.FC<HoangStageProps> = ({
  mediaSrc,
  data,
  headingFont,
  bodyFont,
  badgeUrls,
  playerUrls,
  homeTeam,
  awayTeam,
  homeBadge,
  awayBadge,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const zoom = interpolate(frame, [0, 90], [1.0, 1.03], { extrapolateRight: "clamp" });
  const winPop = spring({ frame: Math.max(0, frame - 8), fps, config: { damping: 14, stiffness: 190 } });

  const lineLabel = String(data.line_label || "TUYẾN ĐỐI ĐẦU").toUpperCase();
  const statCallout = String(data.stat_callout || "").toUpperCase();
  const winner = String(data.winner || "draw").toLowerCase();
  const hWin = winner === "home";
  const aWin = winner === "away";

  const homePlayers: PlayerEntry[] = Array.isArray(data.home_players) && data.home_players.length > 0
    ? (data.home_players as PlayerEntry[])
    : [{ name: String(data.home_player || homeTeam), photo: String(data.home_photo || ""), stat: String(data.home_role || "") }];
  const awayPlayers: PlayerEntry[] = Array.isArray(data.away_players) && data.away_players.length > 0
    ? (data.away_players as PlayerEntry[])
    : [{ name: String(data.away_player || awayTeam), photo: String(data.away_photo || ""), stat: String(data.away_role || "") }];

  const isSingleFaceOff = homePlayers.length === 1 && awayPlayers.length === 1;
  const badgeColor = hWin ? HOME_TINT : aWin ? AWAY_TINT : HOANG_PALETTE.drawSlate;
  const badgeText = hWin ? `+1 ${homeTeam}` : aWin ? `+1 ${awayTeam}` : "HÒA TUYẾN";

  const hScale = hWin ? interpolate(winPop, [0, 1], [1, 1.03]) : aWin ? interpolate(winPop, [0, 1], [1, 0.96]) : 1;
  const aScale = aWin ? interpolate(winPop, [0, 1], [1, 1.03]) : hWin ? interpolate(winPop, [0, 1], [1, 0.96]) : 1;
  const hFilter = aWin ? `grayscale(${interpolate(winPop, [0, 1], [0, 0.85])})` : "none";
  const aFilter = hWin ? `grayscale(${interpolate(winPop, [0, 1], [0, 0.85])})` : "none";
  const hOp = aWin ? interpolate(winPop, [0, 1], [1, 0.56]) : 1;
  const aOp = hWin ? interpolate(winPop, [0, 1], [1, 0.56]) : 1;

  return (
    <AbsoluteFill style={{ backgroundColor: HOANG_PALETTE.bgDeep, overflow: "hidden" }}>
      {mediaSrc ? (
        <OffthreadVideo src={mediaSrc} muted style={{ width: "100%", height: "100%", objectFit: "cover", transform: `scale(${zoom})`, filter: "brightness(0.68) contrast(1.06)" }} />
      ) : null}
      <PitchScrim strong />

      {/* Full-Width Edge-to-Edge Broadcast Header Band (top: 15.5%, ZERO floating rounded box!) */}
      <div
        style={{
          position: "absolute",
          top: "15.5%",
          left: 0,
          right: 0,
          backgroundColor: "rgba(6, 13, 26, 0.9)",
          borderLeft: `10px solid ${badgeColor}`,
          borderBottom: "2px solid rgba(255,255,255,0.16)",
          padding: "12px 38px",
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
        }}
      >
        <div style={{ display: "flex", flexDirection: "column", gap: 3 }}>
          <div style={{ display: "flex", alignItems: "baseline", gap: 14 }}>
            <span style={{ fontFamily: headingFont, fontSize: 44, fontWeight: 700, color: "#FFFFFF", lineHeight: 1.0 }}>
              {lineLabel}
            </span>
            <span style={{ fontFamily: headingFont, fontSize: 26, fontWeight: 700, color: badgeColor }}>
              {homePlayers.length} VS {awayPlayers.length}
            </span>
          </div>
          {statCallout ? (
            <span style={{ fontFamily: bodyFont, fontSize: 20, fontWeight: 800, color: "#CBD5E1", fontVariantNumeric: "tabular-nums" }}>
              {statCallout}
            </span>
          ) : null}
        </div>

        <div
          style={{
            transform: `skewX(-8deg) scale(${interpolate(winPop, [0, 1], [0.84, 1])})`,
            backgroundColor: badgeColor,
            padding: "8px 22px",
          }}
        >
          <span style={{ display: "inline-block", transform: "skewX(8deg)", fontFamily: headingFont, fontSize: 30, fontWeight: 700, color: HOANG_PALETTE.bgDeep }}>
            {badgeText}
          </span>
        </div>
      </div>

      {/* Player Cutout Arena (top: 24% -> 69%, HUGE crisp real player cutouts!) */}
      {isSingleFaceOff ? (
        <div
          style={{
            position: "absolute",
            top: "25%",
            left: 28,
            right: 28,
            height: 620,
            display: "flex",
            alignItems: "flex-end",
            justifyContent: "space-between",
            gap: 20,
          }}
        >
          <div style={{ flex: 1, opacity: hOp, filter: hFilter, transform: `scale(${hScale})` }}>
            <PlayerCutoutTile player={homePlayers[0]} playerUrls={playerUrls} accent={HOME_TINT} height={470} headingFont={headingFont} bodyFont={bodyFont} />
          </div>
          <div style={{ alignSelf: "center", fontFamily: headingFont, fontSize: 52, fontWeight: 700, color: "#FFFFFF", textShadow: "0 4px 16px rgba(0,0,0,0.9)" }}>
            VS
          </div>
          <div style={{ flex: 1, opacity: aOp, filter: aFilter, transform: `scale(${aScale})` }}>
            <PlayerCutoutTile player={awayPlayers[0]} playerUrls={playerUrls} accent={AWAY_TINT} height={470} headingFont={headingFont} bodyFont={bodyFont} />
          </div>
        </div>
      ) : (
        <div
          style={{
            position: "absolute",
            top: "23.5%",
            left: 20,
            right: 20,
            display: "flex",
            flexDirection: "column",
            gap: 18,
          }}
        >
          {/* UPPER FULL-LINEUP SHELF: HOME TEAM */}
          <div style={{ opacity: hOp, filter: hFilter, transform: `scale(${hScale})`, display: "flex", flexDirection: "column", gap: 6 }}>
            <div style={{ display: "flex", alignItems: "center", gap: 10, paddingLeft: 8 }}>
              <CrispCrest src={resolveHoangAsset(homeBadge, badgeUrls)} label={homeTeam} size={38} />
              <span style={{ fontFamily: headingFont, fontSize: 28, fontWeight: 700, color: HOME_TINT, letterSpacing: "0.06em", textShadow: "0 2px 10px rgba(0,0,0,0.9)" }}>
                {homeTeam}
              </span>
            </div>
            <div style={{ display: "flex", gap: homePlayers.length >= 4 ? 8 : 14, alignItems: "flex-end" }}>
              {homePlayers.map((p) => (
                <PlayerCutoutTile
                  key={p.name}
                  player={p}
                  playerUrls={playerUrls}
                  accent={HOME_TINT}
                  height={homePlayers.length >= 4 ? 255 : 295}
                  headingFont={headingFont}
                  bodyFont={bodyFont}
                  compact={homePlayers.length >= 4}
                />
              ))}
            </div>
          </div>

          {/* LOWER FULL-LINEUP SHELF: AWAY TEAM */}
          <div style={{ opacity: aOp, filter: aFilter, transform: `scale(${aScale})`, display: "flex", flexDirection: "column", gap: 6 }}>
            <div style={{ display: "flex", alignItems: "center", gap: 10, paddingLeft: 8 }}>
              <CrispCrest src={resolveHoangAsset(awayBadge, badgeUrls)} label={awayTeam} size={38} />
              <span style={{ fontFamily: headingFont, fontSize: 28, fontWeight: 700, color: AWAY_TINT, letterSpacing: "0.06em", textShadow: "0 2px 10px rgba(0,0,0,0.9)" }}>
                {awayTeam}
              </span>
            </div>
            <div style={{ display: "flex", gap: awayPlayers.length >= 4 ? 8 : 14, alignItems: "flex-end" }}>
              {awayPlayers.map((p) => (
                <PlayerCutoutTile
                  key={p.name}
                  player={p}
                  playerUrls={playerUrls}
                  accent={AWAY_TINT}
                  height={awayPlayers.length >= 4 ? 255 : 295}
                  headingFont={headingFont}
                  bodyFont={bodyFont}
                  compact={awayPlayers.length >= 4}
                />
              ))}
            </div>
          </div>
        </div>
      )}
    </AbsoluteFill>
  );
};
