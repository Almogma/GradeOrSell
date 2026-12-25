import { useFormatter } from "next-intl";

/** Bytes as people say them, such as 12.3 MB. */
export function useSize() {
  const format = useFormatter();
  return (bytes: number) => {
    const isLarge = bytes >= 1_000_000_000;
    return format.number(bytes / (isLarge ? 1_000_000_000 : 1_000_000), {
      style: "unit",
      unit: isLarge ? "gigabyte" : "megabyte",
      maximumFractionDigits: 1,
    });
  };
}
