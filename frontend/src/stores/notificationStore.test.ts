import { describe, it, expect, beforeEach } from "vitest";
import { useNotificationStore } from "../stores/notificationStore";

describe("notificationStore", () => {
  beforeEach(() => {
    useNotificationStore.setState({ notifications: [] });
  });

  it("initial state has empty notifications", () => {
    const state = useNotificationStore.getState();
    expect(state.notifications).toEqual([]);
  });

  it("addNotification adds with auto-generated id", () => {
    useNotificationStore
      .getState()
      .addNotification({ kind: "success", title: "Saved" });

    const { notifications } = useNotificationStore.getState();
    expect(notifications).toHaveLength(1);
    expect(notifications[0].kind).toBe("success");
    expect(notifications[0].title).toBe("Saved");
    expect(notifications[0].id).toBeDefined();
    expect(typeof notifications[0].id).toBe("string");
  });

  it("addNotification multiple adds in order", () => {
    const store = useNotificationStore.getState();
    store.addNotification({ kind: "info", title: "First" });
    store.addNotification({ kind: "warning", title: "Second" });
    store.addNotification({ kind: "error", title: "Third" });

    const { notifications } = useNotificationStore.getState();
    expect(notifications).toHaveLength(3);
    expect(notifications[0].title).toBe("First");
    expect(notifications[1].title).toBe("Second");
    expect(notifications[2].title).toBe("Third");
  });

  it("removeNotification removes by id", () => {
    useNotificationStore
      .getState()
      .addNotification({ kind: "info", title: "Keep" });
    useNotificationStore
      .getState()
      .addNotification({ kind: "error", title: "Remove" });

    const { notifications } = useNotificationStore.getState();
    expect(notifications).toHaveLength(2);

    const idToRemove = notifications[1].id;
    useNotificationStore.getState().removeNotification(idToRemove);

    const updated = useNotificationStore.getState().notifications;
    expect(updated).toHaveLength(1);
    expect(updated[0].title).toBe("Keep");
  });

  it("removeNotification with nonexistent id does nothing", () => {
    useNotificationStore
      .getState()
      .addNotification({ kind: "info", title: "Stays" });

    useNotificationStore.getState().removeNotification("nonexistent-id");

    const { notifications } = useNotificationStore.getState();
    expect(notifications).toHaveLength(1);
    expect(notifications[0].title).toBe("Stays");
  });

  it("clearAll empties notifications", () => {
    const store = useNotificationStore.getState();
    store.addNotification({ kind: "info", title: "One" });
    store.addNotification({ kind: "warning", title: "Two" });
    store.addNotification({ kind: "error", title: "Three" });

    expect(useNotificationStore.getState().notifications).toHaveLength(3);

    useNotificationStore.getState().clearAll();

    expect(useNotificationStore.getState().notifications).toEqual([]);
  });
});
