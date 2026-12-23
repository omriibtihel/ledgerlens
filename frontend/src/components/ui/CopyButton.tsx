import { useEffect, useState } from "react";

import { Button } from "./Button";
import { CheckIcon, CopyIcon } from "./icons";

/** Copie un texte dans le presse-papiers ; masqué si le navigateur ne le permet pas. */
export function CopyButton({ text, label = "Copier" }: { text: () => string; label?: string }) {
  const [copied, setCopied] = useState(false);
  useEffect(() => {
    if (!copied) return;
    const t = setTimeout(() => setCopied(false), 2000);
    return () => clearTimeout(t);
  }, [copied]);

  if (typeof navigator === "undefined" || !navigator.clipboard) return null;
  return (
    <Button
      size="xs"
      variant="ghost"
      onClick={() => {
        navigator.clipboard.writeText(text()).then(
          () => setCopied(true),
          () => undefined,
        );
      }}
    >
      {copied ? <CheckIcon className="size-3.5 text-accent" /> : <CopyIcon className="size-3.5" />}
      <span aria-live="polite">{copied ? "Copié" : label}</span>
    </Button>
  );
}
