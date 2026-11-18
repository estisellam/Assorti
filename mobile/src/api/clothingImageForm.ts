import { Platform } from "react-native";
import { manipulateAsync, SaveFormat } from "expo-image-manipulator";

export type LocalImageAsset = {
  uri: string;
  mimeType?: string | null;
  fileName?: string | null;
};

function extensionForMime(mimeType: string): string {
  const mime = mimeType.toLowerCase();
  if (mime.includes("png")) {
    return "png";
  }
  if (mime.includes("webp")) {
    return "webp";
  }
  if (mime.includes("heic")) {
    return "heic";
  }
  if (mime.includes("heif")) {
    return "heif";
  }
  return "jpg";
}

export function looksLikeHeicName(fileName: string | null | undefined): boolean {
  const name = (fileName || "").toLowerCase();
  return name.endsWith(".heic") || name.endsWith(".heif");
}

export function clothingImagePart(asset: LocalImageAsset): {
  uri: string;
  name: string;
  type: string;
} {
  const type = (asset.mimeType || "application/octet-stream").split(";")[0].trim() || "application/octet-stream";
  const fromName = asset.fileName?.trim();
  const name =
    fromName && fromName.includes(".")
      ? fromName
      : `item.${extensionForMime(type)}`;
  return { uri: asset.uri, name, type };
}

/** Native UIImage/Bitmap decode + JPEG encode. Never rename HEIC to .jpg without transcoding. */
export async function transcodeClothingImageToJpeg(asset: LocalImageAsset): Promise<LocalImageAsset> {
  const result = await manipulateAsync(
    asset.uri,
    [{ resize: { width: 1280 } }],
    {
      compress: 0.8,
      format: SaveFormat.JPEG,
    },
  );
  return {
    uri: result.uri,
    mimeType: "image/jpeg",
    fileName: "item.jpg",
  };
}

export async function buildClothingImageFormData(asset: LocalImageAsset): Promise<FormData> {
  let uploadAsset = asset;
  if (Platform.OS !== "web") {
    try {
      uploadAsset = await transcodeClothingImageToJpeg(asset);
    } catch {
      uploadAsset = {
        ...asset,
        mimeType: looksLikeHeicName(asset.fileName) ? "image/heic" : asset.mimeType,
      };
    }
  }
  const part = clothingImagePart({
    ...uploadAsset,
    mimeType: uploadAsset.mimeType || "image/jpeg",
    fileName: uploadAsset.fileName || "item.jpg",
  });
  const formData = new FormData();
  if (Platform.OS === "web") {
    const blob = await fetch(part.uri).then((response) => response.blob());
    formData.append("image", blob, part.name);
    return formData;
  }
  formData.append("image", part as unknown as Blob);
  return formData;
}
