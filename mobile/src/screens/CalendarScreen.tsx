import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { ActivityIndicator, Alert, Pressable, RefreshControl, ScrollView, StyleSheet, View } from "react-native";

import { useFocusEffect, useNavigation } from "@react-navigation/native";
import type { NativeStackNavigationProp } from "@react-navigation/native-stack";
import type { RootStackParamList } from "../navigation/types";
import { useAccessibility } from "../accessibility";
import { calendarService } from "../api";
import { ApiError } from "../api/client";
import type { CalendarEvent } from "../api/types";
import { AccessibleButton } from "../components/ui/AccessibleButton";
import { AccessibleText } from "../components/ui/AccessibleText";
import { FeedbackToast } from "../components/ui/FeedbackToast";
import { PremiumCard } from "../components/ui/PremiumSurface";
import { ScreenHeader } from "../components/ui/ScreenHeader";
import { garmentLabel } from "../components/wardrobe/garmentLabels";
import { getLocaleDirection } from "../locales";
import { colors, radius, spacing } from "../theme";
import { CalendarEventForm } from "./CalendarEventForm";

export default function CalendarScreen({ hideHeader = false }: { hideHeader?: boolean }) {
  const { t, i18n } = useTranslation();
  const { palette } = useAccessibility();
  const navigation = useNavigation<NativeStackNavigationProp<RootStackParamList>>();
  const [events, setEvents] = useState<CalendarEvent[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showCreate, setShowCreate] = useState(false);
  const [editingEvent, setEditingEvent] = useState<CalendarEvent | null>(null);
  const [toast, setToast] = useState<string | null>(null);
  const [selectedDate, setSelectedDate] = useState(() => toDateKey(new Date()));
  const [visibleMonth, setVisibleMonth] = useState(() => monthStart(new Date()));

  const loadEvents = useCallback(async () => {
    setError(null);
    const response = await calendarService.list();
    setEvents(response.items);
  }, []);

  useEffect(() => {
    (async () => {
      try {
        await loadEvents();
      } catch (err) {
        setError(err instanceof ApiError ? err.message : t("calendar.loadError"));
      } finally {
        setIsLoading(false);
      }
    })();
  }, [loadEvents, t]);

  useFocusEffect(
    useCallback(() => {
      void loadEvents().catch((err) => {
        setError(err instanceof ApiError ? err.message : t("calendar.loadError"));
      });
    }, [loadEvents, t]),
  );

  const onRefresh = useCallback(async () => {
    setIsRefreshing(true);
    try {
      await loadEvents();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t("calendar.loadError"));
    } finally {
      setIsRefreshing(false);
    }
  }, [loadEvents, t]);

  const isRtl = getLocaleDirection(i18n.language) === "rtl";
  const monthLabel = new Intl.DateTimeFormat(i18n.language === "he" ? "he-IL" : "en-US", {
    month: "long",
    year: "numeric",
  }).format(visibleMonth);
  const weekdayLabels = getWeekdayLabels(i18n.language);
  const days = getMonthGrid(visibleMonth);
  const eventsByDay = groupEventsByDay(events);
  const selectedEvents = eventsByDay[selectedDate] ?? [];

  const moveMonth = useCallback((delta: number) => {
    setVisibleMonth((current) => new Date(current.getFullYear(), current.getMonth() + delta, 1));
  }, []);

  const upsertEvent = useCallback((event: CalendarEvent) => {
    setEvents((current) =>
      [event, ...current.filter((entry) => entry.id !== event.id)].sort(
        (a, b) => new Date(a.starts_at).getTime() - new Date(b.starts_at).getTime(),
      ),
    );
  }, []);

  const confirmDelete = useCallback((event: CalendarEvent) => {
    Alert.alert(t("calendar.deleteConfirmTitle"), t("calendar.deleteConfirmBody"), [
      { text: t("common.close"), style: "cancel" },
      {
        text: t("calendar.delete"),
        style: "destructive",
        onPress: () => {
          void calendarService
            .delete(event.id)
            .then(() => {
              setEvents((current) => current.filter((entry) => entry.id !== event.id));
              setToast(t("calendar.deleted"));
            })
            .catch((err) => setError(err instanceof ApiError ? err.message : t("calendar.deleteError")));
        },
      },
    ]);
  }, [t]);

  return (
    <View style={[styles.safe, { backgroundColor: palette.background }]}>
      {hideHeader ? null : <ScreenHeader title={t("calendar.title")} />}
      <View style={styles.header}>
        <AccessibleButton
          accessibilityLabel={t("calendar.create")}
          accessibilityHint={t("calendar.createHint")}
          onPress={() => setShowCreate(true)}
          containerStyle={styles.createButton}
        >
          <AccessibleText variant="sm" colorVariant="inverse" weight="semiBold">
            {t("calendar.create")}
          </AccessibleText>
        </AccessibleButton>
      </View>
      {isLoading ? (
        <View style={styles.centered}>
          <ActivityIndicator size="large" color={colors.button.primary} />
        </View>
      ) : error ? (
        <AccessibleText variant="md" colorVariant="error" style={styles.error}>
          {error}
        </AccessibleText>
      ) : (
        <ScrollView
          refreshControl={<RefreshControl refreshing={isRefreshing} onRefresh={onRefresh} tintColor={colors.blush} />}
          contentContainerStyle={styles.listContent}
        >
          <View style={[styles.monthCard, { backgroundColor: palette.surface, borderColor: palette.border }]}>
            <View style={[styles.monthHeader, { flexDirection: isRtl ? "row-reverse" : "row" }]}>
              <Pressable accessibilityRole="button" accessibilityLabel={t("calendar.monthPrevious")} onPress={() => moveMonth(-1)} style={styles.monthButton}>
                <AccessibleText variant="lg">{isRtl ? "›" : "‹"}</AccessibleText>
              </Pressable>
              <AccessibleText variant="lg" weight="semiBold" style={styles.monthTitle}>
                {monthLabel}
              </AccessibleText>
              <Pressable accessibilityRole="button" accessibilityLabel={t("calendar.monthNext")} onPress={() => moveMonth(1)} style={styles.monthButton}>
                <AccessibleText variant="lg">{isRtl ? "‹" : "›"}</AccessibleText>
              </Pressable>
            </View>
            <View style={[styles.weekRow, { flexDirection: isRtl ? "row-reverse" : "row" }]}>
              {weekdayLabels.map((label) => (
                <AccessibleText key={label} variant="xs" colorVariant="secondary" style={styles.weekday}>
                  {label}
                </AccessibleText>
              ))}
            </View>
            <View style={[styles.daysGrid, { flexDirection: isRtl ? "row-reverse" : "row" }]}>
              {days.map((day) => {
                const key = toDateKey(day.date);
                const inMonth = day.date.getMonth() === visibleMonth.getMonth();
                const isSelected = key === selectedDate;
                const isToday = key === toDateKey(new Date());
                const hasEvents = Boolean(eventsByDay[key]?.length);
                return (
                  <Pressable
                    key={key}
                    accessibilityRole="button"
                    accessibilityState={{ selected: isSelected }}
                    onPress={() => setSelectedDate(key)}
                    style={[
                      styles.dayCell,
                      {
                        backgroundColor: isSelected ? colors.blush : "transparent",
                        borderColor: isToday ? colors.softOlive : "transparent",
                        opacity: inMonth ? 1 : 0.35,
                      },
                    ]}
                  >
                    <AccessibleText variant="sm" colorVariant={isSelected ? "inverse" : "primary"} weight={isToday ? "bold" : "regular"}>
                      {day.date.getDate()}
                    </AccessibleText>
                    {hasEvents ? <View style={[styles.eventDot, { backgroundColor: isSelected ? colors.text.inverse : colors.blush }]} /> : null}
                  </Pressable>
                );
              })}
            </View>
          </View>

          <AccessibleText variant="lg" weight="semiBold" style={styles.selectedTitle}>
            {t("calendar.selectedDayEvents")}
          </AccessibleText>
          {selectedEvents.length > 0 ? (
            selectedEvents.map((item) => (
              <EventCard
                key={item.id}
                item={item}
                onPlan={() => openPlanPrompt(item, i18n.language, navigation)}
                onEdit={() => {
                  setEditingEvent(item);
                  setShowCreate(true);
                }}
                onDelete={() => confirmDelete(item)}
              />
            ))
          ) : (
            <View style={[styles.emptyCard, { borderColor: palette.border }]}>
              <AccessibleText variant="md" colorVariant="secondary" style={styles.empty}>
                {events.length ? t("calendar.noEventsForDay") : t("calendar.empty")}
              </AccessibleText>
            </View>
          )}
        </ScrollView>
      )}
      <CalendarEventForm
        visible={showCreate}
        initialEvent={editingEvent}
        onClose={() => {
          setShowCreate(false);
          setEditingEvent(null);
        }}
        onCreated={(createdEvent) => {
          setShowCreate(false);
          setEditingEvent(null);
          upsertEvent(createdEvent);
          setToast(`${t("calendar.created")}. ${t("calendar.createdAction")}.`);
          void loadEvents();
        }}
      />
      <FeedbackToast message={toast} onDismiss={() => setToast(null)} />
    </View>
  );
}

function monthStart(date: Date): Date {
  return new Date(date.getFullYear(), date.getMonth(), 1);
}

function toDateKey(date: Date): string {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function getMonthGrid(month: Date): Array<{ date: Date }> {
  const first = monthStart(month);
  const start = new Date(first);
  start.setDate(first.getDate() - first.getDay());
  return Array.from({ length: 42 }, (_, index) => {
    const date = new Date(start);
    date.setDate(start.getDate() + index);
    return { date };
  });
}

function getWeekdayLabels(language: string): string[] {
  const locale = language.startsWith("he") ? "he-IL" : "en-US";
  const base = new Date(2026, 1, 1);
  return Array.from({ length: 7 }, (_, index) => {
    const date = new Date(base);
    date.setDate(base.getDate() + index);
    return new Intl.DateTimeFormat(locale, { weekday: "short" }).format(date);
  });
}

function groupEventsByDay(events: CalendarEvent[]): Record<string, CalendarEvent[]> {
  return events.reduce<Record<string, CalendarEvent[]>>((acc, event) => {
    const key = toDateKey(new Date(event.starts_at));
    acc[key] = [...(acc[key] ?? []), event];
    return acc;
  }, {});
}

function openPlanPrompt(
  item: CalendarEvent,
  language: string,
  navigation: NativeStackNavigationProp<RootStackParamList>,
) {
  const isHebrew = language.startsWith("he");
  const when = item.date_label || "";
  const dress = item.dress_code
    ? isHebrew
      ? ` קוד לבוש ${item.dress_code}.`
      : ` Dress code: ${item.dress_code}.`
    : "";
  const place = item.location
    ? isHebrew
      ? ` במקום ${item.location}.`
      : ` Location: ${item.location}.`
    : "";
  const prompt = isHebrew
    ? `יש לי אירוע בשם "${item.title}" ${when}.${dress}${place} תכנני לי לוק.`
    : `I have "${item.title}" ${when}.${dress}${place} Plan a look for it.`;
  navigation.navigate("Tabs", {
    screen: "Chat",
    params: {
      initialPrompt: prompt,
    },
  });
}

function EventCard({
  item,
  onPlan,
  onEdit,
  onDelete,
}: {
  item: CalendarEvent;
  onPlan: () => void;
  onEdit: () => void;
  onDelete: () => void;
}) {
  const { t, i18n } = useTranslation();
  const { palette } = useAccessibility();
  const direction = getLocaleDirection(i18n.language);
  const isRtl = direction === "rtl";
  const eventMeta = [garmentLabel(item.occasion, i18n.language), item.dress_code ? garmentLabel(item.dress_code, i18n.language) : ""]
    .filter(Boolean)
    .join(" · ");
  return (
    <PremiumCard style={styles.card} accessibilityRole="summary">
      <AccessibleText variant="xs" style={{ color: colors.softOlive }}>
        {item.date_label}
      </AccessibleText>
      <AccessibleText variant="lg" weight="semiBold" style={{ textAlign: isRtl ? "right" : "left", writingDirection: direction }}>
        {item.title}
      </AccessibleText>
      <AccessibleText variant="sm" colorVariant="secondary" style={styles.meta}>
        {eventMeta}
      </AccessibleText>
      {item.linked_outfit_name ? (
        <AccessibleText variant="sm" style={{ color: colors.blush, marginTop: 4 }}>
          {item.linked_outfit_name}
        </AccessibleText>
      ) : null}
      {item.notes ? (
        <AccessibleText variant="xs" colorVariant="secondary" style={styles.meta}>
          {item.notes}
        </AccessibleText>
      ) : null}
      <View style={[styles.cardActions, { flexDirection: isRtl ? "row-reverse" : "row" }]}>
        <AccessibleButton
          accessibilityLabel={t("calendar.planLook")}
          accessibilityHint={t("calendar.planLookHint")}
          onPress={onPlan}
          containerStyle={styles.actionButton}
        >
          <AccessibleText variant="sm" colorVariant="inverse" weight="semiBold">
            {t("calendar.planLook")}
          </AccessibleText>
        </AccessibleButton>
        <AccessibleButton
          variant="secondary"
          accessibilityLabel={t("calendar.edit")}
          accessibilityHint={t("calendar.edit")}
          onPress={onEdit}
          containerStyle={styles.actionButton}
        >
          <AccessibleText variant="sm" weight="semiBold">
            {t("calendar.edit")}
          </AccessibleText>
        </AccessibleButton>
        <AccessibleButton
          variant="secondary"
          accessibilityLabel={t("calendar.delete")}
          accessibilityHint={t("calendar.delete")}
          onPress={onDelete}
          containerStyle={styles.actionButton}
        >
          <AccessibleText variant="sm" colorVariant="error" weight="semiBold">
            {t("calendar.delete")}
          </AccessibleText>
        </AccessibleButton>
      </View>
    </PremiumCard>
  );
}

const styles = StyleSheet.create({
  safe: {
    flex: 1,
    backgroundColor: colors.background,
  },
  header: {
    flexDirection: "row-reverse",
    alignItems: "center",
    justifyContent: "flex-start",
    paddingHorizontal: spacing.md,
    paddingVertical: spacing.sm,
    gap: spacing.sm,
  },
  title: {
    textAlign: "right",
    flex: 1,
  },
  createButton: {
    paddingHorizontal: 14,
    minHeight: 44,
  },
  listContent: {
    padding: spacing.md,
    gap: spacing.md,
  },
  monthCard: {
    borderWidth: 1,
    borderRadius: radius.card,
    padding: spacing.md,
    gap: spacing.sm,
  },
  monthHeader: {
    alignItems: "center",
    justifyContent: "space-between",
  },
  monthButton: {
    width: 44,
    height: 44,
    alignItems: "center",
    justifyContent: "center",
  },
  monthTitle: {
    flex: 1,
    textAlign: "center",
  },
  weekRow: {
    gap: 0,
  },
  weekday: {
    width: `${100 / 7}%`,
    textAlign: "center",
  },
  daysGrid: {
    flexWrap: "wrap",
  },
  dayCell: {
    width: `${100 / 7}%`,
    aspectRatio: 1,
    borderWidth: 1,
    alignItems: "center",
    justifyContent: "center",
    gap: 3,
  },
  eventDot: {
    width: 5,
    height: 5,
    borderRadius: 2.5,
  },
  selectedTitle: {
    marginTop: spacing.xs,
  },
  card: {
    borderRadius: radius.card,
    padding: 14,
    marginBottom: 10,
    borderWidth: 1,
    gap: 8,
  },
  cardActions: {
    gap: spacing.sm,
    marginTop: 8,
    flexWrap: "wrap",
  },
  actionButton: {
    flexGrow: 1,
    minWidth: 96,
  },
  meta: {
    marginTop: 4,
    textAlign: "right",
  },
  centered: {
    flex: 1,
    alignItems: "center",
    justifyContent: "center",
  },
  error: {
    padding: spacing.md,
    textAlign: "right",
  },
  empty: {
    textAlign: "center",
  },
  emptyCard: {
    borderWidth: 1,
    borderStyle: "dashed",
    borderRadius: radius.empty,
    padding: spacing.lg,
  },
});
