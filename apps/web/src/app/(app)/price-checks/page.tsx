import { redirect } from "next/navigation";

/** Where this list was before it filled itself. */
export default function PriceChecksPage() {
  redirect("/graded-prices");
}
