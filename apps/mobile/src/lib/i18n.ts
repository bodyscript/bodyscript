import { getLocales } from "expo-localization";
import i18n from "i18next";
import { initReactI18next } from "react-i18next";

import en from "../locales/en";
import tr from "../locales/tr";

export type Language = "en" | "tr";

export const deviceLanguage: Language = getLocales()[0]?.languageCode === "tr" ? "tr" : "en";

void i18n.use(initReactI18next).init({
  resources: { en: { translation: en }, tr: { translation: tr } },
  lng: deviceLanguage,
  fallbackLng: "en",
  interpolation: { escapeValue: false },
  returnObjects: true,
});

export function formatDate(iso: string, language: string) {
  return new Date(iso).toLocaleDateString(language === "tr" ? "tr-TR" : "en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

export default i18n;
