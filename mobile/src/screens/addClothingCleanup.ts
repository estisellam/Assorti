export type AddClothingStage =
  | "create"
  | "upload_transport"
  | "upload_http_ok"
  | "response_parsed"
  | "review_state";

export function shouldDeleteTemporaryItem(args: {
  createdId: string | null;
  uploadHttpOk: boolean;
  stage: AddClothingStage;
  cleanupIssued?: boolean;
}): boolean {
  if (!args.createdId) {
    return false;
  }
  if (args.cleanupIssued) {
    return false;
  }
  if (args.uploadHttpOk) {
    return false;
  }
  return args.stage === "create" || args.stage === "upload_transport";
}

export function logGarmentUpload(stage: string, extra?: string): void {
  if (typeof __DEV__ !== "undefined" && __DEV__) {
    console.log(`[garment-upload] ${stage}${extra ? ` ${extra}` : ""}`);
  }
}
