import { useState } from "react";
import { useTranslation } from "react-i18next";

import { AnswersForm } from "@/components/answers-form";
import { Body, Card, Checkbox, Choices, Heading, Notice, Screen, TextLink, Title } from "@/components/ui";
import { links } from "@/lib/config";
import i18n, { type Language } from "@/lib/i18n";
import { useSaveProfile } from "@/lib/queries";

export default function Onboarding() {
  const { t } = useTranslation();
  const save = useSaveProfile();
  const [accepted, setAccepted] = useState(false);
  const language = (i18n.language === "tr" ? "tr" : "en") as Language;

  return (
    <Screen>
      <Title>{t("onboarding.title")}</Title>
      <Body className="text-muted">{t("onboarding.subtitle")}</Body>
      <Notice>{t("onboarding.sampleTip")}</Notice>
      <Choices
        label={t("onboarding.language")}
        options={["en", "tr"] as const}
        value={language}
        onChange={(value) => void i18n.changeLanguage(value)}
        labelFor={(value) => t(`choices.language.${value}`)}
      />
      <AnswersForm
        submitLabel={t("onboarding.finish")}
        saving={save.isPending}
        error={save.error?.message}
        blocked={!accepted}
        onSubmit={(answers) => save.mutate({ answers, language, accept_health_disclaimer: true })}
        extra={
          <Card>
            <Heading>{t("onboarding.disclaimerTitle")}</Heading>
            <Body>{t("onboarding.disclaimer")}</Body>
            <Body>{t("onboarding.data")}</Body>
            <TextLink label={t("settings.privacy")} url={links.privacy} />
            <Checkbox label={t("onboarding.accept")} checked={accepted} onChange={setAccepted} />
          </Card>
        }
      />
    </Screen>
  );
}
