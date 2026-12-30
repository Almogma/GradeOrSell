import {
  Activity,
  ArrowDownToLine,
  BadgeDollarSign,
  ChartCandlestick,
  Eye,
  GalleryVerticalEnd,
  LayoutDashboard,
  ListChecks,
  MessagesSquare,
  PackageCheck,
  Receipt,
  ScanLine,
  Settings,
  ShoppingCart,
  Sunrise,
  Tag,
  Telescope,
  TrendingUp,
  type LucideIcon,
} from "lucide-react";

export type Place = {
  href: string;
  /** Its name, in `nav` of the messages. */
  label:
    | "overview"
    | "dailySummary"
    | "cards"
    | "sold"
    | "worthGrading"
    | "worthSelling"
    | "worthBuying"
    | "marketIntelligence"
    | "advice"
    | "gradedPrices"
    | "submissions"
    | "purchasePrices"
    | "scan"
    | "import"
    | "watchlist"
    | "assistant"
    | "settings"
    | "system";
  icon: LucideIcon;
  /** Pages that are part of this one, although their address starts differently. */
  also?: readonly string[];
};

export const groups = [
  {
    label: "groupPortfolio",
    places: [
      { href: "/", label: "overview", icon: LayoutDashboard },
      { href: "/daily-summary", label: "dailySummary", icon: Sunrise },
      { href: "/cards", label: "cards", icon: GalleryVerticalEnd, also: ["/games"] },
      { href: "/sold", label: "sold", icon: BadgeDollarSign },
    ],
  },
  {
    label: "groupIntelligence",
    places: [
      { href: "/worth-grading", label: "worthGrading", icon: TrendingUp },
      { href: "/worth-selling", label: "worthSelling", icon: Tag },
      { href: "/worth-buying", label: "worthBuying", icon: ShoppingCart },
      { href: "/market-intelligence", label: "marketIntelligence", icon: Telescope },
      { href: "/watchlist", label: "watchlist", icon: Eye },
      { href: "/opportunities", label: "advice", icon: ListChecks },
      {
        href: "/graded-prices",
        label: "gradedPrices",
        icon: ChartCandlestick,
        also: ["/graded-sales"],
      },
    ],
  },
  {
    label: "groupWorkflow",
    places: [
      { href: "/submissions", label: "submissions", icon: PackageCheck },
      { href: "/scan", label: "scan", icon: ScanLine },
      { href: "/purchase-prices", label: "purchasePrices", icon: Receipt },
      { href: "/import", label: "import", icon: ArrowDownToLine },
      { href: "/assistant", label: "assistant", icon: MessagesSquare },
    ],
  },
] as const satisfies readonly { label: string; places: readonly Place[] }[];

export const settings: Place = { href: "/settings", label: "settings", icon: Settings };
export const system: Place = { href: "/admin", label: "system", icon: Activity };

/** In the bar at the bottom of a phone. Everything else is behind “More”. */
export const thumbPlaces: readonly Place[] = [
  groups[0].places[0],
  groups[0].places[2],
  groups[1].places[0],
  groups[2].places[1],
];

export function isCurrent({ href, also = [] }: Place, path: string): boolean {
  const covers = (start: string) => path === start || path.startsWith(`${start}/`);
  return href === "/" ? path === "/" : [href, ...also].some(covers);
}
