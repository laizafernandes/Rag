import withSerwistInit from "@serwist/next";
import crypto from "node:crypto";

const buildRevision = crypto.randomUUID();

const withSerwist = withSerwistInit({
  swSrc: "src/app/sw.ts",
  swDest: "public/sw.js",
  disable: process.env.NODE_ENV === "development",
  cacheOnNavigation: false,
  reloadOnOnline: false,
  exclude: [
    ({ asset }) => asset.name.startsWith("splash/") || asset.name.includes("splash"),
  ],
  manifestTransforms: [
    async (manifestEntries) => {
      const manifest = manifestEntries.filter(
        (entry) => !entry.url.includes("/splash/") && !entry.url.startsWith("splash/")
      );
      return { manifest, warnings: [] };
    },
  ],
  additionalPrecacheEntries: [
    { url: "/offline", revision: buildRevision },
  ],
});

/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
};

export default withSerwist(nextConfig);
