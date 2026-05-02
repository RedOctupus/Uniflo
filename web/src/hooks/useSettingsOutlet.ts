import { useOutletContext } from "react-router-dom";

export type SettingsOutletContext = {
  toast: (m: string, t?: "ok" | "err" | "info") => void;
};

export function useSettingsOutlet(): SettingsOutletContext {
  const ctx = useOutletContext<SettingsOutletContext | null>();
  if (!ctx) {
    throw new Error("此页面需在「设置」路由内打开");
  }
  return ctx;
}
