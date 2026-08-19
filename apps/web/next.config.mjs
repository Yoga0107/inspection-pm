/** @type {import('next').NextConfig} */
const nextConfig = {
  async rewrites() {
    // Proxy /api/v1/* dari Next.js ke FastAPI, supaya browser hanya bicara ke satu origin
    // (menghindari isu CORS/cookie cross-site) sesuai PRD §7 pola integrasi.
    const apiBaseUrl = process.env.API_BASE_URL || "http://localhost:8000";
    return [
      {
        source: "/api/v1/:path*",
        destination: `${apiBaseUrl}/api/v1/:path*`,
      },
    ];
  },
};

export default nextConfig;
