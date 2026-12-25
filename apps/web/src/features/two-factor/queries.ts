import { useQuery } from "@tanstack/react-query";
import { api, unwrap } from "@/lib/api/client";

export const twoFactorKey = ["two-factor"];

export function useTwoFactor() {
  return useQuery({
    queryKey: twoFactorKey,
    queryFn: () => unwrap(api.GET("/api/v1/me/two-factor")),
  });
}
