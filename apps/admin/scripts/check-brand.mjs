// Tailwind 4 reads its theme from CSS, so globals.css repeats the brand colours.
// This keeps that copy honest: it fails when a portal colour drifts from @bodyscript/brand.
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";

const { colors } = createRequire(import.meta.url)("@bodyscript/brand");
const css = readFileSync(new URL("../src/app/globals.css", import.meta.url), "utf8");
const root = css.match(/:root\s*{([^}]*)}/)?.[1] ?? "";
const value = (name) => root.match(new RegExp(`--${name}:\\s*(#[0-9a-fA-F]{6})`))?.[1]?.toUpperCase();

const expected = {
  background: colors.cream,
  foreground: colors.ink,
  primary: colors.green,
  secondary: colors.sage,
  "muted-foreground": colors.muted,
  destructive: colors.danger,
  border: colors.line,
  sidebar: colors.forest,
  "sidebar-primary": colors.lime,
  forest: colors.forest,
  lime: colors.lime,
  warning: colors.warning,
  "warning-soft": colors.warningSoft,
  "danger-soft": colors.dangerSoft,
};

const wrong = Object.entries(expected).filter(([name, hex]) => value(name) !== hex.toUpperCase());
for (const [name, hex] of wrong) console.error(`--${name} is ${value(name) ?? "missing"}, the brand says ${hex}`);
if (wrong.length > 0) process.exit(1);
console.log(`globals.css matches @bodyscript/brand (${Object.keys(expected).length} colours).`);
