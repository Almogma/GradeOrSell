"use client";

import { useTranslations } from "next-intl";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { TextAreaField } from "@/components/ui/field";
import { ErrorNotice } from "@/components/ui/notice";
import { useAsk } from "./queries";

const MAX_LENGTH = 2000;

export function AskForm({
  conversationId,
  isWaiting = false,
}: {
  conversationId?: string;
  isWaiting?: boolean;
}) {
  const t = useTranslations("assistant");
  const [question, setQuestion] = useState("");
  const ask = useAsk(conversationId);
  const send = () => {
    if (question.trim() && !isWaiting && !ask.isPending)
      ask.mutate(question, { onSuccess: () => setQuestion("") });
  };
  return (
    <form
      className="grid gap-3"
      onSubmit={(event) => {
        event.preventDefault();
        send();
      }}
    >
      <TextAreaField
        label={t(conversationId ? "followUp" : "question")}
        hint={t("privacy")}
        value={question}
        maxLength={MAX_LENGTH}
        rows={3}
        dir="auto"
        onChange={(event) => setQuestion(event.target.value)}
        onKeyDown={(event) => {
          if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
            event.preventDefault();
            send();
          }
        }}
      />
      <ErrorNotice error={ask.error} />
      <Button
        type="submit"
        className="justify-self-start"
        disabled={!question.trim() || isWaiting}
        busy={ask.isPending}
      >
        {t("ask")}
      </Button>
    </form>
  );
}
