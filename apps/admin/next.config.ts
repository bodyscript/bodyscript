import path from "node:path";
import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // A self-contained server for the production image (infra/docker/admin.Dockerfile); traced from the
  // repository root so the workspace packages come along.
  output: "standalone",
  outputFileTracingRoot: path.join(import.meta.dirname, "../.."),
  cacheComponents: true,
  partialPrefetching: true,
  images: {
    // Exercise pictures come from the open free-exercise-db repository the catalog was seeded from.
    remotePatterns: [new URL("https://raw.githubusercontent.com/yuhonas/free-exercise-db/main/exercises/**")],
  },
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
