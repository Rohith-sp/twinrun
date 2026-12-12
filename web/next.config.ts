import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  /* config options here */
  experimental: { proxyTimeout: 300_000 },
  cacheComponents: true,
  partialPrefetching: true,
  async rewrites() {
    const backend = (process.env.TWINRUN_API_URL || "http://127.0.0.1:8000").replace(/\/$/, "");
    return [{ source: "/api/:path*", destination: `${backend}/api/:path*` }];
  },
};

export default nextConfig;
