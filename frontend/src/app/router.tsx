import { createBrowserRouter, type RouteObject } from "react-router";

import { AssistantPage } from "../features/assistant/AssistantPage";
import { AppShell } from "./AppShell";
import { NotFound, RouteError } from "./RouteStatus";

/**
 * L'Assistant, écran principal, est dans le paquet initial ; les autres écrans
 * (et Recharts) sont chargés à la première visite.
 */
export const routes: RouteObject[] = [
  {
    path: "/",
    element: <AppShell />,
    errorElement: <RouteError />,
    children: [
      { index: true, element: <AssistantPage /> },
      {
        path: "societes",
        lazy: async () => ({ Component: (await import("../features/companies/CompaniesPage")).CompaniesPage }),
      },
      {
        path: "societes/:code",
        lazy: async () => ({ Component: (await import("../features/companies/CompanyPage")).CompanyPage }),
      },
      {
        path: "comparer",
        lazy: async () => ({ Component: (await import("../features/compare/ComparePage")).ComparePage }),
      },
      {
        path: "recherche",
        lazy: async () => ({ Component: (await import("../features/search/SearchPage")).SearchPage }),
      },
      {
        path: "methode",
        lazy: async () => ({ Component: (await import("../features/method/MethodPage")).MethodPage }),
      },
      { path: "*", element: <NotFound /> },
    ],
  },
];

/** Sous-chemin de publication (ex. /ledgerlens/ sur GitHub Pages), fixé par VITE_BASE au build. */
const basename = import.meta.env.BASE_URL.replace(/\/+$/, "") || undefined;

export const router = createBrowserRouter(routes, { basename });
