import "./index.css";

import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { RouterProvider } from "react-router";

import { AppProviders } from "./app/providers";
import { router } from "./app/router";
import { DEMO } from "./config";

const root = document.getElementById("root");
if (!root) throw new Error("élément #root introuvable dans index.html");

// Démo hors ligne : fetch est remplacé avant la première requête. Le module et ses
// données ne sont chargés (et inclus dans le build) que si VITE_DEMO=true.
if (DEMO) {
  const { installDemo } = await import("./demo/install");
  await installDemo();
}

createRoot(root).render(
  <StrictMode>
    <AppProviders>
      <RouterProvider router={router} />
    </AppProviders>
  </StrictMode>,
);
