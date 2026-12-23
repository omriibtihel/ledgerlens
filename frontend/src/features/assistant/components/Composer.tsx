import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";

import { Button } from "../../../components/ui/Button";
import { SendIcon, StopIcon } from "../../../components/ui/icons";

const MAX = 1000; // AskIn.question : max_length=1000

/** Zone de saisie : Entrée envoie, Maj+Entrée va à la ligne ; « Arrêter » pendant la réponse. */
export function Composer({
  onSend,
  onStop,
  streaming,
}: {
  onSend: (question: string) => void;
  onStop: () => void;
  streaming: boolean;
}) {
  const [value, setValue] = useState("");
  const area = useRef<HTMLTextAreaElement>(null);
  const canSend = value.trim().length >= 2 && !streaming;

  useEffect(() => {
    const el = area.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 200)}px`;
  }, [value]);

  const submit = (e?: FormEvent) => {
    e?.preventDefault();
    if (!canSend) return;
    onSend(value);
    setValue("");
  };

  const onKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault();
      submit();
    }
  };

  return (
    <form
      onSubmit={submit}
      className="flex items-end gap-2 rounded-2xl border border-line bg-surface p-2 pl-4 shadow-sm transition-colors focus-within:border-accent/60"
    >
      <label htmlFor="question" className="sr-only">
        Votre question
      </label>
      <textarea
        id="question"
        ref={area}
        rows={1}
        value={value}
        maxLength={MAX}
        onChange={(e) => setValue(e.target.value)}
        onKeyDown={onKeyDown}
        placeholder="Posez une question sur les chiffres publiés…"
        className="max-h-[200px] min-h-[2.5rem] flex-1 resize-none bg-transparent py-2 text-[0.95rem] text-ink placeholder:text-muted focus:outline-none"
      />
      {value.length > MAX * 0.8 && (
        <span className="self-center text-xs text-muted tabular-nums" aria-live="polite">
          {value.length}/{MAX}
        </span>
      )}
      {streaming ? (
        <Button variant="secondary" size="icon" onClick={onStop} aria-label="Arrêter la réponse" className="rounded-xl">
          <StopIcon className="size-[1.1rem]" />
        </Button>
      ) : (
        <Button
          type="submit"
          // désactivé : fond neutre plutôt qu'un accent pâli, la flèche reste lisible
          variant={canSend ? "primary" : "subtle"}
          size="icon"
          disabled={!canSend}
          aria-label="Envoyer"
          className="rounded-xl"
        >
          <SendIcon className="size-5" strokeWidth={2.25} />
        </Button>
      )}
    </form>
  );
}
