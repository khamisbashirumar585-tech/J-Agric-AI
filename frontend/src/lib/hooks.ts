import { useCallback, useEffect, useState } from "react";
import { api, errorMessage } from "./api";
import type { Lga, Ward } from "./types";

export function useLgas() {
  const [lgas, setLgas] = useState<Lga[]>([]);
  const [error, setError] = useState("");
  useEffect(() => {
    api.publicGet<Lga[]>("/locations/lgas").then(setLgas).catch((caught) => setError(errorMessage(caught, "Could not load Local Government Areas.")));
  }, []);
  return { lgas, error };
}

export function useWards(lgaId: string) {
  const [wards, setWards] = useState<Ward[]>([]);
  const [error, setError] = useState("");
  useEffect(() => {
    setWards([]);
    setError("");
    if (!lgaId) return;
    let cancelled = false;
    api.publicGet<Ward[]>(`/locations/lgas/${lgaId}/wards`)
      .then((data) => !cancelled && setWards(data))
      .catch((caught) => !cancelled && setError(errorMessage(caught, "Could not load wards.")));
    return () => {
      cancelled = true;
    };
  }, [lgaId]);
  return { wards, error };
}

/** Loads data on mount and whenever `deps` change, with loading/error state and a manual reload. */
export function useLoad<T>(loader: () => Promise<T>, deps: unknown[]) {
  const [data, setData] = useState<T | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [tick, setTick] = useState(0);
  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError("");
    loader()
      .then((result) => !cancelled && setData(result))
      .catch((caught) => !cancelled && setError(errorMessage(caught)))
      .finally(() => !cancelled && setLoading(false));
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, tick]);
  const reload = useCallback(() => setTick((value) => value + 1), []);
  return { data, loading, error, reload, setData };
}
