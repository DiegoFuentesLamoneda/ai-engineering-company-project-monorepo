"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

interface NavItem {
  href: string;
  label: string;
  /** Descripcion breve, solo visible en la barra lateral. */
  hint: string;
  /** Prefijo de las rutas que lo marcan como activo, si no es el propio href. */
  section?: string;
}

const NAV_ITEMS: NavItem[] = [
  { href: "/", label: "Panel", hint: "Resumen de operaciones" },
  { href: "/candidates", label: "Candidaturas", hint: "Seguimiento del proceso activo" },
  { href: "/incidents", label: "Incidencias", hint: "Gestor de incidencias y análisis CSV" },
  { href: "/suppliers", label: "Proveedores", hint: "Directorio de proveedores externos" },
  {
    href: "/inventory/products",
    label: "Inventario",
    hint: "Stock de equipos y materiales",
    // También en los formularios y el historial de órdenes.
    section: "/inventory",
  },
  // Estos dos se enseñan a todos: quien decide es la API, que da un 403 al resto.
  { href: "/reporting", label: "Reporte semanal", hint: "KPIs por oficina, solo administradores" },
  { href: "/telemetry", label: "Telemetría", hint: "Informe técnico, solo administradores" },
  {
    href: "/account/profile",
    label: "Mi perfil",
    hint: "Tu cuenta y datos de contacto",
    // También en /account/change-password: es parte de la cuenta.
    section: "/account",
  },
];

interface Props {
  /** "vertical" en la barra lateral, "horizontal" en la cabecera movil. */
  orientation?: "vertical" | "horizontal";
}

export default function AppNav({ orientation = "vertical" }: Props) {
  const ruta = usePathname();
  const esVertical = orientation === "vertical";

  return (
    <nav
      aria-label="Secciones del backoffice"
      className={esVertical ? "flex flex-col gap-1" : "flex gap-2 overflow-x-auto"}
    >
      {NAV_ITEMS.map((item) => {
        // "/" solo esta activo en la raiz; el resto tambien en sus subrutas.
        const activo =
          item.href === "/" ? ruta === "/" : ruta.startsWith(item.section ?? item.href);

        return (
          <Link
            key={item.href}
            href={item.href}
            aria-current={activo ? "page" : undefined}
            className={`rounded-md px-3 py-2 text-sm transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-acento-400 ${
              activo
                ? "bg-marca-800 font-semibold text-white"
                : "text-slate-300 hover:bg-marca-800 hover:text-white"
            } ${esVertical ? "" : "whitespace-nowrap"}`}
          >
            {item.label}
            {esVertical && (
              <span className="mt-0.5 block text-xs font-normal text-slate-400">
                {item.hint}
              </span>
            )}
          </Link>
        );
      })}
    </nav>
  );
}
