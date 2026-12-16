import { Lock } from "lucide-react";
import { useConta } from "../conta";

/** No lugar de um painel que o plano da pessoa não tem. */
export function Bloqueado({ o_que }: { o_que: string }) {
  const { plano } = useConta();
  return (
    <div className="flex items-start gap-2 p-4 text-sm">
      <Lock size={16} className="mt-0.5 shrink-0 text-tinta-suave" aria-hidden="true" />
      <p>
        <b className="font-semibold">{o_que}</b> não está liberado na sua conta.
        <span className="block text-tinta-suave">Seu plano é o {plano}. Para liberar, fale com quem cuida das contas.</span>
      </p>
    </div>
  );
}
