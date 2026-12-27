import { useState } from "react";
import { useTranslation } from "react-i18next";

import { Button, Card, Choices, Field, Notice } from "@/components/ui";

export type ValueField = "height_cm" | "weight_kg" | "bfm_kg" | "smm_kg" | "pbf_percent" | "ffm_kg" | "bmr_kcal" | "age";
export type Gender = "Male" | "Female";
type Values = Partial<Record<ValueField, number | null>> & { gender?: string | null };

const WHOLE = new Set<ValueField>(["height_cm", "bmr_kcal", "age"]);

/** Keyboards type numbers in their own way: a comma in Turkish, other digits in Persian and Arabic. */
function toNumber(typed: string): number | null {
  const plain = typed
    .trim()
    .replace(/[۰-۹]/g, (digit) => String(digit.charCodeAt(0) - 0x06f0))
    .replace(/[٠-٩]/g, (digit) => String(digit.charCodeAt(0) - 0x0660))
    .replace(/[,٫]/, ".");
  const value = Number(plain);
  return plain && Number.isFinite(value) ? value : null;
}

interface ValuesFormProps {
  fields: readonly ValueField[];
  initial?: Values | null;
  /** Fields the server says don't add up. */
  flags?: string[];
  error?: string;
  submitLabel: string;
  loading: boolean;
  /** Mark empty fields at once: right after a scan, not in an empty form. */
  markMissing?: boolean;
  onChange?: () => void;
  onSubmit: (values: Record<string, number | string | null>) => void;
}

/** Body values as numbers: to check what was read from a sheet, or to type them in. */
export function ValuesForm({ fields, initial, flags = [], error, submitLabel, loading, markMissing, onChange, onSubmit }: ValuesFormProps) {
  const { t } = useTranslation();
  const [text, setText] = useState<Record<string, string>>(() =>
    Object.fromEntries(fields.map((field) => [field, initial?.[field] != null ? String(initial[field]) : ""])),
  );
  const [gender, setGender] = useState(initial?.gender as Gender | undefined);

  function parse(field: ValueField): number | null {
    const value = toNumber(text[field] ?? "");
    if (value === null) return null;
    return WHOLE.has(field) ? Math.round(value) : value;
  }
  const missing = fields.filter((field) => parse(field) === null);

  return (
    <>
      <Card>
        {fields.map((field) => {
          const empty = Boolean(markMissing) && missing.includes(field);
          return (
            <Field
              key={field}
              label={`${t(`values.${field}`)}${empty ? ` · ${t("scan.required")}` : ""}`}
              flagged={flags.includes(field) || empty}
              keyboardType={WHOLE.has(field) ? "number-pad" : "decimal-pad"}
              value={text[field]}
              onChangeText={(value) => {
                onChange?.();
                setText((current) => ({ ...current, [field]: value }));
              }}
            />
          );
        })}
        <Choices
          label={t("values.gender")}
          options={["Male", "Female"] as const}
          value={gender}
          onChange={(value) => {
            onChange?.();
            setGender(value);
          }}
          labelFor={(value) => t(`choices.gender.${value}`)}
        />
      </Card>
      {error ? <Notice tone="danger">{error}</Notice> : null}
      <Button
        title={submitLabel}
        loading={loading}
        disabled={missing.length > 0 || !gender}
        onPress={() => onSubmit({ ...Object.fromEntries(fields.map((field) => [field, parse(field)])), gender: gender ?? null })}
      />
    </>
  );
}
