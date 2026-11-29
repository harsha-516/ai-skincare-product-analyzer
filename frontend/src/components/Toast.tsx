import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";

type ToastFn = (text: string) => void;
const ToastContext = createContext<ToastFn>(() => undefined);

/** Wrap the app once; call `useToast()` anywhere to show a 2.6 s message. */
export function ToastProvider({ children }: { children: ReactNode }) {
  const [text, setText] = useState("");
  const [shown, setShown] = useState(false);
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const toast = useCallback<ToastFn>((t) => {
    setText(t);
    setShown(true);
    clearTimeout(timer.current);
    timer.current = setTimeout(() => setShown(false), 2600);
  }, []);
  useEffect(() => () => clearTimeout(timer.current), []);
  const value = useMemo(() => toast, [toast]);
  return (
    <ToastContext.Provider value={value}>
      {children}
      <div className={`toast${shown ? " show" : ""}`} role="status" aria-live="polite">{text}</div>
    </ToastContext.Provider>
  );
}

export const useToast = (): ToastFn => useContext(ToastContext);
