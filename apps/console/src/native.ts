import { useEffect, useState } from "react";

type Plugin = { [name: string]: (...args: unknown[]) => Promise<unknown> };

function plugins(): Record<string, Plugin> | null {
  const cap = (window as unknown as { Capacitor?: { isNativePlatform?: () => boolean; Plugins?: Record<string, Plugin> } }).Capacitor;
  if (!cap?.isNativePlatform?.()) return null;
  return cap.Plugins || {};
}

export function nativeActive(): boolean {
  return plugins() !== null;
}

export function useOffline(): boolean {
  const [offline, setOffline] = useState(false);
  useEffect(() => {
    const update = () => setOffline(typeof navigator !== "undefined" && navigator.onLine === false);
    update();
    window.addEventListener("online", update);
    window.addEventListener("offline", update);
    return () => {
      window.removeEventListener("online", update);
      window.removeEventListener("offline", update);
    };
  }, []);
  return offline;
}

export function usePullToRefresh(): void {
  useEffect(() => {
    if (!nativeActive()) return;
    let start = 0;
    const begin = (event: TouchEvent) => { start = event.touches[0]?.clientY || 0; };
    const end = (event: TouchEvent) => {
      const y = event.changedTouches[0]?.clientY || 0;
      if (window.scrollY <= 0 && y - start > 80) window.location.reload();
    };
    window.addEventListener("touchstart", begin, { passive: true });
    window.addEventListener("touchend", end);
    return () => {
      window.removeEventListener("touchstart", begin);
      window.removeEventListener("touchend", end);
    };
  }, []);
}

export async function unlockSession(): Promise<void> {
  const available = plugins();
  if (!available?.BiometricAuth) return;
  await available.BiometricAuth.authenticate({ reason: "Unlock Adversa" });
}

export async function shareText(text: string): Promise<void> {
  const available = plugins();
  if (available?.Share) {
    await available.Share.share({ title: "Adversa report", text, dialogTitle: "Share report" });
    return;
  }
  if (navigator.share) await navigator.share({ title: "Adversa report", text });
}

export async function prepareFindingAlerts(): Promise<void> {
  const available = plugins();
  if (!available?.PushNotifications) return;
  await available.PushNotifications.requestPermissions();
}
