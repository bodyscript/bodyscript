import { router } from "expo-router";
import { useEffect } from "react";
import { useTranslation } from "react-i18next";
import { Pressable, Text, View } from "react-native";

import { BackLink, Body, Caption, Card, Screen, Title } from "@/components/ui";
import { formatDate } from "@/lib/i18n";
import { useInbox, useMarkAllRead } from "@/lib/queries";

export default function Inbox() {
  const { t, i18n } = useTranslation();
  const inbox = useInbox();
  const markAll = useMarkAllRead();
  const unread = inbox.data?.unread ?? 0;

  useEffect(() => {
    // opening the inbox counts as reading it; the dots stay for this visit
    if (unread > 0) markAll.mutate();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [unread > 0]);

  return (
    <Screen>
      <BackLink />
      <Title>{t("inbox.title")}</Title>
      {inbox.data?.items.length ? (
        inbox.data.items.map((item) => {
          const scanId = typeof item.data.scan_id === "string" ? item.data.scan_id : "";
          return (
            <Pressable key={item.id} disabled={!scanId} onPress={() => router.push(`/scan/${scanId}`)}>
              <Card className="flex-row gap-3">
                <View className={`mt-1.5 h-2.5 w-2.5 rounded-full ${item.read_at ? "bg-transparent" : "bg-green"}`} />
                <View className="flex-1 gap-1">
                  <Text className="font-inter-semibold text-[15px] text-forest">{item.title}</Text>
                  <Body>{item.body}</Body>
                  <Caption>{formatDate(item.created_at, i18n.language)}</Caption>
                </View>
              </Card>
            </Pressable>
          );
        })
      ) : (
        <Card>
          <Body className="text-muted">{t("inbox.empty")}</Body>
        </Card>
      )}
    </Screen>
  );
}
