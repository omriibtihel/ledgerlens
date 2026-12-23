import { useMemo } from "react";

import { useSourcePanel } from "../../../components/source/SourcePanel";
import { Button } from "../../../components/ui/Button";
import { CopyButton } from "../../../components/ui/CopyButton";
import { cx } from "../../../components/ui/cx";
import { Logo, RefreshIcon } from "../../../components/ui/icons";
import type { AskAnswer, Citation, Company } from "../../../lib/api/types";
import { answerLength, parseAnswer, stripUngroundedNote, truncateAnswer } from "../answerText";
import type { AssistantTurn } from "../conversation";
import { answerToPlainText } from "../copyText";
import { alternativesAfterRefusal } from "../suggestions";
import { useReveal } from "../useReveal";
import { AnswerContent } from "./AnswerContent";
import { RefusalNotice, UngroundedNotice } from "./Notices";
import { ToolSteps } from "./ToolSteps";

function sourceTitle(c: Citation): string {
  return `Source [${c.ref}]`;
}

interface AnswerProps extends Omit<Props, "turn"> {
  answer: AskAnswer;
}

function Answer({ answer, question, companies, onAsk, animate }: AnswerProps) {
  const { openSource, current } = useSourcePanel();
  const blocks = useMemo(
    () => parseAnswer(answer.ungrounded.length ? stripUngroundedNote(answer.answer) : answer.answer),
    [answer],
  );
  const total = useMemo(() => answerLength(blocks), [blocks]);
  const shown = useReveal(total, animate);
  const visible = shown >= total ? blocks : truncateAnswer(blocks, shown);
  const done = shown >= total;

  const open = (c: Citation) =>
    openSource({
      source: c,
      title: sourceTitle(c),
      subtitle: c.label || undefined,
      company: c.company_code,
      fiscalYear: c.fiscal_year,
    });
  const activeRef = answer.citations.find((c) => c === current?.source)?.ref;

  if (answer.refused) {
    return <RefusalNotice text={answer.answer} alternatives={alternativesAfterRefusal(question, companies)} onAsk={onAsk} />;
  }

  return (
    <div className="space-y-4">
      <AnswerContent blocks={visible} citations={answer.citations} onOpenCitation={open} activeRef={activeRef} />
      <div className={cx("space-y-4 transition-opacity duration-300", done ? "opacity-100" : "opacity-0")}>
        <UngroundedNotice numbers={answer.ungrounded} />
        {answer.citations.length > 0 && (
          <div>
            <p className="mb-2 text-xs font-medium tracking-wide text-muted uppercase">Sources</p>
            <ul className="flex flex-wrap gap-2">
              {answer.citations.map((c) => (
                <li key={c.ref}>
                  <button
                    type="button"
                    onClick={() => open(c)}
                    className={cx(
                      "flex max-w-xs items-center gap-2 rounded-lg border px-2.5 py-1.5 text-left text-xs transition-colors",
                      activeRef === c.ref
                        ? "border-accent bg-accent-soft"
                        : "border-line bg-surface hover:border-line-strong",
                    )}
                  >
                    <span className="flex size-5 shrink-0 items-center justify-center rounded bg-accent-soft font-semibold text-accent-strong tabular-nums">
                      {c.ref}
                    </span>
                    <span className="min-w-0">
                      <span className="block truncate text-ink">{c.label || c.document}</span>
                      <span className="block truncate text-muted">
                        {c.company_code} · p. {c.page}
                        {c.is_comparative ? " · comparatif" : ""}
                        {c.method === "ocr" ? " · OCR" : ""}
                      </span>
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          </div>
        )}
        <div className="-ml-2 flex items-center gap-1">
          <CopyButton text={() => answerToPlainText(answer)} label="Copier la réponse" />
        </div>
      </div>
    </div>
  );
}

interface Props {
  turn: AssistantTurn;
  /** La question à laquelle ce tour répond. */
  question: string;
  companies: Company[];
  onAsk: (question: string) => void;
  /** Dérouler la réponse à son arrivée (faux pour les réponses déjà affichées). */
  animate: boolean;
}

export function AssistantMessage(props: Props) {
  const { turn, question, onAsk } = props;
  return (
    <article className="flex gap-3.5" aria-busy={turn.status === "streaming"}>
      <Logo className="mt-0.5 size-7 shrink-0" />
      <div className="min-w-0 flex-1 space-y-3">
        <ToolSteps steps={turn.steps} running={turn.status === "streaming"} />
        {turn.status === "done" && turn.answer && <Answer {...props} answer={turn.answer} />}
        {turn.status === "error" && (
          <div role="alert" className="rounded-xl border border-danger/25 bg-danger-soft px-4 py-3 text-sm">
            <p className="font-medium text-ink">L'assistant n'a pas pu répondre</p>
            <p className="mt-0.5 text-ink-soft">{turn.error}</p>
            <Button size="sm" className="mt-3" onClick={() => onAsk(question)}>
              <RefreshIcon className="size-3.5" />
              Reposer la question
            </Button>
          </div>
        )}
        {turn.status === "cancelled" && <p className="text-sm text-muted italic">Réponse interrompue.</p>}
      </div>
    </article>
  );
}
