import "./ArcanaPixelFace.css";

type Mood = "idle" | "listening" | "thinking" | "speaking";

export function ArcanaPixelFace({ mood = "idle", size = 72 }: { mood?: Mood; size?: number }) {
  const eyeHeight = mood === "speaking" ? 5 : 4;
  const mouth = mood === "speaking"
    ? <><rect x="11" y="22" width="6" height="2"/><rect x="12" y="24" width="4" height="2"/></>
    : mood === "listening"
      ? <><rect x="11" y="22" width="2" height="2"/><rect x="13" y="24" width="3" height="2"/><rect x="16" y="22" width="2" height="2"/></>
      : mood === "thinking"
        ? <><rect x="11" y="23" width="6" height="2"/></>
        : <><rect x="11" y="23" width="6" height="2"/></>;

  return (
    <svg
      className={`arcana-pixel-face mood-${mood}`}
      width={size}
      height={size}
      viewBox="0 0 30 30"
      role="img"
      aria-label={`Arcana ${mood}`}
      shapeRendering="crispEdges"
    >
      <g className="face-antenna" fill="currentColor">
        <rect x="14" y="1" width="2" height="3"/>
        <rect x="13" y="4" width="4" height="2"/>
        <rect x="14" y="0" width="2" height="1"/>
      </g>
      <g className="face-glow" fill="currentColor">
        <rect x="6" y="5" width="18" height="2"/>
        <rect x="4" y="7" width="22" height="16"/>
        <rect x="6" y="23" width="18" height="2"/>
        <rect x="8" y="25" width="14" height="2"/>
        <rect x="2" y="12" width="2" height="7"/>
        <rect x="26" y="12" width="2" height="7"/>
      </g>
      <g className="face-screen" fill="#07121b">
        <rect x="7" y="9" width="16" height="12"/>
      </g>
      <g className="face-eyes" fill="currentColor">
        {mood === "thinking"
          ? <><rect x="9" y="13" width="4" height="2"/><rect x="17" y="11" width="4" height="2"/></>
          : <><rect x="9" y="12" width="4" height={eyeHeight}/><rect x="17" y="12" width="4" height={eyeHeight}/></>}
      </g>
      <g className="face-mouth" fill="currentColor">{mouth}</g>
      <g className="face-status" fill="currentColor">
        <rect x="9" y="27" width="2" height="1"/>
        <rect x="19" y="27" width="2" height="1"/>
      </g>
      {mood === "listening" && <g className="listening-pixels" fill="currentColor"><rect x="0" y="13" width="1" height="4"/><rect x="29" y="13" width="1" height="4"/><rect x="1" y="11" width="1" height="2"/><rect x="28" y="11" width="1" height="2"/></g>}
    </svg>
  );
}
