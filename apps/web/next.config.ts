import type { NextConfig } from "next";
import createNextIntlPlugin from "next-intl/plugin";

const nextConfig: NextConfig = {
  output: "standalone",
  poweredByHeader: false,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
  async headers() {
    return [
      {
        // The text reader runs WebAssembly. Only its own worker may, not the pages.
        source: "/ocr/:file*",
        headers: [
          {
            key: "Content-Security-Policy",
            value:
              "default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; connect-src 'self' data:",
          },
          { key: "Cache-Control", value: "public, max-age=604800" },
        ],
      },
    ];
  },
  // On a server, the reverse proxy sends /api to the API. This does the same for `next dev`, and
  // for one computer without a proxy: see scripts/local/web.py.
  async rewrites() {
    if (process.env.NODE_ENV !== "development" && process.env.FORWARD_API !== "true") return [];
    const api = process.env.API_INTERNAL_URL ?? "http://localhost:8000";
    return [{ source: "/api/:path*", destination: `${api}/api/:path*` }];
  },
};

export default createNextIntlPlugin("./src/i18n/request.ts")(nextConfig);
