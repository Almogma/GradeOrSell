import type { MetadataRoute } from "next";

/** Lets a phone put the application on its home screen. */
export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "GradeOrSell",
    short_name: "GradeOrSell",
    start_url: "/",
    display: "standalone",
    background_color: "#0c0f15",
    theme_color: "#0c0f15",
    icons: [
      { src: "/icons/192.png", sizes: "192x192", type: "image/png" },
      { src: "/icons/512.png", sizes: "512x512", type: "image/png" },
      { src: "/icons/maskable.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
    ],
  };
}
