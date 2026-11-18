import { Ionicons } from "@expo/vector-icons";
import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import {
  Modal,
  Pressable,
  ScrollView,
  StyleSheet,
  View,
} from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";

import { useAccessibility } from "../accessibility";
import { calendarService, outfitService } from "../api";
import { ApiError } from "../api/client";
import type { CalendarEvent, OutfitResponse } from "../api/types";
import { AccessibleButton } from "../components/ui/AccessibleButton";
import { AccessibleText } from "../components/ui/AccessibleText";
import { AccessibleTextInput } from "../components/ui/AccessibleTextInput";
import { garmentLabel } from "../components/wardrobe/garmentLabels";
import { getLocaleDirection } from "../locales";
import { radius, spacing } from "../theme";
import { colors } from "../theme/colors";

const OCCASIONS = ["Everyday", "Work", "Evening", "Formal", "Travel", "Weekend"] as const;
const DRESS_CODES = ["Casual", "Smart Casual", "Business", "Cocktail", "Black Tie", "Creative"] as const;

type CalendarEventFormProps = {
  visible: boolean;
  onClose: () => void;
  onCreated: (event: CalendarEvent) => void;
  initialEvent?: CalendarEvent | null;
};

function todayIsoDate(): string {
  const now = new Date();
  const month = String(now.getMonth() + 1).padStart(2, "0");
  const day = String(now.getDate()).padStart(2, "0");
  return `${now.getFullYear()}-${month}-${day}`;
}

export function CalendarEventForm({ visible, onClose, onCreated, initialEvent = null }: CalendarEventFormProps) {
  const { t, i18n } = useTranslation();
  const { palette } = useAccessibility();
  const insets = useSafeAreaInsets();
  const [title, setTitle] = useState("");
  const [date, setDate] = useState(todayIsoDate());
  const [time, setTime] = useState("19:00");
  const [includeTime, setIncludeTime] = useState(false);
  const [occasion, setOccasion] = useState<string>(OCCASIONS[0]);
  const [location, setLocation] = useState("");
  const [dressCode, setDressCode] = useState<string | null>(null);
  const [notes, setNotes] = useState("");
  const [outfitId, setOutfitId] = useState<string | null>(null);
  const [outfits, setOutfits] = useState<OutfitResponse[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [isSaving, setIsSaving] = useState(false);
  const isRtl = getLocaleDirection(i18n.language) === "rtl";
  const textAlign = isRtl ? "right" : "left";
  const writingDirection = isRtl ? "rtl" : "ltr";

  useEffect(() => {
    if (!visible) {
      return;
    }
    if (initialEvent) {
      const startsAt = new Date(initialEvent.starts_at);
      const month = String(startsAt.getMonth() + 1).padStart(2, "0");
      const day = String(startsAt.getDate()).padStart(2, "0");
      const hours = String(startsAt.getHours()).padStart(2, "0");
      const minutes = String(startsAt.getMinutes()).padStart(2, "0");
      setTitle(initialEvent.title);
      setDate(`${startsAt.getFullYear()}-${month}-${day}`);
      setTime(`${hours}:${minutes}`);
      setIncludeTime(!initialEvent.all_day);
      setOccasion(initialEvent.occasion);
      setLocation(initialEvent.location ?? "");
      setDressCode(initialEvent.dress_code ?? null);
      setNotes(initialEvent.notes ?? "");
      setOutfitId(initialEvent.outfit_id ?? null);
      setError(null);
    }
    void outfitService.list().then((response) => setOutfits(response.items)).catch(() => {
      setOutfits([]);
    });
  }, [initialEvent, visible]);

  const reset = useCallback(() => {
    setTitle("");
    setDate(todayIsoDate());
    setTime("19:00");
    setIncludeTime(false);
    setOccasion(OCCASIONS[0]);
    setLocation("");
    setDressCode(null);
    setNotes("");
    setOutfitId(null);
    setError(null);
  }, []);

  const handleClose = useCallback(() => {
    reset();
    onClose();
  }, [onClose, reset]);

  const handleSave = useCallback(async () => {
    const trimmedTitle = title.trim();
    if (!trimmedTitle) {
      setError(t("calendar.titleRequired"));
      return;
    }
    if (!occasion) {
      setError(t("calendar.occasionRequired"));
      return;
    }
    const [year, month, day] = date.split("-").map(Number);
    if (!year || !month || !day) {
      setError(t("calendar.dateInvalid"));
      return;
    }
    const allDay = !includeTime;
    let startsAt: Date;
    if (allDay) {
      startsAt = new Date(year, month - 1, day, 12, 0);
    } else {
      const [hour, minute] = time.split(":").map(Number);
      startsAt = new Date(year, month - 1, day, hour || 0, minute || 0);
    }

    setIsSaving(true);
    setError(null);
    try {
      const payload = {
        title: trimmedTitle,
        starts_at: startsAt.toISOString(),
        all_day: allDay,
        occasion,
        location: location.trim() || null,
        dress_code: dressCode,
        notes: notes.trim() || null,
        outfit_id: outfitId,
      };
      const created = initialEvent
        ? await calendarService.update(initialEvent.id, payload)
        : await calendarService.create(payload);
      reset();
      onCreated(created);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t("calendar.saveError"));
    } finally {
      setIsSaving(false);
    }
  }, [
    date,
    dressCode,
    includeTime,
    location,
    notes,
    occasion,
    onCreated,
    outfitId,
    reset,
    t,
    time,
    title,
    initialEvent,
  ]);

  return (
    <Modal visible={visible} animationType="slide" onRequestClose={handleClose}>
      <View
        style={[
          styles.safe,
          {
            backgroundColor: palette.background,
            paddingTop: insets.top + 8,
            paddingBottom: insets.bottom,
          },
        ]}
      >
        <View style={[styles.header, { flexDirection: isRtl ? "row-reverse" : "row" }]}>
          <Pressable
            onPress={handleClose}
            accessibilityRole="button"
            accessibilityLabel={t("common.back")}
            accessibilityHint={t("accessibility.backHint")}
            hitSlop={12}
            style={styles.headerButton}
          >
            <Ionicons name={isRtl ? "chevron-forward" : "chevron-back"} size={24} color={colors.blush} />
          </Pressable>
          <AccessibleText variant="xl" weight="bold" style={[styles.headerTitle, { textAlign }]}>
            {initialEvent ? t("calendar.editTitle") : t("calendar.createTitle")}
          </AccessibleText>
          <Pressable
            onPress={handleClose}
            accessibilityRole="button"
            accessibilityLabel={t("common.close")}
            hitSlop={12}
            style={styles.headerButton}
          >
            <Ionicons name="close" size={22} color={palette.text.primary} />
          </Pressable>
        </View>
        <ScrollView contentContainerStyle={styles.form}>
          <AccessibleTextInput
            label={t("calendar.fieldTitle")}
            value={title}
            onChangeText={setTitle}
            placeholder={t("calendar.fieldTitle")}
            style={[styles.input, { borderColor: palette.border, color: palette.text.primary, writingDirection }]}
            textAlign={textAlign}
          />
          <AccessibleTextInput
            label={t("calendar.fieldDate")}
            value={date}
            onChangeText={setDate}
            placeholder="YYYY-MM-DD"
            style={[styles.input, { borderColor: palette.border, color: palette.text.primary, writingDirection }]}
            textAlign={textAlign}
          />
          <Pressable
            accessibilityRole="checkbox"
            accessibilityState={{ checked: includeTime }}
            accessibilityLabel={t("calendar.includeTime")}
            onPress={() => setIncludeTime((value) => !value)}
            style={[styles.checkRow, { flexDirection: isRtl ? "row-reverse" : "row" }]}
          >
            <AccessibleText variant="sm">
              {includeTime ? "☑" : "☐"} {t("calendar.includeTime")}
            </AccessibleText>
          </Pressable>
          {includeTime ? (
            <AccessibleTextInput
              label={t("calendar.fieldTime")}
              value={time}
              onChangeText={setTime}
              placeholder="HH:MM"
              style={[styles.input, { borderColor: palette.border, color: palette.text.primary, writingDirection }]}
              textAlign={textAlign}
            />
          ) : null}

          <AccessibleText variant="sm" weight="medium" style={[styles.label, { textAlign }]}>
            {t("calendar.fieldOccasion")}
          </AccessibleText>
          <View style={[styles.chipRow, { flexDirection: isRtl ? "row-reverse" : "row" }]}>
            {OCCASIONS.map((option) => (
              <Pressable
                key={option}
                accessibilityRole="button"
                accessibilityState={{ selected: occasion === option }}
                onPress={() => setOccasion(option)}
                style={[
                  styles.chip,
                  {
                    backgroundColor: occasion === option ? colors.button.primary : palette.surface,
                    borderColor: palette.border,
                  },
                ]}
              >
                <AccessibleText
                  variant="xs"
                  colorVariant={occasion === option ? "inverse" : "primary"}
                >
                  {garmentLabel(option, i18n.language)}
                </AccessibleText>
              </Pressable>
            ))}
          </View>

          <AccessibleTextInput
            label={t("calendar.fieldLocation")}
            value={location}
            onChangeText={setLocation}
            placeholder={t("calendar.fieldLocation")}
            style={[styles.input, { borderColor: palette.border, color: palette.text.primary, writingDirection }]}
            textAlign={textAlign}
          />

          <AccessibleText variant="sm" weight="medium" style={[styles.label, { textAlign }]}>
            {t("calendar.fieldDressCode")}
          </AccessibleText>
          <View style={[styles.chipRow, { flexDirection: isRtl ? "row-reverse" : "row" }]}>
            <Pressable
              onPress={() => setDressCode(null)}
              style={[
                styles.chip,
                {
                  backgroundColor: dressCode === null ? colors.button.primary : palette.surface,
                  borderColor: palette.border,
                },
              ]}
            >
              <AccessibleText variant="xs" colorVariant={dressCode === null ? "inverse" : "primary"}>
                {t("calendar.noDressCode")}
              </AccessibleText>
            </Pressable>
            {DRESS_CODES.map((option) => (
              <Pressable
                key={option}
                onPress={() => setDressCode(option)}
                style={[
                  styles.chip,
                  {
                    backgroundColor: dressCode === option ? colors.button.primary : palette.surface,
                    borderColor: palette.border,
                  },
                ]}
              >
                <AccessibleText
                  variant="xs"
                  colorVariant={dressCode === option ? "inverse" : "primary"}
                >
                  {garmentLabel(option, i18n.language)}
                </AccessibleText>
              </Pressable>
            ))}
          </View>

          <AccessibleText variant="sm" weight="medium" style={[styles.label, { textAlign }]}>
            {t("calendar.fieldOutfit")}
          </AccessibleText>
          <View style={[styles.chipRow, { flexDirection: isRtl ? "row-reverse" : "row" }]}>
            <Pressable
              onPress={() => setOutfitId(null)}
              style={[
                styles.chip,
                {
                  backgroundColor: outfitId === null ? colors.button.primary : palette.surface,
                  borderColor: palette.border,
                },
              ]}
            >
              <AccessibleText variant="xs" colorVariant={outfitId === null ? "inverse" : "primary"}>
                {t("calendar.noOutfit")}
              </AccessibleText>
            </Pressable>
            {outfits.map((outfit) => (
              <Pressable
                key={outfit.id}
                onPress={() => setOutfitId(outfit.id)}
                style={[
                  styles.chip,
                  {
                    backgroundColor: outfitId === outfit.id ? colors.button.primary : palette.surface,
                    borderColor: palette.border,
                  },
                ]}
              >
                <AccessibleText
                  variant="xs"
                  colorVariant={outfitId === outfit.id ? "inverse" : "primary"}
                >
                  {outfit.name}
                </AccessibleText>
              </Pressable>
            ))}
          </View>

          <AccessibleTextInput
            label={t("calendar.fieldNotes")}
            value={notes}
            onChangeText={setNotes}
            placeholder={t("calendar.fieldNotes")}
            multiline
            style={[styles.notes, { borderColor: palette.border, color: palette.text.primary, writingDirection }]}
            textAlign={textAlign}
          />

          {error ? (
            <AccessibleText variant="sm" colorVariant="error" style={[styles.label, { textAlign }]}>
              {error}
            </AccessibleText>
          ) : null}

          <View style={[styles.footer, { flexDirection: isRtl ? "row-reverse" : "row" }]}>
            <AccessibleButton
              variant="secondary"
              accessibilityLabel={t("calendar.cancel")}
              accessibilityHint={t("calendar.cancel")}
              onPress={handleClose}
              containerStyle={styles.footerButton}
            >
              <AccessibleText variant="md" weight="medium">
                {t("calendar.cancel")}
              </AccessibleText>
            </AccessibleButton>
            <AccessibleButton
              accessibilityLabel={t("calendar.save")}
              accessibilityHint={t("calendar.saveHint")}
              onPress={() => void handleSave()}
              disabled={isSaving}
              containerStyle={styles.footerButton}
            >
              <AccessibleText variant="md" colorVariant="inverse" weight="semiBold">
                {isSaving ? t("common.loading") : t("calendar.save")}
              </AccessibleText>
            </AccessibleButton>
          </View>
        </ScrollView>
      </View>
    </Modal>
  );
}

const styles = StyleSheet.create({
  safe: {
    flex: 1,
  },
  header: {
    justifyContent: "space-between",
    alignItems: "center",
    paddingHorizontal: spacing.md,
    minHeight: 52,
    gap: spacing.sm,
  },
  headerTitle: {
    flex: 1,
  },
  headerButton: {
    width: 44,
    height: 44,
    alignItems: "center",
    justifyContent: "center",
  },
  footer: {
    gap: spacing.sm,
    marginTop: spacing.md,
  },
  footerButton: {
    flex: 1,
  },
  form: {
    padding: spacing.md,
    gap: spacing.sm,
    paddingBottom: spacing.xl,
  },
  input: {
    borderWidth: 1,
    borderRadius: radius.control,
    paddingHorizontal: 14,
    paddingVertical: 12,
  },
  notes: {
    borderWidth: 1,
    borderRadius: radius.control,
    paddingHorizontal: 14,
    paddingVertical: 12,
    minHeight: 96,
  },
  label: {
    marginTop: spacing.sm,
  },
  chipRow: {
    flexWrap: "wrap",
    gap: spacing.sm,
  },
  chip: {
    borderWidth: 1,
    borderRadius: radius.pill,
    paddingHorizontal: 12,
    paddingVertical: 10,
    minHeight: 44,
    justifyContent: "center",
  },
  checkRow: {
    minHeight: 44,
    justifyContent: "center",
    alignItems: "flex-end",
  },
});
