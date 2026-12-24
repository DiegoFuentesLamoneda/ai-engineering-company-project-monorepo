"use client";

import { useCallback, useMemo } from "react";
import Link from "next/link";
import IncidentRow from "@/components/IncidentRow";
import LoadError from "@/components/LoadError";
import { useIncidentFilters } from "@/hooks/useIncidentFilters";
import { useIncidents } from "@/hooks/useIncidents";
import { SLA_BREACH_CATEGORY } from "@/lib/labels";
import type { IncidentListItem, IncidentManagerStatus } from "@/types/incident-manager";

const CLASE_CABECERA = "sticky top-0 z-10 bg-marca-800 px-4 py-3 font-medium";

interface Props {
  /** Se llama cuando la API confirma un cambio de estado, no cuando lo rechaza. */
  onEstadoCambiado?: () => void;
}

export function IncidentListLoading() {
  return (
    <p role="status" className="py-12 text-center text-sm text-slate-400">
      Cargando incidencias…
    </p>
  );
}

export default function IncidentManagerList({ onEstadoCambiado }: Props) {
  const filtros = useIncidentFilters();
  const { incidents, isLoading, error, recargar, cambiarEstado } = useIncidents(filtros);
  const hayFiltros = Object.values(filtros).some(Boolean);

  const cambiarYAvisar = useCallback(
    async (incident: IncidentListItem, destino: IncidentManagerStatus) => {
      await cambiarEstado(incident, destino);
      onEstadoCambiado?.();
    },
    [cambiarEstado, onEstadoCambiado],
  );

  // Al filtrar, este componente se pinta una vez más con las incidencias de
  // antes, justo antes de pasar a «Cargando…»: useMemo evita construir miles de
  // filas que van a desaparecer. Al cambiar un estado la lista sí es otra, y ahí
  // quien ahorra es el memo de IncidentRow. Medido en CACHING_REPORT.md.
  const filas = useMemo(
    () =>
      incidents.map((incident) => (
        <IncidentRow key={incident.id} incident={incident} onCambiar={cambiarYAvisar} />
      )),
    [incidents, cambiarYAvisar],
  );

  if (isLoading) return <IncidentListLoading />;

  if (error) {
    return <LoadError titulo="No se han podido cargar las incidencias" detalle={error} onRetry={recargar} />;
  }

  if (incidents.length === 0) {
    return (
      <div className="rounded-lg border border-dashed border-marca-700 py-12 text-center text-sm text-slate-400">
        {hayFiltros ? (
          <>
            <p>Ninguna incidencia coincide con los filtros.</p>
            <Link
              href="/incidents"
              scroll={false}
              className="mt-3 inline-block text-acento-400 underline underline-offset-4 hover:text-acento-300"
            >
              Limpiar filtros
            </Link>
          </>
        ) : (
          <>
            <p>Todavía no hay incidencias registradas.</p>
            <Link
              href="/incidents/new"
              className="mt-3 inline-block text-acento-400 underline underline-offset-4 hover:text-acento-300"
            >
              Registrar la primera
            </Link>
          </>
        )}
      </div>
    );
  }

  const criticas = incidents.filter((i) => i.category === SLA_BREACH_CATEGORY).length;

  return (
    <>
      <p className="mb-3 text-sm text-slate-400">
        {incidents.length} {incidents.length === 1 ? "incidencia" : "incidencias"}, la más reciente
        primero
        {criticas > 0 && (
          <span className="text-red-300">
            {" "}
            · {criticas} por incumplimiento de SLA
          </span>
        )}
      </p>

      {/* Como en proveedores: en escritorio solo hace scroll la tabla. */}
      <div className="overflow-x-auto rounded-lg border border-marca-800 bg-marca-900 shadow-sm md:max-h-[calc(100vh-22rem)] md:overflow-y-auto">
        <table className="w-full border-collapse text-sm">
          <thead className="text-left text-slate-200">
            <tr>
              <th className={CLASE_CABECERA}>Incidencia</th>
              <th className={CLASE_CABECERA}>Categoría</th>
              <th className={CLASE_CABECERA}>Quién la reporta</th>
              <th className={CLASE_CABECERA}>Sede</th>
              <th className={CLASE_CABECERA}>Registrada</th>
              <th className={CLASE_CABECERA}>Estado</th>
            </tr>
          </thead>
          <tbody>{filas}</tbody>
        </table>
      </div>
    </>
  );
}
