import { afterEach, describe, expect, it } from "vitest";

import {
  analysisStillRunning,
  clearBatchJob,
  finishGarmentAnalysis,
  readBackgroundWork,
  settleBatchJob,
  trackBatchJob,
  trackGarmentAnalysis,
} from "./backgroundAnalysis";
import type { BatchJob } from "./batchUploadService";

const job = {
  id: "job-1",
  status: "processing",
  message: "Finding items…",
  stage: "finding",
  current: 0,
  total: 0,
  failure: null,
  original_path: null,
  items: [],
} satisfies BatchJob;

afterEach(() => {
  sessionStorage.clear();
  clearBatchJob();
});

describe("background analysis", () => {
  it("keeps a garment job after the photo screen is gone", () => {
    trackGarmentAnalysis("item-1");
    trackGarmentAnalysis("item-1");
    expect(readBackgroundWork().itemIds).toEqual(["item-1"]);
    expect(analysisStillRunning("analyzing")).toBe(true);
    finishGarmentAnalysis("item-1");
    expect(readBackgroundWork().itemIds).toEqual([]);
  });

  it("keeps a finished batch photo so it can be reopened", () => {
    trackBatchJob(job);
    settleBatchJob({ ...job, status: "ready", message: "Found 2 pieces." });
    const saved = readBackgroundWork();
    expect(saved.batchJobId).toBeNull();
    expect(saved.batchJob?.status).toBe("ready");
  });
});
