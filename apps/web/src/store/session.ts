import { create } from "zustand";
import { persist } from "zustand/middleware";

interface SessionState {
  token: string | null;
  userId: string;
  tenantId: string;
  setSession: (token: string, userId: string, tenantId: string) => void;
  clearSession: () => void;
}

export const useSession = create<SessionState>()(
  persist(
    (set) => ({
      token: null,
      userId: "",
      tenantId: "",
      setSession: (token, userId, tenantId) => set({ token, userId, tenantId }),
      clearSession: () => set({ token: null, userId: "", tenantId: "" }),
    }),
    { name: "rag-ai-first-session" },
  ),
);
