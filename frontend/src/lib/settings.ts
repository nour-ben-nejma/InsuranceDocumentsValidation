import { create } from "zustand";
import { persist } from "zustand/middleware";

export const DEFAULT_SETTINGS = {
  agentName: "Ben Nejma Nour",
  agency: "Tunis Centre",
  apiUrl: "http://localhost:8000",
};

export function normalizeApiUrl(raw: string): string {
  const trimmed = raw.trim().replace(/\/+$/, "");
  // Tolère si l'utilisateur saisit directement .../dossiers
  return trimmed.replace(/\/dossiers$/, "");
}

type SettingsState = {
  agentName: string;
  agency: string;
  apiUrl: string;
  saveSettings: (next: Partial<Pick<SettingsState, "agentName" | "agency" | "apiUrl">>) => void;
  resetSettings: () => void;
};

export const useSettingsStore = create<SettingsState>()(
  persist(
    (set) => ({
      ...DEFAULT_SETTINGS,
      saveSettings: (next) =>
        set((state) => ({
          agentName: next.agentName !== undefined ? next.agentName.trim() : state.agentName,
          agency: next.agency !== undefined ? next.agency.trim() : state.agency,
          apiUrl:
            next.apiUrl !== undefined
              ? normalizeApiUrl(next.apiUrl) || DEFAULT_SETTINGS.apiUrl
              : state.apiUrl,
        })),
      resetSettings: () => set({ ...DEFAULT_SETTINGS }),
    }),
    { name: "idv-settings" },
  ),
);

export function getApiBaseUrl(): string {
  if (typeof window === "undefined") return DEFAULT_SETTINGS.apiUrl;
  const current = useSettingsStore.getState().apiUrl;
  return normalizeApiUrl(current) || DEFAULT_SETTINGS.apiUrl;
}

export function getDossiersApiUrl(): string {
  return `${getApiBaseUrl()}/dossiers`;
}
