import type { ReactNode } from "react";

import type { Source } from "../../lib/api/types";
import { basisLabel, methodLabel, pdfPageUrl, scaleLabel } from "../../lib/format";
import { cx } from "../ui/cx";
import { DocumentIcon, ExternalIcon } from "../ui/icons";
import { Badge } from "../ui/primitives";

function Row({ term, children }: { term: string; children: ReactNode }) {
  return (
    <div className="grid grid-cols-[8.5rem_1fr] gap-3 py-2.5 text-sm">
      <dt className="text-muted">{term}</dt>
      <dd className="min-w-0 text-ink">{children}</dd>
    </div>
  );
}

/** Tout ce qu'il faut pour retrouver un chiffre dans le PDF publié. */
export function SourceDetails({
  source,
  company,
  fiscalYear,
}: {
  source: Source;
  company?: string;
  fiscalYear?: number;
}) {
  const href = pdfPageUrl(source.url, source.page);
  const ocr = source.method === "ocr";
  return (
    <div className="space-y-5">
      <div className="rounded-xl border border-line bg-sunken/60 p-4">
        <div className="flex items-start gap-3">
          <DocumentIcon className="mt-0.5 size-5 shrink-0 text-accent" />
          <div className="min-w-0">
            <p className="break-words text-sm font-medium text-ink">{source.document}</p>
            <p className="mt-0.5 text-sm text-muted">Page {source.page}</p>
          </div>
        </div>
        {href ? (
          <a
            href={href}
            target="_blank"
            rel="noreferrer noopener"
            className="mt-4 inline-flex h-9 w-full items-center justify-center gap-2 rounded-lg bg-accent px-4 text-sm font-medium text-accent-ink hover:bg-accent-strong"
          >
            Ouvrir le PDF à la page {source.page}
            <ExternalIcon className="size-3.5" />
          </a>
        ) : (
          <p className="mt-3 text-xs text-muted">
            Document de démonstration, sans version en ligne : pas de lien vers le PDF.
          </p>
        )}
      </div>

      {(source.is_comparative || ocr) && (
        <div className="flex flex-wrap gap-2">
          {source.is_comparative && <Badge tone="neutral">Comparatif</Badge>}
          {ocr && <Badge tone="warn">Lu par OCR</Badge>}
        </div>
      )}

      <dl className="divide-y divide-line border-y border-line">
        {source.label && <Row term="Intitulé">{source.label}</Row>}
        {source.printed && (
          <Row term="Valeur imprimée">
            <span className="font-medium tabular-nums">{source.printed}</span>
            <span className="text-muted"> {scaleLabel(source.scale)}</span>
          </Row>
        )}
        {!source.printed && <Row term="Échelle">{scaleLabel(source.scale)}</Row>}
        <Row term="Méthode">
          <span className={cx(ocr && "text-warn")}>{methodLabel(source.method)}</span>
        </Row>
        <Row term="Base">{basisLabel(source.basis)}</Row>
        {company && <Row term="Société">{company}</Row>}
        {fiscalYear !== undefined && <Row term="Exercice">{fiscalYear}</Row>}
      </dl>

      {source.is_comparative && (
        <p className="text-xs leading-relaxed text-muted">
          <strong className="font-medium text-ink-soft">Comparatif :</strong> ce chiffre de l'exercice précédent est lu
          dans la colonne comparative des états de l'exercice suivant. Il peut avoir été retraité depuis sa première
          publication.
        </p>
      )}
      {ocr && (
        <p className="text-xs leading-relaxed text-muted">
          Cette page est un scan : le texte a été reconnu par OCR. Vérifiez la valeur dans le PDF.
        </p>
      )}
    </div>
  );
}
