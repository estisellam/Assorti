import axios from "axios";
import { describe, expect, it } from "vitest";

import { getApiErrorMessage } from "./http";

describe("getApiErrorMessage", () => {
  it("explains a dropped connection without the raw transport wording", () => {
    const error = new axios.AxiosError("Network Error");
    expect(getApiErrorMessage(error)).toBe(
      "We couldn't reach Assortie. Check your connection and try again.",
    );
  });

  it("keeps a message the server actually sent", () => {
    const error = new axios.AxiosError("Request failed");
    error.response = {
      data: { error: { message: "That email is already in use." } },
      status: 409,
      statusText: "Conflict",
      headers: {},
      config: { headers: {} } as never,
    };
    expect(getApiErrorMessage(error)).toBe("That email is already in use.");
  });
});
