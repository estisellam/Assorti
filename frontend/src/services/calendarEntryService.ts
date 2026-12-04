import { http } from "./http";

export interface CalendarEntry {
  id: string;
  date: string;
  outfit_id: string;
  outfit_name: string;
  thumbnail_path: string | null;
}

export interface CalendarEntryList {
  items: CalendarEntry[];
  total: number;
}

export class CalendarEntryService {
  static async list(year: number, month: number): Promise<CalendarEntryList> {
    const response = await http.get<CalendarEntryList>("/calendar-entries", {
      params: { year, month },
    });
    return response.data;
  }

  static async assign(date: string, outfitId: string): Promise<CalendarEntry> {
    const response = await http.put<CalendarEntry>(`/calendar-entries/${date}`, {
      outfit_id: outfitId,
    });
    return response.data;
  }

  static async clear(date: string): Promise<void> {
    await http.delete(`/calendar-entries/${date}`);
  }
}
