import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  devIndicators: false, // hide the "N" badge shown in dev mode
  cacheComponents: true,
  partialPrefetching: true,
  turbopack: {
    root: __dirname, // the repo root has its own (empty) package-lock.json
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
