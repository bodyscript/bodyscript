import { useTranslation } from "react-i18next";

import { AiConsentText } from "@/components/ai-consent";
import { BackLink, Button, Card, Loading, Notice, Screen, Title } from "@/components/ui";
import { useProfile, useSaveProfile } from "@/lib/queries";

/** Settings > AI plans: see what is shared, and allow or stop it at any time. */
export default function AiPlans() {
  const { t } = useTranslation();
  const profile = useProfile();
  const save = useSaveProfile();
  if (!profile.data) return <Loading />;
  const on = !!profile.data.ai_consent_at;
  return (
    <Screen>
      <BackLink />
      <Title>{t("ai.setting")}</Title>
      <Notice>{on ? t("ai.isOn") : t("ai.isOff")}</Notice>
      <Card>
        <AiConsentText />
      </Card>
      {save.error ? <Notice tone="danger">{save.error.message}</Notice> : null}
      <Button
        title={on ? t("ai.turnOff") : t("ai.turnOn")}
        variant={on ? "danger" : "primary"}
        loading={save.isPending}
        onPress={() => save.mutate({ ai_consent: !on })}
      />
    </Screen>
  );
}
