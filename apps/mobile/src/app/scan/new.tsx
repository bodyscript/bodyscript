import { flaggedFields } from "@bodyscript/api-client";
import { colors } from "@bodyscript/brand";
import * as DocumentPicker from "expo-document-picker";
import { Image } from "expo-image";
import * as ImagePicker from "expo-image-picker";
import { router } from "expo-router";
import { Camera, FileText, Images, PencilLine, X } from "lucide-react-native";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Pressable, Text, View } from "react-native";

import { AiConsentText } from "@/components/ai-consent";
import { Body, Button, Caption, Card, Heading, Notice, Screen, Title } from "@/components/ui";
import { ValuesForm } from "@/components/values-form";
import { askForNotifications } from "@/lib/push";
import { type PickedFile, type Scan, useEnterValues, useProfile, useSaveProfile, useUploadScan } from "@/lib/queries";

const EXTENSION: Record<string, string> = { "image/jpeg": "jpg", "image/png": "png", "image/heic": "heic", "image/heif": "heic" };

function fromImage(asset: ImagePicker.ImagePickerAsset): PickedFile {
  const mimeType = asset.mimeType ?? "image/jpeg";
  return { uri: asset.uri, mimeType, name: asset.fileName ?? `inbody.${EXTENSION[mimeType] ?? "jpg"}` };
}

/** What the server needs from a person; it works out fat mass, fat-free mass and BMR as the sheet does. */
const MANUAL_FIELDS = ["height_cm", "weight_kg", "pbf_percent", "smm_kg", "age"] as const;

export default function NewScan() {
  const { t } = useTranslation();
  const profile = useProfile();
  const upload = useUploadScan();
  const enter = useEnterValues();
  const [file, setFile] = useState<PickedFile | null>(null);
  const [cameraDenied, setCameraDenied] = useState(false);
  const consent = useSaveProfile();
  const [asking, setAsking] = useState(false);
  const [manual, setManual] = useState(false);
  const [values, setValues] = useState<Record<string, unknown> | null>(null);

  async function takePhoto() {
    const permission = await ImagePicker.requestCameraPermissionsAsync();
    if (!permission.granted) return setCameraDenied(true);
    const result = await ImagePicker.launchCameraAsync({ mediaTypes: ["images"], quality: 0.9 });
    if (!result.canceled && result.assets[0]) setFile(fromImage(result.assets[0]));
  }

  async function choosePhoto() {
    const result = await ImagePicker.launchImageLibraryAsync({ mediaTypes: ["images"], quality: 1 });
    if (!result.canceled && result.assets[0]) setFile(fromImage(result.assets[0]));
  }

  async function choosePdf() {
    const result = await DocumentPicker.getDocumentAsync({ type: "application/pdf", copyToCacheDirectory: true });
    const asset = result.assets?.[0];
    if (!result.canceled && asset) setFile({ uri: asset.uri, name: asset.name, mimeType: asset.mimeType ?? "application/pdf" });
  }

  /** The AI service only gets data the user agreed to share: ask before the first upload that would need it. */
  function send(typed: Record<string, unknown> | null = null) {
    if (!profile.data) return;
    setValues(typed);
    if (profile.data.ai_consent_at) return start(true, typed);
    setAsking(true);
  }

  function start(aiPlan: boolean, typed = values) {
    const answers = profile.data?.answers;
    if (!answers) return;
    setAsking(false);
    const onSuccess = (scan: Scan) => {
      router.replace(`/scan/${scan.id}`);
      void askForNotifications(); // a plan takes a while: now it is clear what the notifications are for
    };
    if (typed) return enter.mutate({ values: typed, answers, aiPlan }, { onSuccess });
    if (file) upload.mutate({ file, answers, aiPlan }, { onSuccess });
  }

  const refused = flaggedFields(enter.error);

  return (
    <Screen sheet>
      <View className="flex-row items-center justify-between">
        <Title>{t("scan.newTitle")}</Title>
        <Pressable accessibilityRole="button" accessibilityLabel={t("common.cancel")} onPress={() => router.back()} className="h-10 w-10 items-center justify-center rounded-full bg-white">
          <X color={colors.forest} size={20} />
        </Pressable>
      </View>
      {asking ? null : <Body className="text-muted">{t(manual ? "scan.enterSubtitle" : "scan.newSubtitle")}</Body>}

      {asking ? (
        <View className="gap-4">
          <Card>
            <Heading>{t("ai.title")}</Heading>
            <AiConsentText />
          </Card>
          {consent.error ? <Notice tone="danger">{consent.error.message}</Notice> : null}
          <Button
            title={t("ai.allow")}
            loading={consent.isPending}
            onPress={() => consent.mutate({ ai_consent: true }, { onSuccess: () => start(true) })}
          />
          <Button title={t("ai.decline")} variant="secondary" disabled={consent.isPending} onPress={() => start(false)} />
        </View>
      ) : manual ? (
        <View className="gap-4">
          <ValuesForm
            fields={MANUAL_FIELDS}
            initial={values}
            flags={refused}
            error={refused.length ? t("scan.enterWrong") : enter.error?.message}
            submitLabel={t("scan.enterSubmit")}
            loading={enter.isPending}
            onChange={() => enter.error && enter.reset()}
            onSubmit={send}
          />
          <Button title={t("common.cancel")} variant="ghost" onPress={() => { setManual(false); setValues(null); enter.reset(); }} disabled={enter.isPending} />
        </View>
      ) : file ? (
        <View className="gap-4">
          {file.mimeType === "application/pdf" ? (
            <View className="flex-row items-center gap-3 rounded-lg bg-white p-4">
              <FileText color={colors.green} size={28} />
              <Text className="flex-1 font-inter-medium text-[15px] text-ink" numberOfLines={1}>{file.name}</Text>
            </View>
          ) : (
            <Image source={file.uri} style={{ width: "100%", aspectRatio: 0.75, borderRadius: 16 }} contentFit="contain" />
          )}
          {upload.error ? <Notice tone="danger">{upload.error.message}</Notice> : null}
          <Button title={upload.isPending ? t("scan.uploading") : t("scan.upload")} onPress={() => send()} loading={upload.isPending} />
          <Button title={t("common.cancel")} variant="ghost" onPress={() => setFile(null)} disabled={upload.isPending} />
        </View>
      ) : (
        <View className="gap-3">
          <Notice>{t("scan.sampleTip")}</Notice>
          <Option icon={<Camera color={colors.forest} />} title={t("scan.takePhoto")} hint={t("scan.takePhotoHint")} onPress={() => void takePhoto()} />
          <Option icon={<Images color={colors.forest} />} title={t("scan.choosePhoto")} onPress={() => void choosePhoto()} />
          <Option icon={<FileText color={colors.forest} />} title={t("scan.choosePdf")} onPress={() => void choosePdf()} />
          <Option icon={<PencilLine color={colors.forest} />} title={t("scan.enter")} hint={t("scan.enterHint")} onPress={() => setManual(true)} />
          {cameraDenied && <Notice tone="warning">{t("scan.cameraDenied")}</Notice>}
        </View>
      )}
    </Screen>
  );
}

function Option({ icon, title, hint, onPress }: { icon: React.ReactNode; title: string; hint?: string; onPress: () => void }) {
  return (
    <Pressable accessibilityRole="button" onPress={onPress} className="flex-row items-center gap-4 rounded-lg border border-line bg-white p-4 active:opacity-80">
      <View className="h-12 w-12 items-center justify-center rounded-md bg-sage">{icon}</View>
      <View className="flex-1">
        <Text className="font-inter-semibold text-base text-forest">{title}</Text>
        {hint ? <Caption>{hint}</Caption> : null}
      </View>
    </Pressable>
  );
}
