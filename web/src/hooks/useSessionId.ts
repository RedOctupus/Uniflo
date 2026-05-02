import { useMemo } from "react";

const KEY = "uniflo.chatSessionId";

export function useSessionId(): string {
  return useMemo(() => {
    try {
      let id = sessionStorage.getItem(KEY);
      if (!id) {
        id = crypto.randomUUID();
        sessionStorage.setItem(KEY, id);
      }
      return id;
    } catch {
      return "web-session";
    }
  }, []);
}
