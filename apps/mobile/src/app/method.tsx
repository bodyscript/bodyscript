import { useTranslation } from "react-i18next";

import { BackLink, Body, Caption, Card, Heading, Notice, Screen, TextLink, Title } from "@/components/ui";

const SOURCES = [
  { label: "Cunningham (1991): body composition and energy expenditure", url: "https://doi.org/10.1093/ajcn/54.6.963" },
  { label: "Jäger et al. (2017): protein and exercise", url: "https://doi.org/10.1186/s12970-017-0177-8" },
  { label: "Helms et al. (2014): protein while losing fat", url: "https://doi.org/10.1186/1550-2783-11-20" },
];

/** How targets and plans are made, with the research behind them. */
export default function Method() {
  const { t } = useTranslation();
  return (
    <Screen>
      <BackLink />
      <Title>{t("method.title")}</Title>
      {(["energy", "macros", "plan", "accuracy"] as const).map((part) => (
        <Card key={part}>
          <Heading>{t(`method.${part}.title`)}</Heading>
          <Body>{t(`method.${part}.text`)}</Body>
        </Card>
      ))}
      <Notice tone="warning">{t("method.doctor")}</Notice>
      <Card>
        <Heading>{t("method.sources")}</Heading>
        {SOURCES.map((source) => (
          <TextLink key={source.url} label={source.label} url={source.url} />
        ))}
      </Card>
      <Caption>{t("about.inbody")}</Caption>
    </Screen>
  );
}
