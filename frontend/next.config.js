/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  experimental: {
    // Next's dev rewrite proxy defaults to a 30s timeout. Local CPU LLM
    // answers + first Whisper/NLLB loads can take longer, so allow 5 minutes
    // while still keeping streaming-free request/response simple.
    proxyTimeout: 300000,
  },
async headers() {
    return [
      {
        source: '/(.*)',
        headers: [
          { key: 'X-Content-Type-Options', value: 'nosniff' },
          { key: 'X-Frame-Options', value: 'DENY' },
          { key: 'Referrer-Policy', value: 'no-referrer' },
          { key: 'Permissions-Policy', value: 'microphone=(self), camera=(self), geolocation=(), payment=()' },
          { key: 'Strict-Transport-Security', value: 'max-age=31536000; includeSubDomains' },
        ],
      },
    ];
  },
  async rewrites() {
    // Server-side proxy target. Same-origin /api/v1 calls from phones/tunnels are
    // forwarded here by the Next server on this machine, so the backend itself can
    // stay bound to 127.0.0.1 without CORS or phone-reachability problems.
    const backend = process.env.BACKEND_INTERNAL_URL
      || process.env.NEXT_PUBLIC_API_URL
      || 'http://127.0.0.1:8000';
    return [
      {
        source: '/api/:path*',
        destination: `${backend.replace(/\/$/, '')}/api/:path*`,
      },
    ];
  },
};
module.exports = nextConfig;
