import type { NextConfig } from "next";

const config: NextConfig = {
  poweredByHeader: false,
  /** Other websites cannot show our pages in a frame, and links to them carry no page address.
   *  The Content Security Policy is different for every page view, so proxy.ts adds it. */
  async headers() {
    return [{
      source: "/:path*",
      headers: [
        { key: "X-Content-Type-Options", value: "nosniff" },
        { key: "X-Frame-Options", value: "DENY" },
        { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
        { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
        // Browsers use this only on https, so it does not matter on a laptop.
        { key: "Strict-Transport-Security", value: "max-age=31536000; includeSubDomains" },
      ],
    }];
  },
};

export default config;
