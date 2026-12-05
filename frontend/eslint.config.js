import js from "@eslint/js";
import globals from "globals";
import reactHooks from "eslint-plugin-react-hooks";
import tseslint from "typescript-eslint";

export default tseslint.config(
  { ignores: ["dist/", "src/api/schema.d.ts", "eslint.config.js"] },
  js.configs.recommended,
  ...tseslint.configs.strictTypeChecked,
  ...tseslint.configs.stylisticTypeChecked,
  {
    languageOptions: {
      ecmaVersion: 2022,
      globals: globals.browser,
      parserOptions: {
        projectService: true,
        tsconfigRootDir: import.meta.dirname,
      },
    },
  },
  {
    plugins: { "react-hooks": reactHooks },
    rules: {
      // Q6.1: hook discipline is enforced, not just documented.
      "react-hooks/rules-of-hooks": "error",
      "react-hooks/exhaustive-deps": "error",
      // Q6.2: the typed openapi-fetch client is the ONLY HTTP path (ARCH §5.1).
      // A stray `fetch`/XHR/axios import fails lint instead of rotting the rule.
      "no-restricted-globals": [
        "error",
        {
          name: "fetch",
          message:
            'Bare fetch is banned outside api/client.ts — import { api } from "@/api/client" (ARCH §5.1).',
        },
        {
          name: "XMLHttpRequest",
          message:
            'Bare XHR is banned outside api/client.ts — import { api } from "@/api/client" (ARCH §5.1).',
        },
      ],
      "no-restricted-imports": [
        "error",
        {
          name: "axios",
          message:
            'HTTP goes through the typed client only — import { api } from "@/api/client" (ARCH §5.1).',
        },
        {
          name: "node-fetch",
          message:
            'HTTP goes through the typed client only — import { api } from "@/api/client" (ARCH §5.1).',
        },
      ],
      "@typescript-eslint/no-unused-vars": [
        "error",
        { argsIgnorePattern: "^_", varsIgnorePattern: "^_" },
      ],
    },
  },
);
