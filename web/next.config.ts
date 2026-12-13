import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  /* config options here */
  experimental: { proxyTimeout: 300_000 },
  cacheComponents: true,
  partialPrefetching: true,
  async headers() {
    // Recorded demo data only changes on redeploy; let browsers and the proxy reuse it.
    return [{ source: "/demo/:path*", headers: [{ key: "Cache-Control", value: "public, max-age=300, stale-while-revalidate=86400" }] }];
  },
  async rewrites() {
    const backend = (process.env.TWINRUN_API_URL || "http://127.0.0.1:8000").replace(/\/$/, "");
    return [{ source: "/api/:path*", destination: `${backend}/api/:path*` }];
  },
};

export default nextConfig;
