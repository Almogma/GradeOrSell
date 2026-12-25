import { queryOptions } from "@tanstack/react-query";
import { api, unwrap } from "@/lib/api/client";

export const messages = queryOptions({
  queryKey: ["messages"],
  queryFn: () => unwrap(api.GET("/api/v1/messages")),
});
