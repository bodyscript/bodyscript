import { flaggedFields, type InBodyValues, type ScanStatus } from "@bodyscript/api-client";
import { colors } from "@bodyscript/brand";
import { router, useLocalSearchParams } from "expo-router";
import { Check } from "lucide-react-native";
import { useTranslation } from "react-i18next";
import { ActivityIndicator, Alert, Text, View } from "react-native";

import { PlanView } from "@/components/plan-view";
import { BodyStats, Targets } from "@/components/scan-bits";
import { BackLink, Body, Button, Caption, Card, Loading, Notice, Screen, Title } from "@/components/ui";
import { ValuesForm } from "@/components/values-form";
import { formatDate } from "@/lib/i18n";
import { type Scan, useConfirmScan, useDeleteScan, useScan } from "@/lib/queries";

const STEPS: ScanStatus[] = ["preprocessing", "extracting", "needs_confirmation", "calculating", "planning", "completed"];

export default function ScanScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { t, i18n } = useTranslation();
  const scan = useScan(id);
  if (!scan.data) return scan.isError ? <Screen><Notice tone="danger">{scan.error.message}</Notice></Screen> : <Loading />;
  const data = scan.data;

  return (
    <Screen>
      <BackLink />
      <View>
        <Title>{t(`scan.status.${data.status}`)}</Title>
        <Caption>{formatDate(data.created_at, i18n.language)} · {data.source === "manual" ? t("scan.manualName") : data.filename}</Caption>
      </View>

      {data.status === "needs_confirmation" ? (
        <ConfirmValues scan={data} />
      ) : data.status === "completed" ? (
        <Results scan={data} />
      ) : data.status === "failed" || data.status === "expired" ? (
        <>
          <Notice tone="danger">{data.status === "failed" ? t("scan.failedHint") : t("scan.expiredHint")}</Notice>
          <Button title={t("home.newScan")} onPress={() => router.replace("/scan/new")} />
        </>
      ) : (
        <Steps status={data.status} manual={data.source === "manual"} />
      )}
      <DeleteScan id={id} />
    </Screen>
  );
}

function DeleteScan({ id }: { id: string }) {
  const { t } = useTranslation();
  const remove = useDeleteScan(id);

  const confirmDelete = () =>
    Alert.alert(t("scan.deleteTitle"), t("scan.deleteHint"), [
      { text: t("common.cancel"), style: "cancel" },
      {
        text: t("scan.delete"),
        style: "destructive",
        onPress: () =>
          remove.mutate(undefined, { onSuccess: () => (router.canGoBack() ? router.back() : router.replace("/")) }),
      },
    ]);

  return (
    <>
      {remove.isError ? <Notice tone="danger">{remove.error.message}</Notice> : null}
      <Button title={t("scan.delete")} variant="danger" onPress={confirmDelete} loading={remove.isPending} />
    </>
  );
}

function Steps({ status, manual }: { status: ScanStatus; manual: boolean }) {
  const { t } = useTranslation();
  const steps = manual ? STEPS.slice(STEPS.indexOf("calculating")) : STEPS; // nothing to read when the values were typed
  const current = Math.max(0, steps.indexOf(status));
  return (
    <Card>
      {steps.slice(0, -1).map((step, index) => {
        const done = index < current;
        const active = index === current;
        return (
          <View key={step} className="flex-row items-center gap-3 py-1">
            <View className={`h-7 w-7 items-center justify-center rounded-full ${done ? "bg-green" : active ? "bg-lime" : "bg-sage"}`}>
              {done ? <Check size={16} color={colors.white} strokeWidth={3} /> : active ? <ActivityIndicator size="small" color={colors.forest} /> : null}
            </View>
            <Text className={`font-inter-medium text-[15px] ${done || active ? "text-forest" : "text-muted"}`}>{t(`scan.status.${step}`)}</Text>
          </View>
        );
      })}
      <Caption>{t("scan.workingHint")}</Caption>
    </Card>
  );
}

const FIELDS = ["height_cm", "weight_kg", "bfm_kg", "smm_kg", "pbf_percent", "ffm_kg", "bmr_kcal", "age"] as const;

function ConfirmValues({ scan }: { scan: Scan }) {
  const { t } = useTranslation();
  const confirm = useConfirmScan(scan.id);
  // the server checks the values again on confirm and names the fields that still don't add up
  const refused = flaggedFields(confirm.error);

  return (
    <View className="gap-4">
      <Body className="text-muted">{t("scan.confirmHint")}</Body>
      <ValuesForm
        fields={FIELDS}
        initial={scan.values}
        flags={[...scan.flags, ...refused]}
        error={refused.length ? t("scan.stillWrong") : confirm.error?.message}
        submitLabel={t("scan.confirm")}
        loading={confirm.isPending}
        markMissing
        onChange={() => confirm.error && confirm.reset()}
        onSubmit={(values) => confirm.mutate({ weak_parts: [], ...scan.values, ...values } as InBodyValues)}
      />
    </View>
  );
}

function Results({ scan }: { scan: Scan }) {
  const { t } = useTranslation();
  return (
    <View className="gap-4">
      <Card>
        <BodyStats values={scan.values} />
        <Targets nutrition={scan.nutrition} />
      </Card>
      {scan.plan_error ? <Notice tone="warning">{t("scan.planError")}</Notice> : null}
      {scan.plan ? <PlanView plan={scan.plan} /> : null}
      {!scan.plan && !scan.plan_error ? <Notice>{t("ai.noPlan")}</Notice> : null}
    </View>
  );
}
