const backend = process.env.EVO_API_ORIGIN || "http://127.0.0.1:8000";

export default {
  async rewrites() {
    return [
      { source: "/api/:path*", destination: backend + "/api/:path*" },
      { source: "/.well-known/agent-card.json", destination: backend + "/.well-known/agent-card.json" }
    ];
  },
  experimental: { proxyTimeout: 600000 }
};
