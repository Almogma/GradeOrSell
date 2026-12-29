"use client";

import { QueryCache, QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { Direction } from "radix-ui";
import { useState, type ReactNode } from "react";
import { Toaster } from "@/components/ui/toast";
import { ApiError } from "@/lib/api/error";

function createQueryClient() {
  return new QueryClient({
    queryCache: new QueryCache({
      onError(error) {
        // The session ended while the page was open. A full load clears cached private data.
        // eslint-disable-next-line @next/next/no-location-assign-relative-destination
        if (error instanceof ApiError && error.status === 401) window.location.assign("/login");
      },
    }),
    defaultOptions: {
      queries: {
        staleTime: 30_000,
        retry: (failures, error) =>
          failures < 2 && !(error instanceof ApiError && error.status < 500),
      },
    },
  });
}

export function Providers({ dir, children }: { dir: "ltr" | "rtl"; children: ReactNode }) {
  const [client] = useState(createQueryClient);
  return (
    <QueryClientProvider client={client}>
      <Direction.Provider dir={dir}>
        <Toaster dir={dir}>{children}</Toaster>
      </Direction.Provider>
    </QueryClientProvider>
  );
}
