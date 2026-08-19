"use client";

import { useEffect } from "react";

export function ServiceWorkerRegister() {
  useEffect(() => {
    if ("serviceWorker" in navigator) {
      navigator.serviceWorker.register("/sw.js").catch(() => {
        // Diamkan -- kegagalan registrasi SW tidak boleh mengganggu penggunaan app biasa.
      });
    }
  }, []);
  return null;
}
