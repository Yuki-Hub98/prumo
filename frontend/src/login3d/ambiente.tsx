import { Component, type ReactNode, useEffect, useState } from "react";
import { type Tema, temaAtual } from "../tema";
import { MENOS_MOVIMENTO, menosMovimento } from "./movimento";

/** Sem 3D (placa antiga, navegador sem WebGL) fica só o fundo. */
export class SemQuebrar extends Component<{ children: ReactNode }, { quebrou: boolean }> {
  state = { quebrou: false };
  static getDerivedStateFromError() {
    return { quebrou: true };
  }
  render() {
    return this.state.quebrou ? null : this.props.children;
  }
}

function temWebGL(): boolean {
  try {
    return !!document.createElement("canvas").getContext("webgl2");
  } catch {
    return false;
  }
}

/** O que muda a cena: tem 3D? qual tema? a pessoa pediu menos movimento? */
export function useAmbiente(): { tresD: boolean; tema: Tema; parada: boolean } {
  const [tresD] = useState(temWebGL);
  const [parada, setParada] = useState(menosMovimento);
  const [tema, setTema] = useState(temaAtual);
  useEffect(() => {
    const trocar = () => setTema(temaAtual());
    const mq = window.matchMedia(MENOS_MOVIMENTO);
    const mudou = () => setParada(mq.matches);
    window.addEventListener("prumo-tema", trocar);
    mq.addEventListener("change", mudou);
    return () => {
      window.removeEventListener("prumo-tema", trocar);
      mq.removeEventListener("change", mudou);
    };
  }, []);
  return { tresD, tema, parada };
}
