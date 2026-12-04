// Typed API client (ARCH §5.1, TODO 5.3). The ONLY place the editor talks to
// the server: every request/response is compile-checked against the schema
// generated from the FastAPI models — never hand-duplicated types, never
// bare `fetch` elsewhere in the app.
import createClient from "openapi-fetch";

import type { paths } from "./schema";

export const api = createClient<paths>({ baseUrl: "" });

export type ApiClient = typeof api;
