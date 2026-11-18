import { useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import {
  ActivityIndicator,
  KeyboardAvoidingView,
  Platform,
  ScrollView,
  StyleSheet,
  View,
} from "react-native";

import { useAccessibility } from "../accessibility";
import { useAuth } from "../auth/AuthContext";
import { ApiError } from "../api/client";
import { authValidationErrors, validateAuthForm, type AuthField, type AuthFieldErrors } from "../api/authValidation";
import { AccessibleButton } from "../components/ui/AccessibleButton";
import { AccessibleText } from "../components/ui/AccessibleText";
import { AccessibleTextInput } from "../components/ui/AccessibleTextInput";
import { BrandLogo } from "../components/ui/BrandLogo";
import { colors } from "../theme/colors";
import { useSafeAreaInsets } from "react-native-safe-area-context";

export default function LoginScreen() {
  const { t } = useTranslation();
  const { palette } = useAccessibility();
  const insets = useSafeAreaInsets();
  const { login, register, sessionNotice } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [isRegisterMode, setIsRegisterMode] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const submitting = useRef(false);
  const [fieldErrors, setFieldErrors] = useState<AuthFieldErrors>({});
  const editField = (field: AuthField, value: string) => {
    ({ email: setEmail, password: setPassword, display_name: setDisplayName })[field](value);
    setFieldErrors((previous) => ({ ...previous, [field]: undefined }));
    setError(null);
  };
  const fieldError = (field: AuthField) => fieldErrors[field] ? (
    <AccessibleText variant="sm" colorVariant="error" accessibilityRole="alert" accessibilityLiveRegion="polite" style={styles.fieldError}>
      {t(fieldErrors[field]!)}
    </AccessibleText>
  ) : null;

  const handleSubmit = async () => {
    if (submitting.current) {
      return;
    }
    setError(null);
    const validation = validateAuthForm({ email, password, display_name: displayName }, isRegisterMode);
    setFieldErrors(validation);
    if (Object.keys(validation).length) return;
    submitting.current = true;
    setIsSubmitting(true);
    try {
      if (isRegisterMode) {
        await register({ email: email.trim(), password, display_name: displayName.trim() });
      } else {
        await login({ email: email.trim(), password });
      }
    } catch (err) {
      if (err instanceof ApiError && err.code === "REGISTRATION_SIGN_IN_REQUIRED") setIsRegisterMode(false);
      const fields = err instanceof ApiError && err.status === 422
        ? authValidationErrors(err.validationIssues, isRegisterMode) : {};
      setFieldErrors(fields);
      setError(Object.keys(fields).length ? null : err instanceof ApiError ? err.message : t("auth.genericError"));
    } finally {
      submitting.current = false;
      setIsSubmitting(false);
    }
  };

  return (
    <View style={[styles.safe, { backgroundColor: palette.background }]}>
      <KeyboardAvoidingView
        behavior={Platform.OS === "ios" ? "padding" : undefined}
        style={styles.flex}
      >
        <ScrollView
          contentContainerStyle={[
            styles.content,
            { paddingTop: insets.top + 24, paddingBottom: insets.bottom + 24 },
          ]}
          keyboardShouldPersistTaps="handled"
        >
          <BrandLogo subtitle={t("auth.subtitle")} />

          {isRegisterMode ? (
            <>
              <AccessibleTextInput
                value={displayName}
                onChangeText={(value) => editField("display_name", value)}
                editable={!isSubmitting}
                hint={fieldErrors.display_name ? t(fieldErrors.display_name) : undefined}
                placeholder={t("auth.displayName")}
                label={t("auth.displayName")}
                style={styles.input}
              />
              {fieldError("display_name")}
            </>
          ) : null}

          <AccessibleTextInput
            value={email}
            onChangeText={(value) => editField("email", value)}
            editable={!isSubmitting}
            autoCorrect={false}
            hint={fieldErrors.email ? t(fieldErrors.email) : undefined}
            placeholder={t("auth.email")}
            label={t("auth.email")}
            autoCapitalize="none"
            keyboardType="email-address"
            autoComplete="email"
            textAlign="left"
            style={styles.input}
          />
          {fieldError("email")}
          <AccessibleTextInput
            value={password}
            onChangeText={(value) => editField("password", value)}
            editable={!isSubmitting}
            autoCapitalize="none"
            autoCorrect={false}
            hint={fieldErrors.password ? t(fieldErrors.password) : undefined}
            placeholder={t("auth.password")}
            label={t("auth.password")}
            secureTextEntry
            style={styles.input}
          />

          {fieldError("password")}
          {error || sessionNotice ? (
            <AccessibleText variant="sm" colorVariant="error" accessibilityRole="alert" accessibilityLiveRegion="polite" style={styles.error}>
              {error || (sessionNotice ? t(sessionNotice) : "")}
            </AccessibleText>
          ) : null}

          <AccessibleButton
            accessibilityLabel={isRegisterMode ? t("auth.register") : t("auth.login")}
            accessibilityHint={t("auth.submitHint")}
            onPress={handleSubmit}
            disabled={isSubmitting}
            containerStyle={styles.submit}
          >
            {isSubmitting ? (
              <ActivityIndicator color={colors.text.inverse} />
            ) : (
              <AccessibleText variant="md" colorVariant="inverse" weight="semiBold">
                {isRegisterMode ? t("auth.register") : t("auth.login")}
              </AccessibleText>
            )}
          </AccessibleButton>

          <AccessibleButton
            variant="secondary"
            accessibilityLabel={
              isRegisterMode ? t("auth.switchToLogin") : t("auth.switchToRegister")
            }
            accessibilityHint={t("auth.switchHint")}
            disabled={isSubmitting}
            onPress={() => {
              if (submitting.current) return;
              setIsRegisterMode((value) => !value);
              setError(null);
              setFieldErrors({});
            }}
            containerStyle={styles.switch}
          >
            <AccessibleText variant="sm" weight="medium">
              {isRegisterMode ? t("auth.switchToLogin") : t("auth.switchToRegister")}
            </AccessibleText>
          </AccessibleButton>
        </ScrollView>
      </KeyboardAvoidingView>
    </View>
  );
}

const styles = StyleSheet.create({
  safe: {
    flex: 1,
    backgroundColor: colors.background,
  },
  flex: {
    flex: 1,
  },
  content: {
    flexGrow: 1,
    paddingHorizontal: 24,
    justifyContent: "center",
    width: "100%",
    maxWidth: 440,
    alignSelf: "center",
  },
  input: {
    borderWidth: 1,
    borderRadius: 10,
    paddingHorizontal: 14,
    paddingVertical: 12,
    marginBottom: 12,
  },
  fieldError: {
    marginTop: -8,
    marginBottom: 12,
  },
  error: {
    marginBottom: 8,
  },
  submit: {
    marginTop: 8,
  },
  switch: {
    marginTop: 12,
  },
});
