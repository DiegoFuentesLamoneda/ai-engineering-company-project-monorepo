interface Props {
  titulo: string;
  detalle: string;
  onRetry: () => void;
}

/**
 * El aviso que sustituye a un listado o a un formulario cuando su carga falla.
 * «Reintentar» repite la petición: suele ser el `recargar` de su hook.
 */
export default function LoadError({ titulo, detalle, onRetry }: Props) {
  return (
    <div role="alert" className="rounded-lg border border-red-800 bg-red-950 p-4 text-sm text-red-100">
      <p className="font-medium">{titulo}</p>
      <p className="mt-1">{detalle}</p>
      <button
        type="button"
        onClick={onRetry}
        className="mt-3 rounded-md border border-red-400 px-3 py-1.5 text-sm font-medium text-red-50 transition-colors hover:bg-red-900 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-acento-400"
      >
        Reintentar
      </button>
    </div>
  );
}
