"use client";
import { useSyncExternalStore } from "react";

// Cuenta cuantas consultas a la API estan en curso, para mostrar "cargando" sin que cada pantalla lo repita.
let n = 0;
const subs = new Set<() => void>();
const emit = () => subs.forEach((f) => f());
export const busyStart = () => { n += 1; emit(); };
export const busyEnd = () => { n = Math.max(0, n - 1); emit(); };
const subscribe = (f: () => void) => { subs.add(f); return () => { subs.delete(f); }; };
export const useBusyCount = () => useSyncExternalStore(subscribe, () => n, () => 0);
