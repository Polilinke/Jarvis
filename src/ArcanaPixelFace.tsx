import "./ArcanaPixelFace.css";

type Mood = "idle" | "listening" | "thinking" | "speaking";

export function ArcanaPixelFace({ mood = "idle", size = 72 }: { mood?: Mood; size?: number }) {
  const mouth = mood === "speaking"
    ? <><rect x="10" y="20" width="2" height="2"/><rect x="12" y="22" width="4" height="2"/><rect x="16" y="20" width="2" height="2"/></>
    : mood === "thinking"
      ? <><rect x="11" y="21" width="6" height="2"/></>
      : mood === "listening"
        ? <><rect x="10" y="20" width="2" height="2"/><rect x="12" y="22" width="4" height="2"/><rect x="16" y="20" width="2" height="2"/></>
        : <><rect x="11" y="21" width="6" height="2"/></>;

  return (
    <svg
      className={`arcana-pixel-face mood-${mood}`}
      width={size}
      height={size}
      viewBox="0 0 28 28"
      role="img"
      aria-label={`Arcana ${mood}`}
      shapeRendering="crispEdges"
    >
      <g className="face-glow" fill="currentColor">
        <rect x="5" y="4" width="18" height="2"/>
        <rect x="3" y="6" width="22" height="16"/>
        <rect x="5" y="22" width="18" height="2"/>
      </g>
      <g className="face-screen" fill="#07121b">
        <rect x="7" y="8" width="14" height="12"/>
      </g>
      <g className="face-eyes" fill="currentColor">
        {mood === "thinking"
          ? <><rect x="9" y="12" width="4" height="2"/><rect x="16" y="10" width="4" height="2"/></>
          : <><rect x="9" y="11" width="4" height={mood === "speaking" ? 5 : 4}/><rect x="16" y="11" width="4" height={mood === "speaking" ? 5 : 4}/></>}
      </g>
      <g className="face-mouth" fill="currentColor">{mouth}</g>
      {mood === "listening" && <g className="listening-pixels" fill="currentColor"><rect x="1" y="12" width="1" height="4"/><rect x="26" y="12" width="1" height="4"/></g>}
    </svg>
  );
}
