import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { Pressable, StyleSheet, View } from "react-native";

import { useAccessibility } from "../../accessibility";
import type { Category, ClothingItem } from "../../api/types";
import { AccessibleText } from "../ui/AccessibleText";
import { AccessibleTextInput } from "../ui/AccessibleTextInput";
import { colors, spacing } from "../../theme";
import { garmentLabel } from "./garmentLabels";
import {
  BUCKET_TO_CATEGORY_SLUG,
  COLOR_DETAILS,
  COLOR_DETAIL_FAMILIES,
  TEXTURES,
  LAYER_ROLES,
  PATTERN_SCALES,
  COLORS,
  FITS,
  HEEL_CATEGORIES,
  LENGTHS_BY_BUCKET,
  MATERIALS,
  NECKLINES,
  PATTERN_DETAILS,
  PATTERNS,
  REVIEW_BUCKETS,
  SLEEVES,
  SUBTYPES,
  reconcileForBucket,
  visibleEditFields,
  type GarmentEditFields,
} from "./garmentTaxonomy";

type Props = {
  item: ClothingItem;
  categories: Category[];
  advanced?: boolean;
  onChange: (next: ClothingItem) => void;
};

function ChipRow({
  values,
  selected,
  onSelect,
  lowConfidence,
}: {
  values?: readonly string[] | null;
  selected?: string | null;
  onSelect: (value: string | null) => void;
  lowConfidence?: boolean;
}) {
  const { palette } = useAccessibility();
  const { i18n } = useTranslation();
  const chips = values ?? [];
  return (
    <View style={styles.chips}>
      {chips.map((value) => {
        const active = selected === value;
        const label = garmentLabel(value, i18n.language);
        return (
          <Pressable
            key={value}
            accessibilityRole="button"
            accessibilityLabel={label}
            accessibilityState={{ selected: active }}
            onPress={() => onSelect(active ? null : value)}
            style={[
              styles.chip,
              {
                backgroundColor: active ? palette.button.primary : palette.button.secondary,
                borderColor: lowConfidence && !active ? colors.warning : active ? palette.button.primary : palette.border,
                borderStyle: lowConfidence && !active ? "dashed" : "solid",
              },
            ]}
          >
            <AccessibleText variant="sm" colorVariant={active ? "inverse" : "primary"}>
              {label}
            </AccessibleText>
          </Pressable>
        );
      })}
    </View>
  );
}

function FieldLabel({
  text,
  missing,
  checkHint,
}: {
  text: string;
  missing?: boolean;
  checkHint?: boolean;
}) {
  const { t } = useTranslation();
  return (
    <View style={styles.fieldHead}>
      <AccessibleText variant="sm" weight="medium" style={styles.label}>
        {text}
      </AccessibleText>
      {missing ? (
        <AccessibleText variant="xs" colorVariant="secondary">
          {t("wardrobe.unknown")}
        </AccessibleText>
      ) : null}
      {checkHint ? (
        <AccessibleText variant="xs" colorVariant="secondary">
          {t("wardrobe.checkHint")}
        </AccessibleText>
      ) : null}
    </View>
  );
}

export function GarmentMetadataEditor({ item, categories, advanced = false, onChange }: Props) {
  const { t, i18n } = useTranslation();
  const meta = (item.fashion_metadata ?? {}) as GarmentEditFields;
  const [showAdvanced, setShowAdvanced] = useState(advanced);
  const bucket = typeof meta.engine_bucket === "string" ? meta.engine_bucket : null;
  const visible = visibleEditFields(bucket);
  const rawConfidence = item.fashion_metadata?.field_confidence;
  const confidence =
    rawConfidence && typeof rawConfidence === "object" && !Array.isArray(rawConfidence)
      ? (rawConfidence as Record<string, number>)
      : {};

  const subtypes = useMemo(() => [...(SUBTYPES[bucket || ""] ?? [])], [bucket]);
  const lengths = bucket ? LENGTHS_BY_BUCKET[bucket] : undefined;

  const patchMeta = (patch: GarmentEditFields) => {
    const nextMeta = {
      ...meta,
      ...patch,
      initial_prediction: item.fashion_metadata?.initial_prediction,
      vision_raw: item.fashion_metadata?.vision_raw,
    };
    onChange({
      ...item,
      fashion_metadata: nextMeta,
      color: typeof patch.primary_color === "string" ? patch.primary_color : item.color,
    });
  };

  const selectBucket = (nextBucket: string | null) => {
    if (!nextBucket) {
      return;
    }
    const reconciled = reconcileForBucket(meta, nextBucket);
    const slug = BUCKET_TO_CATEGORY_SLUG[nextBucket];
    const category = categories.find((entry) => entry.slug === slug) ?? categories.find((entry) => entry.slug?.includes(slug));
    onChange({
      ...item,
      category_id: category?.id ?? item.category_id,
      category_name: category?.name ?? item.category_name,
      fashion_metadata: {
        ...item.fashion_metadata,
        ...reconciled,
        initial_prediction: item.fashion_metadata?.initial_prediction,
        vision_raw: item.fashion_metadata?.vision_raw,
      },
      color: typeof reconciled.primary_color === "string" ? reconciled.primary_color : item.color,
    });
  };

  const low = (field: string) => {
    const value = confidence[field];
    return typeof value === "number" && value > 0 && value < 0.5;
  };

  return (
    <View style={styles.wrap}>
      <FieldLabel text={t("wardrobe.category")} missing={!bucket} checkHint={low("engine_bucket")} />
      <ChipRow values={REVIEW_BUCKETS} selected={bucket} onSelect={selectBucket} lowConfidence={low("engine_bucket")} />

      {subtypes.length ? (
        <>
          <FieldLabel text={t("wardrobe.subtype")} missing={!meta.subcategory} checkHint={low("subcategory")} />
          <ChipRow
            values={subtypes}
            selected={typeof meta.subcategory === "string" ? meta.subcategory : null}
            onSelect={(value) =>
              patchMeta({
                subcategory: value,
                shoe_type: bucket === "shoe" ? value : null,
                bag_type: bucket === "bag" ? value : null,
              })
            }
            lowConfidence={low("subcategory")}
          />
        </>
      ) : null}

      <FieldLabel text={t("wardrobe.color")} missing={!meta.primary_color} checkHint={low("primary_color")} />
      <ChipRow
        values={COLORS}
        selected={typeof meta.primary_color === "string" ? meta.primary_color : item.color}
        onSelect={(value) =>
          patchMeta({
            primary_color: value,
            secondary_colors: (Array.isArray(meta.secondary_colors) ? meta.secondary_colors : []).filter(
              (color) => color !== value,
            ),
          })
        }
        lowConfidence={low("primary_color")}
      />

      <FieldLabel text={t("wardrobe.additionalColors")} />
      <View style={styles.chips}>
        {COLORS.filter((color) => color !== (meta.primary_color || item.color)).map((value) => {
          const selected = Array.isArray(meta.secondary_colors) && meta.secondary_colors.includes(value);
          return (
            <Pressable
              key={`sec-${value}`}
              accessibilityRole="button"
              accessibilityState={{ selected }}
              onPress={() => {
                const current = Array.isArray(meta.secondary_colors) ? [...meta.secondary_colors] : [];
                const next = selected ? current.filter((color) => color !== value) : [...current, value];
                patchMeta({ secondary_colors: next });
              }}
              style={[
                styles.chip,
                {
                  backgroundColor: selected ? colors.blush : colors.surface,
                  borderColor: selected ? colors.blush : colors.border ?? "#ddd",
                },
              ]}
            >
              <AccessibleText variant="sm" colorVariant={selected ? "inverse" : "primary"}>
                {garmentLabel(value, i18n.language)}
              </AccessibleText>
            </Pressable>
          );
        })}
      </View>

      <FieldLabel text={t("wardrobe.material")} missing={!meta.material} checkHint={low("material")} />
      <ChipRow
        values={MATERIALS}
        selected={typeof meta.material === "string" ? meta.material : null}
        onSelect={(value) => patchMeta({ material: value })}
        lowConfidence={low("material")}
      />

      <FieldLabel text={t("wardrobe.pattern")} missing={!meta.pattern} checkHint={low("pattern")} />
      <ChipRow
        values={PATTERNS}
        selected={typeof meta.pattern === "string" ? meta.pattern : null}
        onSelect={(value) => patchMeta({ pattern: value, pattern_detail: value === "animal" ? meta.pattern_detail : null })}
        lowConfidence={low("pattern")}
      />

      {visible.has("pattern_detail") && meta.pattern === "animal" ? (
        <>
          <FieldLabel text={t("wardrobe.patternDetail")} />
          <ChipRow
            values={PATTERN_DETAILS}
            selected={typeof meta.pattern_detail === "string" ? meta.pattern_detail : null}
            onSelect={(value) => patchMeta({ pattern_detail: value })}
          />
        </>
      ) : null}

      {visible.has("color_detail") && Boolean(meta.primary_color) ? (
        <>
          <FieldLabel text={t("wardrobe.colorDetail")} />
          <ChipRow
            values={COLOR_DETAILS.filter((shade) => COLOR_DETAIL_FAMILIES[shade] === meta.primary_color)}
            selected={typeof meta.color_detail === "string" ? meta.color_detail : null}
            onSelect={(value) => patchMeta({ color_detail: value })}
          />
        </>
      ) : null}

      <Pressable onPress={() => setShowAdvanced((current) => !current)} style={styles.more}>
        <AccessibleText variant="sm" colorVariant="secondary">
          {showAdvanced ? t("wardrobe.hideDetails") : t("wardrobe.moreDetails")}
        </AccessibleText>
      </Pressable>

      {showAdvanced ? (
        <>
          <FieldLabel text={t("wardrobe.texture")} />
          <ChipRow values={TEXTURES} selected={typeof meta.texture === "string" ? meta.texture : null}
            onSelect={(value) => patchMeta({ texture: value })} />
          {["top", "outer", "dress"].includes(bucket || "") ? <>
            <FieldLabel text={t("wardrobe.layerRole")} />
            <ChipRow values={LAYER_ROLES} selected={typeof meta.layer_role === "string" ? meta.layer_role : null}
              onSelect={(value) => patchMeta({ layer_role: value })} />
          </> : null}
          {meta.pattern && meta.pattern !== "solid" ? <>
            <FieldLabel text={t("wardrobe.patternScale")} />
            <ChipRow values={PATTERN_SCALES} selected={typeof meta.pattern_scale === "string" ? meta.pattern_scale : null}
              onSelect={(value) => patchMeta({ pattern_scale: value })} />
          </> : null}

          {visible.has("length") && lengths ? (
            <>
              <FieldLabel text={t("wardrobe.length")} missing={!meta.length} checkHint={low("length")} />
              <ChipRow
                values={lengths}
                selected={typeof meta.length === "string" ? meta.length : null}
                onSelect={(value) => patchMeta({ length: value })}
                lowConfidence={low("length")}
              />
            </>
          ) : null}
          {visible.has("sleeve_length") ? (
            <>
              <FieldLabel text={t("wardrobe.sleeve")} missing={!meta.sleeve_length} checkHint={low("sleeve_length")} />
              <ChipRow
                values={SLEEVES}
                selected={typeof meta.sleeve_length === "string" ? meta.sleeve_length : null}
                onSelect={(value) => patchMeta({ sleeve_length: value })}
                lowConfidence={low("sleeve_length")}
              />
            </>
          ) : null}
          {visible.has("neckline") ? (
            <>
              <FieldLabel text={t("wardrobe.neckline")} missing={!meta.neckline} checkHint={low("neckline")} />
              <ChipRow
                values={NECKLINES}
                selected={typeof meta.neckline === "string" ? meta.neckline : null}
                onSelect={(value) => patchMeta({ neckline: value })}
                lowConfidence={low("neckline")}
              />
            </>
          ) : null}
          {visible.has("fit") ? (
            <>
              <FieldLabel text={t("wardrobe.fit")} missing={!meta.fit} />
              <ChipRow
                values={FITS}
                selected={typeof meta.fit === "string" ? meta.fit : null}
                onSelect={(value) => patchMeta({ fit: value })}
              />
            </>
          ) : null}
          {visible.has("heel_category") ? (
            <>
              <FieldLabel text={t("wardrobe.heelType")} missing={!meta.heel_category} />
              <ChipRow
                values={HEEL_CATEGORIES}
                selected={typeof meta.heel_category === "string" ? meta.heel_category : null}
                onSelect={(value) => patchMeta({ heel_category: value })}
              />
            </>
          ) : null}
          <AccessibleTextInput
            label={t("wardrobe.itemName")}
            value={item.name}
            onChangeText={(name) => onChange({ ...item, name })}
          />
        </>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: spacing.sm },
  fieldHead: { gap: 2, alignItems: "flex-end" },
  label: { textAlign: "right", writingDirection: "rtl" },
  chips: { flexDirection: "row-reverse", flexWrap: "wrap", gap: 8 },
  chip: {
    minHeight: 44,
    paddingHorizontal: 14,
    borderRadius: 20,
    borderWidth: 1,
    alignItems: "center",
    justifyContent: "center",
    maxWidth: "100%",
  },
  more: { minHeight: 44, justifyContent: "center", alignItems: "flex-end" },
});
