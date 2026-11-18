import { Image, StyleSheet, View } from "react-native";
import { useTranslation } from "react-i18next";

const ADELE_AVATAR = require("../../../assets/adele/avatar.png");

type AdeleAvatarProps = {
  size?: number;
};

export function AdeleAvatar({ size = 36 }: AdeleAvatarProps) {
  const { t } = useTranslation();
  return (
    <View style={[styles.ring, { width: size + 4, height: size + 4, borderRadius: (size + 4) / 2 }]}>
      <Image
        source={ADELE_AVATAR}
        style={{ width: size, height: size, borderRadius: size / 2 }}
        accessibilityIgnoresInvertColors
        accessible
        accessibilityRole="image"
        accessibilityLabel={t("chat.title")}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  ring: {
    borderWidth: 1,
    borderColor: "rgba(233, 201, 207, 0.45)",
    alignItems: "center",
    justifyContent: "center",
    overflow: "hidden",
    backgroundColor: "#171717",
  },
});
