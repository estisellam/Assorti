import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";

import { Toast, type ToastVariant } from "../components/common/Toast";

const SUCCESS_TOAST_MS = 1800;
const ERROR_TOAST_MS = 4200;

interface ToastContextValue {
  showToast: (message: string, variant?: ToastVariant) => void;
}

interface ActiveToast {
  message: string;
  variant: ToastVariant;
}

const ToastContext = createContext<ToastContextValue | null>(null);

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toast, setToast] = useState<ActiveToast | null>(null);
  const timeoutRef = useRef<number | null>(null);

  const dismiss = useCallback(() => {
    if (timeoutRef.current) {
      window.clearTimeout(timeoutRef.current);
      timeoutRef.current = null;
    }
    setToast(null);
  }, []);

  const showToast = useCallback((message: string, variant: ToastVariant = "success") => {
    if (timeoutRef.current) {
      window.clearTimeout(timeoutRef.current);
    }
    setToast({ message, variant });
    const duration = variant === "error" ? ERROR_TOAST_MS : SUCCESS_TOAST_MS;
    timeoutRef.current = window.setTimeout(() => {
      setToast(null);
      timeoutRef.current = null;
    }, duration);
  }, []);

  useEffect(
    () => () => {
      if (timeoutRef.current) {
        window.clearTimeout(timeoutRef.current);
      }
    },
    [],
  );

  return (
    <ToastContext.Provider value={{ showToast }}>
      {children}
      {toast ? <Toast message={toast.message} onDismiss={dismiss} variant={toast.variant} /> : null}
    </ToastContext.Provider>
  );
}

export function useToast(): ToastContextValue {
  const context = useContext(ToastContext);

  if (!context) {
    throw new Error("useToast must be used within a ToastProvider.");
  }

  return context;
}
