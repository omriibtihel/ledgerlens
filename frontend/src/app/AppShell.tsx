import { useQuery } from "@tanstack/react-query";
import type { ComponentType, SVGProps } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router";

import { cx } from "../components/ui/cx";
import { BookIcon, BuildingIcon, ChartIcon, ChatIcon, Logo, SearchIcon } from "../components/ui/icons";
import { ThemeToggle } from "../components/ui/ThemeToggle";
import { API_URL, DEMO } from "../config";
import { queries } from "../lib/api/queries";

const NAV: { to: string; label: string; icon: ComponentType<SVGProps<SVGSVGElement>> }[] = [
  { to: "/", label: "Assistant", icon: ChatIcon },
  { to: "/societes", label: "Sociétés", icon: BuildingIcon },
  { to: "/comparer", label: "Comparer", icon: ChartIcon },
  { to: "/recherche", label: "Documents", icon: SearchIcon },
  { to: "/methode", label: "Méthode", icon: BookIcon },
];

function ApiStatus() {
  const { isSuccess, isError, isPending } = useQuery(queries.health());
  if (DEMO) {
    return (
      <div className="flex items-center gap-2 text-xs text-muted" role="status">
        <span className="size-2 rounded-full bg-warn" aria-hidden="true" />
        Démo hors ligne
      </div>
    );
  }
  const [dot, text] = isPending
    ? ["bg-line-strong", "Connexion à l'API…"]
    : isSuccess
      ? ["bg-accent", "API connectée"]
      : ["bg-danger", "API injoignable"];
  return (
    <div className="flex items-center gap-2 text-xs text-muted" title={API_URL} role="status">
      <span className={cx("size-2 rounded-full", dot, isError && "animate-pulse")} aria-hidden="true" />
      {text}
    </div>
  );
}

/** Bandeau du mode démo : dit clairement ce que l'on regarde. */
function DemoBanner() {
  return (
    <div className="flex flex-wrap items-center justify-center gap-x-2 gap-y-0.5 border-b border-warn/20 bg-warn-soft px-4 py-1.5 text-center text-xs text-ink-soft">
      <span className="font-medium text-warn">Démo hors ligne</span>
      <span>Sociétés fictives, réponses enregistrées depuis l'API réelle.</span>
      <Link to="/methode" className="font-medium text-ink underline decoration-line-strong underline-offset-2 hover:decoration-ink">
        Comment ça marche
      </Link>
    </div>
  );
}

function NavItems({ compact }: { compact?: boolean }) {
  return NAV.map(({ to, label, icon: Icon }) => (
    <NavLink
      key={to}
      to={to}
      end={to === "/"}
      title={compact ? label : undefined}
      className={({ isActive }) =>
        cx(
          "flex items-center gap-2.5 rounded-lg text-sm font-medium transition-colors",
          compact ? "p-2" : "px-3 py-2",
          isActive ? "bg-surface text-ink shadow-xs ring-1 ring-line" : "text-muted hover:bg-sunken hover:text-ink",
        )
      }
    >
      <Icon className="size-4" />
      <span className={cx(compact && "sr-only")}>{label}</span>
    </NavLink>
  ));
}

export function AppShell() {
  const { pathname } = useLocation();
  const fullBleed = pathname === "/";
  return (
    <div className="flex h-dvh flex-col">
      {DEMO && <DemoBanner />}
      <div className="flex min-h-0 flex-1 flex-col lg:flex-row">
        <aside className="hidden w-60 shrink-0 flex-col border-r border-line px-4 py-5 lg:flex">
          <NavLink to="/" className="flex items-center gap-2.5 px-2">
            <Logo />
            <span className="font-serif text-lg tracking-tight text-ink">LedgerLens</span>
          </NavLink>
          <nav aria-label="Navigation principale" className="mt-8 flex flex-col gap-1">
            <NavItems />
          </nav>
          <div className="mt-auto space-y-4 px-2">
            <ApiStatus />
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs text-muted">Thème</span>
              <ThemeToggle />
            </div>
            <p className="text-xs leading-relaxed text-muted">
              Chiffres tirés des états financiers publiés à la BVMT. Aucun conseil d'investissement.
            </p>
          </div>
        </aside>

        <header className="flex items-center justify-between gap-2 border-b border-line px-3 py-2 lg:hidden">
          <NavLink to="/" className="flex shrink-0 items-center gap-2" aria-label="LedgerLens, accueil">
            <Logo className="size-7" />
          </NavLink>
          <nav aria-label="Navigation principale" className="flex gap-0.5">
            <NavItems compact />
          </nav>
          <ThemeToggle />
        </header>

        <main className={cx("min-h-0 flex-1", fullBleed ? "overflow-hidden" : "overflow-y-auto")}>
          {fullBleed ? (
            <Outlet />
          ) : (
            <div className="mx-auto max-w-6xl px-5 py-8 sm:px-6 sm:py-10">
              <Outlet />
            </div>
          )}
        </main>
      </div>
    </div>
  );
}
