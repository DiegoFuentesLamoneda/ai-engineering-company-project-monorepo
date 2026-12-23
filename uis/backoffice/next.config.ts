import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Para el navegador, localhost y 127.0.0.1 son origenes distintos aunque
  // apunten a la misma maquina: la politica del mismo origen compara el texto
  // del host, no la IP a la que resuelve. Next bloquea por defecto sus
  // recursos de desarrollo desde un origen que no sea el suyo, asi que
  // entrando por 127.0.0.1 el WebSocket de HMR y los chunks quedan
  // bloqueados, la pagina nunca se hidrata y los componentes se quedan
  // colgados en su estado de carga: sin error visible, porque la peticion a
  // la API ni siquiera llega a hacerse.
  //
  // Solo afecta a `next dev`. En produccion no tiene ningun efecto.
  allowedDevOrigins: ["127.0.0.1"],

  // Proxy hacia la API de Nexova cuando el backoffice corre en Docker.
  //
  // El navegador no puede llamar a http://api:8000: "api" es el nombre del
  // servicio en la red interna de Docker y solo lo resuelven los
  // contenedores. Así que el navegador llama a /nexova-api/... en el propio
  // backoffice (NEXT_PUBLIC_NEXOVA_API_URL=/nexova-api) y es el servidor de
  // Next, que sí está dentro de la red, quien reenvía la petición a la API
  // por nombre de servicio. De paso, la petición es del mismo origen: no
  // hay CORS, y en producción la API no necesita estar expuesta a internet.
  //
  // Sin NEXOVA_API_INTERNAL_URL (el `npm run dev` de siempre, fuera de
  // Docker) no hay proxy: el navegador sigue llamando a la URL completa de
  // NEXT_PUBLIC_NEXOVA_API_URL. En un build de producción, la lista se
  // calcula al construir: la variable tiene que estar presente en ese momento.
  //
  // Next guarda en memoria el cuerpo de las peticiones que pasan por su
  // proxy, y por defecto lo corta en 10 MB: un CSV de incidencias más
  // grande llegaría truncado a la API. El límite es el mismo que el de la
  // API (DEFAULT_MAX_UPLOAD_MB en services/api/app/config.py), pensado para
  // la exportación de producción (~150 MB). Ojo: mientras dura la subida,
  // ese cuerpo ocupa memoria en el servidor de Next.
  experimental: {
    proxyClientMaxBodySize: "200mb",
  },
  async rewrites() {
    const api = process.env.NEXOVA_API_INTERNAL_URL;
    if (!api) return [];
    return [{ source: "/nexova-api/:path*", destination: `${api}/:path*` }];
  },
};

export default nextConfig;
