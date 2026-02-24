import { create } from "zustand";

type ViewLayer = "business" | "architecture" | "infrastructure";

interface UIState {
  sideNavExpanded: boolean;
  toggleSideNav: () => void;
  viewLayer: ViewLayer;
  setViewLayer: (layer: ViewLayer) => void;
}

export const useUIStore = create<UIState>((set) => ({
  sideNavExpanded: false,
  toggleSideNav: () => set((state) => ({ sideNavExpanded: !state.sideNavExpanded })),
  viewLayer: "business",
  setViewLayer: (layer) => set({ viewLayer: layer }),
}));
