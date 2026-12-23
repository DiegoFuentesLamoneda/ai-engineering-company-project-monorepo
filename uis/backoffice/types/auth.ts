// Contrato de las cuentas de la API propia (services/api) en TypeScript:
// dominios auth, users y profiles. Ver services/api/README.md.

export type Role = "admin" | "manager" | "user";

/** Nombre y datos de contacto. Todos opcionales: null es "sin dato". */
export interface ProfileFields {
  name: string | null;
  phone: string | null;
  address: string | null;
}

/** ProfileRead: el perfil de quien llama. Sin claves: siempre es el suyo. */
export type Profile = ProfileFields;

/**
 * PUT /profiles/me: solo cambian los campos enviados; uno a null se borra.
 * Partial porque un campo ausente se queda como estaba.
 */
export type ProfileUpdate = Partial<ProfileFields>;

/** POST /auth/login: la respuesta estándar de OAuth2. */
export interface Token {
  access_token: string;
  token_type: "bearer";
  /** Segundos de validez. */
  expires_in: number;
}

/** GET /auth/me: quién soy, con qué rol y mi perfil. */
export interface Me {
  id: string;
  email: string;
  role: Role;
  profile: Profile;
}

/** POST /users (registro): credenciales y, opcionalmente, el perfil inicial. */
export interface RegisterInput extends Partial<ProfileFields> {
  email: string;
  password: string;
}

/** Respuesta de POST /users: solo el ID. La ruta es pública y no repite datos personales. */
export interface UserCreated {
  id: string;
}

/** Respuesta de las rutas que solo confirman (forgot-password, reset-password). */
export interface Message {
  message: string;
}
