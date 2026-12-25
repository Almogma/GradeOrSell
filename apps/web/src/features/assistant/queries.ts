import { queryOptions, useMutation, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { api, unwrap } from "@/lib/api/client";

const assistantKey = ["assistant"] as const;
const ASK_AGAIN_AFTER = 1500;

export const assistant = queryOptions({
  queryKey: assistantKey,
  queryFn: () => unwrap(api.GET("/api/v1/assistant")),
});

export const conversation = (id: string) =>
  queryOptions({
    queryKey: [...assistantKey, id],
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/assistant/conversations/{conversation_id}", {
          params: { path: { conversation_id: id } },
        }),
      ),
    refetchInterval: ({ state }) =>
      state.data?.some((item) => item.status === "waiting") ? ASK_AGAIN_AFTER : false,
  });

export function useAsk(conversationId?: string) {
  const client = useQueryClient();
  const router = useRouter();
  return useMutation({
    mutationFn: (question: string) =>
      unwrap(
        api.POST("/api/v1/assistant/questions", {
          body: { question, conversation_id: conversationId ?? null },
        }),
      ),
    onSuccess: async (asked) => {
      await client.invalidateQueries({ queryKey: assistantKey });
      if (!conversationId) router.push(`/assistant/${asked.conversation_id}`);
    },
  });
}

export function useForget(id: string) {
  const client = useQueryClient();
  const router = useRouter();
  return useMutation({
    mutationFn: () =>
      unwrap(
        api.DELETE("/api/v1/assistant/conversations/{conversation_id}", {
          params: { path: { conversation_id: id } },
        }),
      ),
    onSuccess: async () => {
      router.push("/assistant");
      client.removeQueries({ queryKey: [...assistantKey, id] });
      await client.invalidateQueries({ queryKey: assistantKey, exact: true });
    },
  });
}
