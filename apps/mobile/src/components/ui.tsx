import { colors } from "@bodyscript/brand";
import { router } from "expo-router";
import { ChevronLeft, ChevronRight } from "lucide-react-native";
import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { ActivityIndicator, Pressable, ScrollView, Text, TextInput, View, type TextInputProps } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import * as WebBrowser from "expo-web-browser";

/** `sheet` adds room at the top: inside an iOS sheet there is no safe-area inset to provide it. */
export function Screen({ children, scroll = true, sheet }: { children: ReactNode; scroll?: boolean; sheet?: boolean }) {
  return (
    <SafeAreaView edges={["top"]} className="flex-1 bg-cream">
      {scroll ? (
        <ScrollView
          contentContainerClassName={`px-5 pb-12 gap-4 ${sheet ? "pt-7" : "pt-2"}`}
          keyboardShouldPersistTaps="handled"
          keyboardDismissMode="interactive" // number pads have no Done key: dragging the page closes them
          automaticallyAdjustKeyboardInsets // keeps the focused field and buttons reachable above the keyboard
        >
          {children}
        </ScrollView>
      ) : (
        <View className="flex-1 px-5 pt-2">{children}</View>
      )}
    </SafeAreaView>
  );
}

export function Title({ children }: { children: ReactNode }) {
  return <Text className="font-inter-bold text-[28px] leading-[34px] text-forest">{children}</Text>;
}

export function Heading({ children }: { children: ReactNode }) {
  return <Text className="font-inter-semibold text-lg text-forest">{children}</Text>;
}

export function Body({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <Text className={`font-inter text-[15px] leading-[22px] text-ink ${className}`}>{children}</Text>;
}

export function Caption({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <Text className={`font-inter text-[13px] leading-[18px] text-muted ${className}`}>{children}</Text>;
}

export function Card({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <View className={`rounded-lg bg-white p-4 gap-3 border border-line ${className}`}>{children}</View>;
}

/** One line in a list of options: a label, its current value, and what tapping it does. */
export function Row({ icon, label, value, onPress }: { icon: ReactNode; label: string; value?: string; onPress: () => void }) {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={value ? `${label}, ${value}` : label}
      onPress={onPress}
      className="min-h-[52px] flex-row items-center gap-3 active:opacity-60"
    >
      {icon}
      <Text className="flex-1 font-inter-medium text-[15px] text-forest">{label}</Text>
      {value ? <Text className="font-inter text-[15px] text-muted">{value}</Text> : null}
      <ChevronRight color={colors.muted} size={18} />
    </Pressable>
  );
}

/** Goes back, or home when the page was opened from outside the app (a tapped notification). */
export function BackLink() {
  const { t } = useTranslation();
  return (
    <Pressable
      accessibilityRole="button"
      onPress={() => (router.canGoBack() ? router.back() : router.replace("/"))}
      className="-ml-1 flex-row items-center gap-1 self-start py-1"
    >
      <ChevronLeft color={colors.green} size={22} />
      <Text className="font-inter-medium text-base text-green">{t("common.back")}</Text>
    </Pressable>
  );
}

type ButtonProps = {
  title: string;
  onPress: () => void;
  variant?: "primary" | "secondary" | "ghost" | "danger";
  loading?: boolean;
  disabled?: boolean;
  icon?: ReactNode;
};

const buttonStyles = {
  primary: { box: "bg-green", text: "text-white", spinner: colors.white },
  secondary: { box: "bg-sage", text: "text-forest", spinner: colors.forest },
  ghost: { box: "bg-transparent", text: "text-green", spinner: colors.green },
  danger: { box: "bg-dangerSoft", text: "text-danger", spinner: colors.danger },
};

export function Button({ title, onPress, variant = "primary", loading, disabled, icon }: ButtonProps) {
  const style = buttonStyles[variant];
  const off = disabled || loading;
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ disabled: off, busy: loading }}
      onPress={onPress}
      disabled={off}
      className={`h-[52px] flex-row items-center justify-center gap-2 rounded-md px-5 active:opacity-80 ${style.box} ${off ? "opacity-50" : ""}`}
    >
      {loading ? <ActivityIndicator color={style.spinner} /> : icon}
      <Text className={`font-inter-semibold text-base ${style.text}`}>{title}</Text>
    </Pressable>
  );
}

export function Chip({ label, selected, onPress }: { label: string; selected: boolean; onPress: () => void }) {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ selected }}
      onPress={onPress}
      className={`rounded-full border px-4 py-2.5 ${selected ? "border-green bg-green" : "border-line bg-white"}`}
    >
      <Text className={`font-inter-medium text-sm ${selected ? "text-white" : "text-forest"}`}>{label}</Text>
    </Pressable>
  );
}

export function Choices<T extends string>({
  label,
  options,
  value,
  onChange,
  labelFor,
}: {
  label: string;
  options: readonly T[];
  value: T | undefined;
  onChange: (value: T) => void;
  labelFor: (value: T) => string;
}) {
  return (
    <View className="gap-2">
      <Text className="font-inter-semibold text-[15px] text-forest">{label}</Text>
      <View className="flex-row flex-wrap gap-2">
        {options.map((option) => (
          <Chip key={option} label={labelFor(option)} selected={value === option} onPress={() => onChange(option)} />
        ))}
      </View>
    </View>
  );
}

export function Field({ label, flagged, ...input }: TextInputProps & { label: string; flagged?: boolean }) {
  return (
    <View className="gap-1.5">
      <Text className={`font-inter-medium text-sm ${flagged ? "text-warning" : "text-forest"}`}>{label}</Text>
      {/* text-[16px], not text-base: its line height pushes the text below the middle of an iOS field */}
      <TextInput
        placeholderTextColor={colors.muted}
        className={`${input.multiline ? "min-h-20 py-3" : "h-12"} rounded-md border px-3.5 font-inter text-[16px] text-ink ${flagged ? "border-warning bg-warningSoft" : "border-line bg-white"}`}
        textAlignVertical={input.multiline ? "top" : undefined}
        {...input}
      />
    </View>
  );
}

export function Stat({ label, value, unit }: { label: string; value: number | string | null | undefined; unit?: string }) {
  return (
    <View className="flex-1 rounded-md bg-sage px-3 py-3">
      <Caption>{label}</Caption>
      <Text className="mt-0.5 font-inter-bold text-xl text-forest">
        {value ?? "–"}
        {value != null && unit ? <Text className="font-inter-medium text-sm text-muted"> {unit}</Text> : null}
      </Text>
    </View>
  );
}

export function Notice({ tone = "info", children }: { tone?: "info" | "warning" | "danger"; children: ReactNode }) {
  const box = { info: "bg-sage", warning: "bg-warningSoft", danger: "bg-dangerSoft" }[tone];
  const text = { info: "text-forest", warning: "text-warning", danger: "text-danger" }[tone];
  return (
    <View className={`rounded-md px-4 py-3 ${box}`}>
      <Text className={`font-inter text-sm leading-5 ${text}`}>{children}</Text>
    </View>
  );
}

export function Checkbox({ label, checked, onChange }: { label: string; checked: boolean; onChange: (checked: boolean) => void }) {
  return (
    <Pressable accessibilityRole="checkbox" accessibilityLabel={label} accessibilityState={{ checked }} onPress={() => onChange(!checked)} className="flex-row items-center gap-3">
      <View className={`h-6 w-6 items-center justify-center rounded-sm border-2 ${checked ? "border-green bg-green" : "border-line"}`}>
        {checked && <Text className="font-inter-bold text-sm text-white">✓</Text>}
      </View>
      <Text className="flex-1 font-inter-medium text-[15px] text-forest">{label}</Text>
    </Pressable>
  );
}

export function Loading() {
  return (
    <View className="flex-1 items-center justify-center bg-cream">
      <ActivityIndicator color={colors.green} size="large" />
    </View>
  );
}

/** Opens a web page inside the app. */
export function TextLink({ label, url }: { label: string; url: string }) {
  return (
    <Pressable accessibilityRole="link" hitSlop={8} onPress={() => void WebBrowser.openBrowserAsync(url)}>
      <Text className="font-inter-medium text-[15px] leading-[22px] text-green underline">{label}</Text>
    </Pressable>
  );
}
