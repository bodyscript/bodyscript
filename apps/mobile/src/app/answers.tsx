import { router } from "expo-router";
import { useTranslation } from "react-i18next";

import { AnswersForm } from "@/components/answers-form";
import { Loading, Screen, Title } from "@/components/ui";
import { useProfile, useSaveProfile } from "@/lib/queries";

export default function EditAnswers() {
  const { t } = useTranslation();
  const profile = useProfile();
  const save = useSaveProfile();
  if (!profile.data) return <Loading />;
  return (
    <Screen sheet>
      <Title>{t("profile.editAnswers")}</Title>
      <AnswersForm
        initial={profile.data.answers}
        submitLabel={t("common.save")}
        saving={save.isPending}
        error={save.error?.message}
        onSubmit={(answers) => save.mutate({ answers }, { onSuccess: () => router.back() })}
      />
    </Screen>
  );
}
