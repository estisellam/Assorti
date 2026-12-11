import { http } from "./http";

export type WeatherCondition =
  | "clear"
  | "partly_cloudy"
  | "cloudy"
  | "fog"
  | "rain"
  | "snow"
  | "storm";

export interface Weather {
  available: boolean;
  city: string | null;
  temperature_c: number | null;
  condition: WeatherCondition | null;
}

export async function getWeather(): Promise<Weather> {
  const response = await http.get<Weather>("/weather");
  return response.data;
}
