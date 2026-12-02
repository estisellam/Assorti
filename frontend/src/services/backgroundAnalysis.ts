import type { BatchJob } from "./batchUploadService";

const STORAGE_KEY = "assortie.background-analysis";

export interface BackgroundWork {
  itemIds: string[];
  batchJobId: string | null;
  batchJob: BatchJob | null;
}

const EMPTY: BackgroundWork = { itemIds: [], batchJobId: null, batchJob: null };
const listeners = new Set<() => void>();

function read(): BackgroundWork {
  try {
    const raw = sessionStorage.getItem(STORAGE_KEY);
    if (!raw) {
      return { ...EMPTY, itemIds: [] };
    }
    const parsed = JSON.parse(raw) as Partial<BackgroundWork>;
    return {
      itemIds: Array.isArray(parsed.itemIds) ? parsed.itemIds.filter((id) => typeof id === "string") : [],
      batchJobId: typeof parsed.batchJobId === "string" ? parsed.batchJobId : null,
      batchJob: parsed.batchJob ?? null,
    };
  } catch {
    return { ...EMPTY, itemIds: [] };
  }
}

function write(next: BackgroundWork): void {
  try {
    sessionStorage.setItem(STORAGE_KEY, JSON.stringify(next));
  } catch {
    // Private mode can reject storage. Listeners still see the in-memory copy below.
  }
  listeners.forEach((listener) => listener());
}

export function readBackgroundWork(): BackgroundWork {
  return read();
}

export function subscribeBackgroundWork(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function trackGarmentAnalysis(itemId: string): void {
  const current = readBackgroundWork();
  if (current.itemIds.includes(itemId)) {
    return;
  }
  write({ ...current, itemIds: [...current.itemIds, itemId] });
}

export function finishGarmentAnalysis(itemId: string): void {
  const current = readBackgroundWork();
  write({ ...current, itemIds: current.itemIds.filter((id) => id !== itemId) });
}

export function trackBatchJob(job: BatchJob): void {
  const current = readBackgroundWork();
  write({ ...current, batchJobId: job.id, batchJob: job });
}

export function clearBatchJob(): void {
  const current = readBackgroundWork();
  write({ ...current, batchJobId: null, batchJob: null });
}

/** Stop polling, but keep the finished job so the dialog can reopen it. */
export function settleBatchJob(job: BatchJob): void {
  const current = readBackgroundWork();
  write({ ...current, batchJobId: null, batchJob: job });
}

export function analysisStillRunning(status: string | null | undefined): boolean {
  return status === "queued" || status === "analyzing" || status === "uploading";
}

export function batchStillRunning(status: string | null | undefined): boolean {
  return status === "queued" || status === "processing";
}
