"""Estrutura de um pedido do restaurante."""

from dataclasses import dataclass


@dataclass(slots=True)
class Pedido:
    """Um pedido feito por um cliente e colocado na lista compartilhada.

    Atributos:
        id:    identificador sequencial do pedido.
        mesa:  numero da mesa (apenas ilustrativo).
        prato: codigo do prato solicitado (apenas ilustrativo).
    """

    id: int
    mesa: int = 0
    prato: int = 0


# Objeto sentinela ("poison pill"): sinaliza a um cozinheiro que nao havera
# mais pedidos e que ele pode encerrar. Usar uma instancia unica permite a
# comparacao por identidade (is) em vez de igualdade.
SENTINELA = Pedido(id=-1, mesa=-1, prato=-1)
