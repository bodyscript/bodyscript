import { colors } from "@bodyscript/brand";
import { FINISHED } from "@bodyscript/api-client";
import { Link, router } from "expo-router";
import { Bell, ChevronRight, ScanLine } from "lucide-react-native";
import { useTranslation } from "react-i18next";
import { ActivityIndicator, Pressable, Text, View } from "react-native";

import { BodyStats, Targets } from "@/components/scan-bits";
import { Body, Caption, Card, Heading, Notice, Screen, Title } from "@/components/ui";
import { useAuth } from "@/lib/auth";
import { formatDate } from "@/lib/i18n";
import { useInbox, useLatestResult } from "@/lib/queries";

export default function Home() {
  const { t, i18n } = useTranslation();
  const name = useAuth((state) => state.user?.name);
  const inbox = useInbox();
  const { scans, scan, isLoading } = useLatestResult();
  const open = scans.data?.find((s) => !FINISHED.includes(s.status) && s.status !== "expired");

  return (
    <Screen>
      <View className="flex-row items-center justify-between">
        <Title>{name ? t("home.hello", { name }) : t("home.helloNoName")}</Title>
        <Pressable accessibilityRole="button" accessibilityLabel={t("inbox.title")} onPress={() => router.push("/inbox")} className="h-11 w-11 items-center justify-center rounded-full bg-white">
          <Bell color={colors.forest} size={22} />
          {!!inbox.data?.unread && (
            <View className="absolute right-2 top-2 h-4 min-w-4 items-center justify-center rounded-full bg-danger px-1">
              <Text className="font-inter-bold text-[10px] text-white">{inbox.data.unread}</Text>
            </View>
          )}
        </Pressable>
      </View>

      <Pressable accessibilityRole="button" onPress={() => router.push("/scan/new")} className="flex-row items-center gap-4 rounded-lg bg-forest p-5 active:opacity-90">
        <View className="h-12 w-12 items-center justify-center rounded-md bg-lime">
          <ScanLine color={colors.forest} size={26} />
        </View>
        <View className="flex-1">
          <Text className="font-inter-bold text-lg text-cream">{t("home.newScan")}</Text>
          <Text className="font-inter text-sm text-sage">{t("home.newScanHint")}</Text>
        </View>
        <ChevronRight color={colors.lime} />
      </Pressable>

      {open && (
        <Link href={`/scan/${open.id}`} asChild>
          <Pressable>
            <Notice tone={open.status === "needs_confirmation" ? "warning" : "info"}>
              {open.status === "needs_confirmation" ? t("home.needsYou") : `${t("home.inProgress")}: ${t(`scan.status.${open.status}`)}`}
            </Notice>
          </Pressable>
        </Link>
      )}

      {isLoading ? (
        <ActivityIndicator color={colors.green} />
      ) : scan ? (
        <Card>
          <View className="flex-row items-baseline justify-between">
            <Heading>{t("home.latest")}</Heading>
            <Caption>{formatDate(scan.created_at, i18n.language)}</Caption>
          </View>
          <BodyStats values={scan.values} />
          <Targets nutrition={scan.nutrition} />
        </Card>
      ) : !open ? (
        <Card>
          <Heading>{t("home.noScans")}</Heading>
          <Body className="text-muted">{t("home.noScansHint")}</Body>
        </Card>
      ) : null}

      {!!scans.data?.length && (
        <View className="gap-2">
          <Heading>{t("home.history")}</Heading>
          {scans.data.map((item) => (
            <Link key={item.id} href={`/scan/${item.id}`} asChild>
              <Pressable className="flex-row items-center justify-between rounded-md bg-white px-4 py-3 active:opacity-80">
                <View>
                  <Text className="font-inter-medium text-[15px] text-forest">{formatDate(item.created_at, i18n.language)}</Text>
                  <Caption>{t(`scan.status.${item.status}`)}</Caption>
                </View>
                <Caption>{item.weight_kg != null ? `${item.weight_kg} kg · ${item.pbf_percent}%` : ""}</Caption>
              </Pressable>
            </Link>
          ))}
        </View>
      )}
    </Screen>
  );
}
