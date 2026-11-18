import { useTranslation } from "react-i18next";
import { Pressable, ScrollView, StyleSheet, View } from "react-native";

import { useAccessibility } from "../../accessibility";
import { expandHitSlop } from "../../accessibility/hitSlop";
import { getLocaleDirection } from "../../locales";
import { AccessibleText } from "../ui/AccessibleText";
import { categoryTranslationKey } from "./categoryLabels";

type CategoryTabsProps = {
  categories: Array<{ id: string | null; name: string; slug?: string | null }>;
  selectedId: string | null;
  onSelect: (categoryId: string | null) => void;
};

const CHIP_HEIGHT = 44;

export function CategoryTabs({ categories, selectedId, onSelect }: CategoryTabsProps) {
  const { t, i18n } = useTranslation();
  const { palette, getInteractiveHighlightStyle, preferences } = useAccessibility();
  const direction = getLocaleDirection(i18n.language);

  return (
    <View style={styles.bar}>
      <ScrollView
        horizontal
        showsHorizontalScrollIndicator={false}
        style={styles.scroller}
        contentContainerStyle={[styles.row, { flexDirection: direction === "rtl" ? "row-reverse" : "row" }]}
        accessibilityRole="tablist"
      >
        {categories.map((category) => {
          const selected = category.id === selectedId;
          const key = categoryTranslationKey(category.name, category.slug);
          const label = key ? t(key) : category.name;
          return (
            <Pressable
              key={category.id ?? "all"}
              accessibilityRole="tab"
              accessibilityState={{ selected }}
              accessibilityLabel={t("wardrobe.categoryTab", { name: label })}
              accessibilityHint={t("wardrobe.categoryTabHint")}
              onPress={() => onSelect(category.id)}
              hitSlop={expandHitSlop(undefined, CHIP_HEIGHT)}
              style={({ pressed }) => [
                styles.tab,
                {
                  backgroundColor: selected ? palette.button.primary : palette.button.secondary,
                  borderColor: selected ? palette.button.primary : palette.border,
                },
                preferences.highlightInteractive ? getInteractiveHighlightStyle() : null,
                pressed ? styles.tabPressed : null,
              ]}
            >
              <AccessibleText
                variant="sm"
                weight={selected ? "semiBold" : "regular"}
                colorVariant={selected ? "inverse" : "primary"}
                style={[styles.tabLabel, { writingDirection: direction }]}
              >
                {label}
              </AccessibleText>
            </Pressable>
          );
        })}
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  bar: {
    flexGrow: 0,
    flexShrink: 0,
    height: 54,
  },
  scroller: {
    flexGrow: 0,
    height: 54,
  },
  row: {
    alignItems: "center",
    gap: 8,
    paddingHorizontal: 16,
    paddingVertical: 8,
  },
  tab: {
    height: CHIP_HEIGHT,
    minHeight: CHIP_HEIGHT,
    maxHeight: CHIP_HEIGHT,
    paddingHorizontal: 14,
    borderRadius: 20,
    borderWidth: 1,
    alignItems: "center",
    justifyContent: "center",
    alignSelf: "center",
  },
  tabLabel: {
    textAlign: "center",
  },
  tabPressed: {
    opacity: 0.88,
  },
});
