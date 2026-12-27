/**
 * BodyScript design tokens: defined once, used by the mobile app (NativeWind) and the admin portal (Tailwind).
 * CommonJS so Tailwind configs can require it directly.
 */
const colors = {
  forest: "#243D30", // text, dark surfaces
  green: "#527D44", // primary actions
  lime: "#B8D77A", // highlights, progress
  sage: "#E3E9D7", // cards, muted surfaces
  cream: "#F5F5EB", // app background
  // supporting colours, tuned to sit with the brand
  ink: "#1A2B22",
  muted: "#5E6E63",
  line: "#D3DCC6",
  white: "#FFFFFF",
  danger: "#B3452F",
  dangerSoft: "#F6E1DB",
  warning: "#B7791F",
  warningSoft: "#F8ECD4",
};

const radius = { sm: 8, md: 12, lg: 16, xl: 24, full: 9999 };

const font = {
  regular: "Inter_400Regular",
  medium: "Inter_500Medium",
  semibold: "Inter_600SemiBold",
  bold: "Inter_700Bold",
};

/** Shared Tailwind theme extension (NativeWind on mobile, Tailwind on the web). */
const tailwind = {
  colors,
  borderRadius: Object.fromEntries(Object.entries(radius).map(([k, v]) => [k, `${v}px`])),
  // one family per weight: React Native can't pick a weight inside a custom font family
  fontFamily: {
    inter: [font.regular],
    "inter-medium": [font.medium],
    "inter-semibold": [font.semibold],
    "inter-bold": [font.bold],
  },
};

module.exports = { colors, radius, font, tailwind };
