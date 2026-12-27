import { colors } from "@bodyscript/brand";
import { useTranslation } from "react-i18next";
import { ActivityIndicator } from "react-native";

import { PlanView } from "@/components/plan-view";
import { Body, Caption, Card, Notice, Screen, Title } from "@/components/ui";
import { formatDate } from "@/lib/i18n";
import { useLatestResult } from "@/lib/queries";

export default function PlanTab() {
  const { t, i18n } = useTranslation();
  const { scan, isLoading } = useLatestResult();
  return (
    <Screen>
      <Title>{t("plan.title")}</Title>
      {isLoading ? (
        <ActivityIndicator color={colors.green} />
      ) : scan?.plan ? (
        <>
          <Caption>{t("plan.fromScan", { date: formatDate(scan.created_at, i18n.language) })}</Caption>
          <PlanView plan={scan.plan} />
        </>
      ) : scan?.plan_error ? (
        <Notice tone="warning">{t("scan.planError")}</Notice>
      ) : scan ? (
        <Notice>{t("ai.noPlan")}</Notice>
      ) : (
        <Card>
          <Body className="text-muted">{t("plan.empty")}</Body>
        </Card>
      )}
    </Screen>
  );
}
