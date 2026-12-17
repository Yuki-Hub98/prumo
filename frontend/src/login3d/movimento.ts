/** A pessoa pediu menos animação no sistema. */
export const MENOS_MOVIMENTO = "(prefers-reduced-motion: reduce)";
export const menosMovimento = (): boolean => window.matchMedia(MENOS_MOVIMENTO).matches;
