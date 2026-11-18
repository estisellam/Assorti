import { Image, type ImageProps } from "expo-image";
import { useEffect, useState } from "react";
import { StyleSheet, View } from "react-native";

import { apiClient } from "../../api/client";
import { getApiBaseUrl, resolveMediaUrl } from "../../api/config";
import { mediaRequestHeaders } from "../../api/mediaSecurity";
import { AccessibleText } from "./AccessibleText";
import { colors } from "../../theme/colors";

export type CachedRemoteImageProps = Omit<ImageProps, "source"> & {
  /** Relative `/uploads/...` path or absolute URL. */
  path?: string | null;
  /** Optional absolute URL override. */
  uri?: string | null;
  alt: string;
  fallbackLabel?: string;
};

export function CachedRemoteImage({
  path,
  uri,
  alt,
  fallbackLabel,
  style,
  accessibilityLabel,
  ...rest
}: CachedRemoteImageProps) {
  const resolvedUri = uri ?? resolveMediaUrl(path, getApiBaseUrl());
  const label = accessibilityLabel ?? alt;
  const [failed, setFailed] = useState(false);
  const [token, setToken] = useState<string | null>(apiClient.getToken());

  useEffect(() => {
    setToken(apiClient.getToken());
  }, [resolvedUri]);

  if (!resolvedUri || failed) {
    return (
      <View
        style={[styles.placeholder, style]}
        accessibilityRole="image"
        accessibilityLabel={label}
      >
        <AccessibleText variant="sm" colorVariant="secondary">
          {fallbackLabel ?? alt.slice(0, 2)}
        </AccessibleText>
      </View>
    );
  }

  return (
    <Image
      {...rest}
      source={{
        uri: resolvedUri,
        headers: mediaRequestHeaders(resolvedUri, getApiBaseUrl(), token),
      }}
      style={style}
      contentFit="cover"
      cachePolicy="memory-disk"
      transition={150}
      onError={() => setFailed(true)}
      accessible
      accessibilityRole="image"
      accessibilityLabel={label}
    />
  );
}

const styles = StyleSheet.create({
  placeholder: {
    backgroundColor: colors.button.secondary,
    alignItems: "center",
    justifyContent: "center",
  },
});
