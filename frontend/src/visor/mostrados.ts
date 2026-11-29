/** Casa toda no 3D: o que o "Mostrar até" esconde, a caixa do que sobra (para enquadrar) e
 * esconder sem deixar a peça pegar clique. */

import { Box3, type Object3D } from "three";
import { type Caixa, ehPiso } from "./enquadrar";

/** A peça é de um andar acima do "mostrar até"? (sem ``ate`` ou sem andar: não) */
export function acimaDoMostrado(o: Object3D, andares: string[], ate: string | null): boolean {
  const pav = o.userData.pavimento as string | undefined;
  const topo = ate ? andares.indexOf(ate) : -1;
  return topo >= 0 && !!pav && andares.indexOf(pav) > topo;
}

/** Mostra ou esconde. Escondida, sai também da camada do raycast: o three acha no clique
 * até o que não aparece, e um andar escondido roubava o clique do de baixo. */
export function mostrar(o: Object3D, visivel: boolean): void {
  o.visible = visivel;
  if (visivel) o.layers.enable(0);
  else o.layers.disable(0);
}

const caixa = (b: Box3): Caixa => ({ min: b.min.toArray(), max: b.max.toArray() });

/** Caixa do modelo e dos pisos, sem os andares escondidos pelo "mostrar até" (o teto
 * escondido continua contando: não muda o enquadramento do cômodo). */
export function caixasMostradas(scene: Object3D, andares: string[], ate: string | null): [Caixa, Caixa] {
  scene.updateWorldMatrix(true, true);
  const todo = new Box3();
  const pisos = new Box3();
  scene.traverse((o) => {
    if (!("isMesh" in o) || acimaDoMostrado(o, andares, ate)) return;
    const b = new Box3().setFromObject(o);
    todo.union(b);
    if (ehPiso(o.name)) pisos.union(b);
  });
  return [caixa(todo), pisos.isEmpty() ? caixa(todo) : caixa(pisos)];
}
