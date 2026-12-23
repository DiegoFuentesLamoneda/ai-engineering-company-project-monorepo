"use client";

import { useCallback, useEffect, useState, type Dispatch, type SetStateAction } from "react";
import { ApiError } from "@/lib/api";

interface ApiData<T> {
  /** La última respuesta; null hasta que llega la primera y también si falla. */
  data: T | null;
  /** Para cambiar los datos sin volver a pedirlos, como al editar una fila. */
  setData: Dispatch<SetStateAction<T | null>>;
  isLoading: boolean;
  error: string | null;
  /** Repite la petición con los mismos parámetros: el botón «Reintentar». */
  recargar: () => void;
}

/**
 * Pide datos a la API y lleva los tres estados: cargando, error y datos. Es la
 * base de los hooks de cada listado, que solo añaden lo suyo.
 *
 * - Vuelve a pedir cuando cambia el contenido de `params`, aunque sea otro
 *   objeto con los mismos valores. Si la petición no lleva parámetros, null.
 * - Mientras repite la petición conserva los datos anteriores; si falla, los vacía.
 * - Descarta la respuesta que llega tarde: con los filtros ya cambiados, o con
 *   el componente fuera de la pantalla.
 *
 * `pedir` tiene que ser una función estable, como las de lib/api.ts. Escrita en
 * línea sería otra en cada render, y la petición se repetiría sin parar.
 */
export function useApiData<P, T>(pedir: (params: P) => Promise<T>, params: P): ApiData<T> {
  const [data, setData] = useState<T | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  // Cada «Reintentar» suma uno y vuelve a lanzar el efecto.
  const [intento, setIntento] = useState(0);

  // Los objetos se comparan por referencia: la clave compara por contenido.
  const clave = JSON.stringify(params);

  useEffect(() => {
    let cancelado = false;

    async function cargar() {
      setIsLoading(true);
      setError(null);

      try {
        const respuesta = await pedir(JSON.parse(clave) as P);
        if (cancelado) return;
        setData(respuesta);
      } catch (e) {
        if (cancelado) return;
        setError(e instanceof ApiError ? e.message : "Error inesperado.");
        setData(null);
      } finally {
        if (!cancelado) setIsLoading(false);
      }
    }

    cargar();

    return () => {
      cancelado = true;
    };
  }, [pedir, clave, intento]);

  const recargar = useCallback(() => setIntento((n) => n + 1), []);

  return { data, setData, isLoading, error, recargar };
}
