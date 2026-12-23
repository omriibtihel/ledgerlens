import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from "react";

import type { Source } from "../../lib/api/types";
import { Drawer } from "../ui/Drawer";
import { SourceDetails } from "./SourceDetails";

export interface SourceRequest {
  source: Source;
  /** Titre du panneau, ex. « Source [2] » ou le libellé du poste. */
  title: string;
  subtitle?: string;
  company?: string;
  fiscalYear?: number;
}

interface SourcePanelApi {
  openSource: (request: SourceRequest) => void;
  current: SourceRequest | null;
}

const SourcePanelContext = createContext<SourcePanelApi | null>(null);

/** Un seul panneau Source pour toute l'application : n'importe quel écran peut l'ouvrir. */
export function SourcePanelProvider({ children }: { children: ReactNode }) {
  const [current, setCurrent] = useState<SourceRequest | null>(null);
  const close = useCallback(() => setCurrent(null), []);
  const api = useMemo(() => ({ openSource: setCurrent, current }), [current]);
  return (
    <SourcePanelContext.Provider value={api}>
      {children}
      <Drawer open={current !== null} onClose={close} title={current?.title ?? ""} subtitle={current?.subtitle}>
        {current && <SourceDetails source={current.source} company={current.company} fiscalYear={current.fiscalYear} />}
      </Drawer>
    </SourcePanelContext.Provider>
  );
}

// eslint-disable-next-line react-refresh/only-export-components -- le hook va avec son fournisseur
export function useSourcePanel(): SourcePanelApi {
  const ctx = useContext(SourcePanelContext);
  if (!ctx) throw new Error("useSourcePanel doit être utilisé sous <SourcePanelProvider>");
  return ctx;
}
