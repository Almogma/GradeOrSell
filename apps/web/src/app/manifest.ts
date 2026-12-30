import type { MetadataRoute } from "next";

/** Lets a phone put the application on its home screen. */
export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "GradeOrSell",
    short_name: "GradeOrSell",
    start_url: "/",
    display: "standalone",
    background_color: "#0b0f17",
    theme_color: "#0b0f17",
    icons: [
      { src: "/icons/192-v2.png", sizes: "192x192", type: "image/png" },
      { src: "/icons/512-v2.png", sizes: "512x512", type: "image/png" },
      { src: "/icons/maskable-v2.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
    ],
  };
}
