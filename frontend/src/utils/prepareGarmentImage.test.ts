import { describe, expect, it, vi } from "vitest";
import { prepareGarmentImage } from "./prepareGarmentImage";

describe("prepareGarmentImage", () => {
  it("resizes images above 5 MiB to a bounded JPEG", async () => {
    vi.stubGlobal("createImageBitmap", vi.fn().mockResolvedValue({ width: 3000, height: 2000, close: vi.fn() }));
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue({ drawImage: vi.fn() } as unknown as CanvasRenderingContext2D);
    vi.spyOn(HTMLCanvasElement.prototype, "toBlob").mockImplementation((callback) => callback(new Blob(["small jpeg"], { type: "image/jpeg" })));
    const output = await prepareGarmentImage(new File([new Uint8Array(5 * 1024 * 1024 + 1)], "large.png", { type: "image/png" }));
    expect(output.name).toBe("large.jpg");
    expect(output.type).toBe("image/jpeg");
    expect(output.size).toBeLessThan(5 * 1024 * 1024);
    expect(HTMLCanvasElement.prototype.toBlob).toHaveBeenCalledWith(expect.any(Function), "image/jpeg", 0.8);
    vi.unstubAllGlobals();
  });
});
