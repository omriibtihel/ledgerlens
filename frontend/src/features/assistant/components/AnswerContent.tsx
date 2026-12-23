import { Fragment, type ReactNode } from "react";

import { SourceChip } from "../../../components/source/SourceChip";
import type { Citation } from "../../../lib/api/types";
import type { Block, Inline } from "../answerText";

interface Props {
  blocks: Block[];
  citations: Citation[];
  onOpenCitation: (citation: Citation) => void;
  activeRef?: number;
}

/** Rendu React de la réponse découpée par answerText.ts ; chaque [n] devient une pastille. */
export function AnswerContent({ blocks, citations, onOpenCitation, activeRef }: Props) {
  const byRef = new Map(citations.map((c) => [c.ref, c]));

  const renderInline = (nodes: Inline[], key = ""): ReactNode =>
    nodes.map((node, i) => {
      const k = `${key}${i}`;
      switch (node.type) {
        case "text":
          return <Fragment key={k}>{node.text}</Fragment>;
        case "break":
          return <br key={k} />;
        case "strong":
          return (
            <strong key={k} className="font-semibold text-ink">
              {renderInline(node.children, `${k}-`)}
            </strong>
          );
        case "em":
          return <em key={k}>{renderInline(node.children, `${k}-`)}</em>;
        case "ref": {
          const citation = byRef.get(node.ref);
          if (!citation) return <sup key={k} className="text-muted">[{node.ref}]</sup>;
          return (
            <SourceChip
              key={k}
              n={node.ref}
              active={activeRef === node.ref}
              onClick={() => onOpenCitation(citation)}
              aria-label={`Source ${node.ref} : ${citation.document}, page ${citation.page}`}
              title={`${citation.document}, p. ${citation.page}`}
            />
          );
        }
      }
    });

  return (
    <div className="space-y-3 text-[0.95rem] leading-7 text-ink-soft">
      {blocks.map((block, i) =>
        block.type === "paragraph" ? (
          <p key={i}>{renderInline(block.children, `${i}-`)}</p>
        ) : block.ordered ? (
          <ol key={i} className="list-decimal space-y-1 pl-5 marker:text-muted">
            {block.items.map((item, j) => (
              <li key={j}>{renderInline(item, `${i}-${j}-`)}</li>
            ))}
          </ol>
        ) : (
          <ul key={i} className="list-disc space-y-1 pl-5 marker:text-line-strong">
            {block.items.map((item, j) => (
              <li key={j}>{renderInline(item, `${i}-${j}-`)}</li>
            ))}
          </ul>
        ),
      )}
    </div>
  );
}
