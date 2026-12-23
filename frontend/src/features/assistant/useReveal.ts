import { useEffect, useState } from "react";

function prefersReducedMotion(): boolean {
  return typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches === true;
}

/**
 * Affichage progressif d'un texte de `total` caractères : renvoie combien en montrer.
 * L'API envoie la réponse d'un bloc ; ce déroulé court (≤ 1,2 s) la rend lisible
 * sans la ralentir. Désactivé si `animate` est faux ou si l'utilisateur réduit les animations.
 */
export function useReveal(total: number, animate: boolean): number {
  const [enabled] = useState(() => animate && !prefersReducedMotion());
  const [shown, setShown] = useState(() => (enabled ? 0 : total));

  useEffect(() => {
    if (!enabled) return;
    const duration = Math.min(1200, Math.max(300, total * 6));
    let frame = 0;
    let start: number | undefined;
    const tick = (now: number) => {
      start ??= now;
      const progress = Math.min(1, (now - start) / duration);
      setShown(Math.ceil(total * (1 - (1 - progress) ** 2)));
      if (progress < 1) frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [enabled, total]);

  return enabled ? shown : total;
}
