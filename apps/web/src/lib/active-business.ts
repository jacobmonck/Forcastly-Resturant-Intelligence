"use client";

import { create } from "zustand";
import { persist, createJSONStorage } from "zustand/middleware";

import type { UUID } from "@/types/api";

interface ActiveBusinessState {
  activeBusinessId: UUID | null;
  setActiveBusinessId: (id: UUID | null) => void;
}

/**
 * Persisted across reloads. Business-scoped queries depend on `activeBusinessId`,
 * so a switch invalidates them naturally via TanStack Query's key matching.
 */
export const useActiveBusinessStore = create<ActiveBusinessState>()(
  persist(
    (set) => ({
      activeBusinessId: null,
      setActiveBusinessId: (id) => set({ activeBusinessId: id }),
    }),
    {
      name: "ri.active-business",
      storage: createJSONStorage(() => {
        const ls =
          typeof window !== "undefined" ? window.localStorage : undefined;
        if (ls && typeof ls.setItem === "function") {
          return ls;
        }
        return {
          getItem: () => null,
          setItem: () => undefined,
          removeItem: () => undefined,
        };
      }),
    },
  ),
);

export const useActiveBusinessId = () =>
  useActiveBusinessStore((s) => s.activeBusinessId);
