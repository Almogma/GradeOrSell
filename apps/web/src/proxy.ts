import { NextResponse, type NextRequest } from "next/server";

/** Allow only scripts that carry this request's nonce, so injected markup cannot run. */
export function proxy(request: NextRequest) {
  const nonce = Buffer.from(crypto.randomUUID()).toString("base64");
  const evalInDevelopment = process.env.NODE_ENV === "development" ? " 'unsafe-eval'" : "";
  const policy = [
    "default-src 'self'",
    `script-src 'self' 'nonce-${nonce}' 'strict-dynamic'${evalInDevelopment}`,
    // Dialog and menu primitives position themselves with inline styles.
    "style-src 'self' 'unsafe-inline'",
    // Product pictures stay at the price source, and those of offers at eBay: see
    // marketplaces/pictures.py and lookups/ebay.py in the API.
    "img-src 'self' blob: data: https://tcgplayer-cdn.tcgplayer.com/product/ https://i.ebayimg.com/",
    // Card photos are measured in a worker.
    "worker-src 'self'",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
  ].join("; ");

  const headers = new Headers(request.headers);
  headers.set("Content-Security-Policy", policy);
  const response = NextResponse.next({ request: { headers } });
  response.headers.set("Content-Security-Policy", policy);
  return response;
}

export const config = {
  matcher: ["/((?!api|_next/static|_next/image|icon.svg|ocr/).*)"],
};
