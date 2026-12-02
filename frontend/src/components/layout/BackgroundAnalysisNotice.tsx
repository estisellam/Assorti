import axios from "axios";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { useToast } from "../../contexts/ToastContext";
import {
  analysisStillRunning,
  batchStillRunning,
  clearBatchJob,
  finishGarmentAnalysis,
  readBackgroundWork,
  settleBatchJob,
  subscribeBackgroundWork,
  trackBatchJob,
} from "../../services/backgroundAnalysis";
import { BatchUploadService } from "../../services/batchUploadService";
import { ClothingService } from "../../services/clothingItemService";
import { routes } from "../../routes/paths";
import { ClassifyingStatus } from "../wardrobe/ClassifyingStatus";
import styles from "./BackgroundAnalysisNotice.module.css";

const POLL_MS = 4000;

/**
 * Keeps watching garment and batch classification after the user leaves the photo.
 * The server job is already off the request, so this only follows it from any page.
 */
export function BackgroundAnalysisNotice() {
  const { t } = useTranslation();
  const { showToast } = useToast();
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    let stopped = false;
    let timer = 0;
    let ticking = false;

    const schedule = (delay: number) => {
      if (stopped) {
        return;
      }
      window.clearTimeout(timer);
      timer = window.setTimeout(() => {
        void tick();
      }, delay);
    };

    const tick = async () => {
      if (stopped || ticking) {
        return;
      }
      ticking = true;
      const work = readBackgroundWork();
      const runningItems = work.itemIds.length > 0;
      const runningBatch = Boolean(work.batchJobId);
      setNotice(
        runningItems || runningBatch
          ? runningBatch && !runningItems
            ? t("wardrobe.findingPieces")
            : t("wardrobe.classifyingPhoto")
          : null,
      );

      try {
        for (const itemId of work.itemIds) {
          try {
            const item = await ClothingService.get(itemId);
            if (analysisStillRunning(item.analysis_status)) {
              continue;
            }
            finishGarmentAnalysis(itemId);
            if (item.analysis_status === "failed") {
              showToast(t("wardrobe.classifyFailed"), "error");
            } else {
              showToast(t("wardrobe.classified"));
            }
          } catch (error) {
            if (axios.isAxiosError(error) && error.response?.status === 404) {
              finishGarmentAnalysis(itemId);
            }
            // A dropped connection should not forget the job. The next poll tries again.
          }
        }

        if (work.batchJobId) {
          try {
            const job = await BatchUploadService.get(work.batchJobId);
            if (batchStillRunning(job.status)) {
              trackBatchJob(job);
            } else if (job.status === "failed" || job.failure) {
              clearBatchJob();
              showToast(job.message || t("wardrobe.batchFailed"), "error");
            } else {
              settleBatchJob(job);
              showToast(job.message || t("wardrobe.batchFound"));
            }
          } catch {
            // Keep the saved job id and try again.
          }
        }
      } finally {
        ticking = false;
        const latest = readBackgroundWork();
        if (!stopped && (latest.itemIds.length > 0 || latest.batchJobId)) {
          schedule(POLL_MS);
        }
      }
    };

    const unsubscribe = subscribeBackgroundWork(() => {
      schedule(0);
    });
    schedule(0);

    return () => {
      stopped = true;
      window.clearTimeout(timer);
      unsubscribe();
    };
  }, [showToast]);

  if (!notice) {
    return null;
  }

  return (
    <Link className={styles.notice} to={routes.wardrobe}>
      <ClassifyingStatus message={notice ?? undefined} />
    </Link>
  );
}
