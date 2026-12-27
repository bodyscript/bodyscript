/** The logo on its cream tile, as on the app's sign-in screen, with the product name beside it. */
export function Logo({ compact = false }: { compact?: boolean }) {
  return (
    <div className="flex items-center gap-3">
      {/* eslint-disable-next-line @next/next/no-img-element -- a small static SVG gains nothing from next/image */}
      <img src="/logo.svg" alt="" width={36} height={36} className="size-9" />
      {compact ? null : (
        <span className="leading-tight max-sm:sr-only">
          <span className="block text-[15px] font-semibold text-white">BodyScript</span>
          <span className="block text-xs text-secondary/70">Admin</span>
        </span>
      )}
    </div>
  );
}
