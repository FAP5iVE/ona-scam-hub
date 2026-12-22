import path from "node:path";
import type { NextConfig } from "next";

const config: NextConfig = {
  // Public copy is shared by the two applications at the repository root.
  turbopack: { root: path.resolve(process.cwd(), "..") },
  devIndicators: false,
  poweredByHeader: false,
};
export default config;
