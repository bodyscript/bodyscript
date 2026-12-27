import Svg, { Circle, Line, Path, Rect } from "react-native-svg";

import { colors } from "@bodyscript/brand";

const FRAME = [
  "M232 352 V292 Q232 232 292 232 H352",
  "M672 232 H732 Q792 232 792 292 V352",
  "M792 672 V732 Q792 792 732 792 H672",
  "M352 792 H292 Q232 792 232 732 V672",
];

/** The logo on a cream tile for dark backgrounds, or on a forest tile (`dark`) for light ones. */
export function LogoBadge({ size, tone = "light" }: { size: number; tone?: "light" | "dark" }) {
  const [tile, figure, scan] =
    tone === "light" ? [colors.cream, colors.forest, colors.green] : [colors.forest, colors.cream, colors.lime];
  return (
    <Svg width={size} height={size} viewBox="112 112 800 800" accessibilityElementsHidden importantForAccessibility="no">
      <Rect x={112} y={112} width={800} height={800} rx={208} fill={tile} />
      {FRAME.map((corner) => (
        <Path key={corner} d={corner} fill="none" stroke={figure} strokeWidth={48} strokeLinecap="round" />
      ))}
      <Circle cx={512} cy={370} r={58} fill={figure} />
      <Path
        d="M424 694 V572 A88 88 0 0 1 600 572 V694"
        fill="none"
        stroke={figure}
        strokeWidth={62}
        strokeLinecap="round"
      />
      {/* the scan line, cut out of the figure by a thin band of the background */}
      <Line x1={352} y1={590} x2={672} y2={590} stroke={tile} strokeWidth={46} strokeLinecap="round" />
      <Line x1={352} y1={590} x2={672} y2={590} stroke={scan} strokeWidth={22} strokeLinecap="round" />
    </Svg>
  );
}
