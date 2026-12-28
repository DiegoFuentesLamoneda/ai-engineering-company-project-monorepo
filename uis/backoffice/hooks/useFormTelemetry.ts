"use client";

import { useEffect, useId } from "react";
import { lastSessionEnd } from "@/lib/session";
import {
  abandonForm,
  formChanged,
  formCompleted,
  formFailed,
  type FormId,
} from "@/lib/telemetry-forms";

/**
 * Sigue un formulario: cuándo se empieza y si se deja a medias.
 *
 * - `onChange` va en el <form>: los cambios de sus campos suben hasta él.
 * - `failed()` y `completed()`, donde el formulario sabe cómo acabó el envío.
 *
 * Tras `completed()`, volver a escribir en el mismo formulario cuenta como
 * empezar otro: los de inventario se quedan abiertos para la siguiente orden.
 */
export function useFormTelemetry(formId: FormId) {
  const key = useId();

  useEffect(
    () => () => abandonForm(key, lastSessionEnd() === "ended" ? "session_expired" : "navigation"),
    [key],
  );

  return {
    onChange: () => formChanged(key, formId),
    failed: () => formFailed(key),
    completed: () => formCompleted(key),
  };
}
