import "./ArcanaPixelFace.css";

type Mood = "idle" | "listening" | "thinking" | "speaking";

export function ArcanaPixelFace({ mood = "idle", size = 72 }: { mood?: Mood; size?: number }) {
  return (
    <svg className={`arcana-pixel-face mood-${mood}`} width={size} height={size} viewBox="0 0 48 48"
      role="img" aria-label={`Arcana ${mood}`} shapeRendering="crispEdges">
      <g className="pixel-antenna" fill="currentColor">
        <rect x="22" y="1" width="4" height="4"/><rect x="19" y="5" width="10" height="3"/>
        <rect x="21" y="8" width="6" height="3"/><rect x="22" y="0" width="4" height="2"/>
      </g>
      <g className="pixel-aura" fill="currentColor">
        <rect x="11" y="9" width="26" height="3"/><rect x="7" y="12" width="34" height="24"/>
        <rect x="11" y="36" width="26" height="3"/><rect x="15" y="39" width="18" height="3"/>
        <rect x="4" y="18" width="3" height="12"/><rect x="41" y="18" width="3" height="12"/>
      </g>
      <g className="pixel-shell" fill="#07121b">
        <rect x="11" y="14" width="26" height="20"/><rect x="14" y="11" width="20" height="3"/><rect x="14" y="34" width="20" height="3"/>
      </g>
      <g className="pixel-highlight" fill="currentColor">
        <rect x="13" y="13" width="5" height="2"/><rect x="30" y="13" width="5" height="2"/>
        <rect x="9" y="19" width="2" height="8"/><rect x="37" y="19" width="2" height="8"/>
        <rect x="14" y="36" width="4" height="2"/><rect x="30" y="36" width="4" height="2"/>
      </g>
      <g className="pixel-eyes" fill="currentColor">
        <rect x="15" y="20" width="6" height="6"/><rect x="27" y="20" width="6" height="6"/>
        <rect x="17" y="21" width="2" height="2" fill="#e8fbff"/><rect x="29" y="21" width="2" height="2" fill="#e8fbff"/>
      </g>
      <g className="pixel-mouth" fill="currentColor">
        <g className="mouth-frame mouth-closed"><rect x="19" y="29" width="10" height="2"/></g>
        <g className="mouth-frame mouth-open-small"><rect x="19" y="28" width="10" height="4"/><rect x="21" y="29" width="6" height="2" fill="#07121b"/></g>
        <g className="mouth-frame mouth-open-wide"><rect x="18" y="27" width="12" height="6"/><rect x="20" y="28" width="8" height="3" fill="#07121b"/><rect x="21" y="31" width="6" height="1" fill="#e8fbff"/></g>
        <g className="mouth-frame mouth-smile"><rect x="18" y="28" width="3" height="2"/><rect x="21" y="30" width="6" height="2"/><rect x="27" y="28" width="3" height="2"/></g>
      </g>
      <g className="pixel-cheeks" fill="currentColor"><rect x="12" y="28" width="2" height="2"/><rect x="34" y="28" width="2" height="2"/></g>
      <g className="pixel-base" fill="currentColor"><rect x="16" y="42" width="16" height="2"/><rect x="19" y="44" width="10" height="2"/></g>
      {mood === "listening" && <g className="pixel-listening" fill="currentColor">
        <rect x="1" y="20" width="2" height="8"/><rect x="45" y="20" width="2" height="8"/>
        <rect x="3" y="16" width="2" height="3"/><rect x="43" y="16" width="2" height="3"/>
        <rect x="3" y="29" width="2" height="3"/><rect x="43" y="29" width="2" height="3"/>
      </g>}
    </svg>
  );
}
