import React, { useMemo } from "react";
import { AbsoluteFill, Sequence, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import type { AutoVideoProps, TimelineSubtitleTrack, WordTimingEntry } from "../../types";
import { HoangActionScene, HoangDuelScene, HoangHookScene } from "./HoangDuelStage";
import { HoangVerdictStage, type LineVerdictItem } from "./HoangVerdictStage";
import { HOANG_PALETTE, buildHoangFontCss } from "./themes";

const LINE_KEYS = ["gk", "def", "mid", "fwd"] as const;

export const HoangMain: React.FC<AutoVideoProps> = ({
  timeline,
  brandDna,
  sceneCards,
  fontUrls,
  badgeUrls,
  playerUrls,
  alignmentWords,
  coverData,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const currentSec = frame / Math.max(1, fps);

  const fontCss = buildHoangFontCss(fontUrls);
  const headingFont = `"${brandDna.typography?.heading_font || "Oswald"}", "Oswald", "Be Vietnam Pro", sans-serif`;
  const bodyFont = `"${brandDna.typography?.body_font || "Be Vietnam Pro"}", "Be Vietnam Pro", sans-serif`;

  const homeTeam = String(coverData?.home_team || "CHỦ NHÀ").toUpperCase();
  const awayTeam = String(coverData?.away_team || "ĐỘI KHÁCH").toUpperCase();
  const homeBadge = coverData?.home_badge;
  const awayBadge = coverData?.away_badge;

  // Collect complete 4-line summary for the unique End Screen Ledger + live top-right tracker
  const { homePts, awayPts, lineStates, allLineVerdicts } = useMemo(() => {
    let h = 0;
    let a = 0;
    const states: Record<string, string> = {};
    const verdicts: LineVerdictItem[] = [];
    for (const sc of timeline.scenes) {
      const dd = (sceneCards[sc.scene_id]?.display_data || {}) as Record<string, unknown>;
      if (String(dd.card_type || "") !== "hoang_duel") continue;
      const lk = String(dd.line_key || "").toLowerCase();
      const w = String(dd.winner || "draw").toLowerCase() as "home" | "away" | "draw";
      const lbl = String(dd.line_label || lk).toUpperCase();
      const mvp = w === "home" ? String(dd.home_player || "") : w === "away" ? String(dd.away_player || "") : "";
      if (lk) verdicts.push({ key: lk, label: lbl, winner: w, mvp });

      if (frame >= sc.start_frame + 6) {
        if (lk) states[lk] = w;
        if (w === "home") h += 1;
        else if (w === "away") a += 1;
      }
    }
    return { homePts: h, awayPts: a, lineStates: states, allLineVerdicts: verdicts };
  }, [timeline.scenes, sceneCards, frame]);

  // Active borderless centered subtitle (4-6 words/beat, bottom: 345px safe zone)
  const activeSub: TimelineSubtitleTrack | undefined = useMemo(
    () =>
      timeline.subtitles.find((s) => frame >= s.start_frame && frame < s.end_frame) ||
      timeline.subtitles.find((s) => frame >= s.start_frame - 1 && frame <= s.end_frame + 4),
    [timeline.subtitles, frame]
  );

  const subWords = useMemo(() => {
    if (!activeSub) return [] as Array<{ text: string; active: boolean }>;
    const rawWords = activeSub.text.trim().split(/\s+/).filter(Boolean);
    const segStartSec = activeSub.start_frame / Math.max(1, fps);
    const segEndSec = activeSub.end_frame / Math.max(1, fps);

    const matched: WordTimingEntry[] = (alignmentWords || []).filter(
      (w) => w.end >= segStartSec - 0.04 && w.start <= segEndSec + 0.04
    );

    return rawWords.map((w, idx) => {
      const wt = matched[idx];
      if (wt) {
        return { text: w, active: currentSec >= wt.start - 0.03 && currentSec <= wt.end + 0.04 };
      }
      const prog = (frame - activeSub.start_frame) / Math.max(1, activeSub.end_frame - activeSub.start_frame);
      const activeIdx = Math.min(rawWords.length - 1, Math.max(0, Math.floor(prog * rawWords.length)));
      return { text: w, active: idx === activeIdx };
    });
  }, [activeSub, alignmentWords, currentSec, frame, fps]);

  const subOp = activeSub
    ? interpolate(frame, [activeSub.start_frame, activeSub.start_frame + 3], [0.55, 1], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
      })
    : 0;

  return (
    <AbsoluteFill style={{ backgroundColor: HOANG_PALETTE.bgDeep, overflow: "hidden" }}>
      {fontCss ? <style>{fontCss}</style> : null}

      {timeline.scenes.map((sc) => {
        const card = sceneCards[sc.scene_id] || { scene_id: sc.scene_id, asset_type: "footage", headline: "", body_hint: "" };
        const dd = (card.display_data || {}) as Record<string, unknown>;
        const cType = String(dd.card_type || (card.is_verdict ? "hoang_verdict" : card.visual_mode === "center_data" ? "hoang_duel" : "raw_action"));

        return (
          <Sequence key={sc.scene_id} from={sc.start_frame} durationInFrames={sc.duration_frames}>
            {cType === "hoang_hook" ? (
              <HoangHookScene mediaSrc={card.media_src} data={dd} headingFont={headingFont} bodyFont={bodyFont} badgeUrls={badgeUrls} playerUrls={playerUrls} homeTeam={homeTeam} awayTeam={awayTeam} homeBadge={homeBadge} awayBadge={awayBadge} />
            ) : cType === "hoang_duel" ? (
              <HoangDuelScene mediaSrc={card.media_src} data={dd} headingFont={headingFont} bodyFont={bodyFont} badgeUrls={badgeUrls} playerUrls={playerUrls} homeTeam={homeTeam} awayTeam={awayTeam} homeBadge={homeBadge} awayBadge={awayBadge} />
            ) : cType === "hoang_verdict" ? (
              <HoangVerdictStage mediaSrc={card.media_src} data={dd} lines={allLineVerdicts} headingFont={headingFont} bodyFont={bodyFont} badgeUrls={badgeUrls} playerUrls={playerUrls} homeTeam={homeTeam} awayTeam={awayTeam} homeBadge={homeBadge} awayBadge={awayBadge} />
            ) : (
              <HoangActionScene mediaSrc={card.media_src} data={dd} headingFont={headingFont} bodyFont={bodyFont} badgeUrls={badgeUrls} playerUrls={playerUrls} homeTeam={homeTeam} awayTeam={awayTeam} homeBadge={homeBadge} awayBadge={awayBadge} />
            )}
          </Sequence>
        );
      })}

      {/* Minimalist Unboxed Top Watermark + Bare 4-Line Score Bars (top: 184px, ZERO boxed pill!) */}
      <div
        style={{
          position: "absolute",
          top: 184,
          left: 44,
          right: 44,
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          zIndex: 30,
        }}
      >
        <div style={{ display: "inline-flex", alignItems: "center", gap: 10 }}>
          <div style={{ width: 6, height: 28, backgroundColor: HOANG_PALETTE.cobalt }} />
          <span style={{ fontFamily: headingFont, fontSize: 30, fontWeight: 700, letterSpacing: "0.12em", color: "#FFFFFF", textShadow: "0 2px 12px rgba(0,0,0,0.95)" }}>
            HOANG
          </span>
        </div>

        <div style={{ display: "inline-flex", alignItems: "center", gap: 12 }}>
          <span style={{ fontFamily: headingFont, fontSize: 28, fontWeight: 700, color: "#FFFFFF", textShadow: "0 2px 10px rgba(0,0,0,0.95)", fontVariantNumeric: "tabular-nums" }}>
            {homePts} — {awayPts}
          </span>
          <div style={{ display: "flex", gap: 5 }}>
            {LINE_KEYS.map((lk) => {
              const st = lineStates[lk];
              const col =
                st === "home"
                  ? HOANG_PALETTE.cobalt
                  : st === "away"
                  ? HOANG_PALETTE.amber
                  : st === "draw"
                  ? HOANG_PALETTE.drawSlate
                  : "rgba(255,255,255,0.28)";
              return <div key={lk} style={{ width: 20, height: 8, backgroundColor: col, boxShadow: "0 2px 6px rgba(0,0,0,0.7)" }} />;
            })}
          </div>
        </div>
      </div>

      {/* Borderless Centered Subtitles (bottom: 345px, NO background box) */}
      {activeSub ? (
        <div
          style={{
            position: "absolute",
            bottom: 345,
            left: 56,
            right: 56,
            textAlign: "center",
            opacity: subOp,
            zIndex: 40,
            display: "flex",
            flexWrap: "wrap",
            justifyContent: "center",
            gap: "0 12px",
          }}
        >
          {subWords.map((sw, idx) => (
            <span
              key={`${activeSub.start_frame}-${idx}`}
              style={{
                fontFamily: bodyFont,
                fontSize: 50,
                fontWeight: 800,
                lineHeight: 1.24,
                color: sw.active ? HOANG_PALETTE.amber : "#FFFFFF",
                WebkitTextStroke: "2.8px #080E1A",
                paintOrder: "stroke fill",
                textShadow: "0 4px 14px rgba(0,0,0,0.92)",
              }}
            >
              {sw.text}
            </span>
          ))}
        </div>
      ) : null}
    </AbsoluteFill>
  );
};
