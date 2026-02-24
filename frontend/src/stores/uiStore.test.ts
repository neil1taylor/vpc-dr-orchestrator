import { describe, it, expect, beforeEach } from "vitest";
import { useUIStore } from "../stores/uiStore";

describe("uiStore", () => {
  beforeEach(() => {
    useUIStore.setState({ sideNavExpanded: false, viewLayer: "business" });
  });

  it("initial state: sideNavExpanded=false, viewLayer='business'", () => {
    const state = useUIStore.getState();
    expect(state.sideNavExpanded).toBe(false);
    expect(state.viewLayer).toBe("business");
  });

  it("toggleSideNav toggles state", () => {
    expect(useUIStore.getState().sideNavExpanded).toBe(false);

    useUIStore.getState().toggleSideNav();

    expect(useUIStore.getState().sideNavExpanded).toBe(true);
  });

  it("toggleSideNav twice returns to original", () => {
    expect(useUIStore.getState().sideNavExpanded).toBe(false);

    useUIStore.getState().toggleSideNav();
    useUIStore.getState().toggleSideNav();

    expect(useUIStore.getState().sideNavExpanded).toBe(false);
  });

  it("setViewLayer changes to 'architecture'", () => {
    useUIStore.getState().setViewLayer("architecture");
    expect(useUIStore.getState().viewLayer).toBe("architecture");
  });

  it("setViewLayer changes to 'infrastructure'", () => {
    useUIStore.getState().setViewLayer("infrastructure");
    expect(useUIStore.getState().viewLayer).toBe("infrastructure");
  });

  it("setViewLayer changes back to 'business'", () => {
    useUIStore.getState().setViewLayer("infrastructure");
    expect(useUIStore.getState().viewLayer).toBe("infrastructure");

    useUIStore.getState().setViewLayer("business");
    expect(useUIStore.getState().viewLayer).toBe("business");
  });
});
