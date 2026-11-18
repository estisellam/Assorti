import { Image, ImageProps, StyleSheet } from "react-native";

export interface AccessibleImageProps extends ImageProps {
  /** Required Hebrew description for informative images. */
  alt: string;
  /** When true, image is hidden from assistive technology. */
  decorative?: boolean;
  /** Optional override; defaults to `alt`. */
  accessibilityLabel?: string;
}

export function AccessibleImage({
  alt,
  decorative = false,
  accessible,
  accessibilityLabel,
  importantForAccessibility,
  accessibilityElementsHidden,
  ...rest
}: AccessibleImageProps) {
  if (decorative) {
    return (
      <Image
        accessible={false}
        accessibilityElementsHidden
        importantForAccessibility="no"
        accessibilityLabel={undefined}
        {...rest}
      />
    );
  }

  const label = accessibilityLabel ?? alt;
  if (!label.trim()) {
    throw new Error(
      "AccessibleImage requires a non-empty Hebrew alt text for informative images.",
    );
  }

  return (
    <Image
      accessible={accessible ?? true}
      accessibilityRole="image"
      accessibilityLabel={label}
      importantForAccessibility={importantForAccessibility ?? "yes"}
      style={[styles.image, rest.style]}
      {...rest}
    />
  );
}

const styles = StyleSheet.create({
  image: {
    resizeMode: "cover",
  },
});
