"""Pacote da aplicacao concorrente 'Restaurante'.

Modulos:
    pedido         -> estrutura de um pedido (Pedido)
    lista_pedidos  -> recurso compartilhado (buffer limitado) protegido por SEMAFOROS
    trabalho       -> workload de "preparar o prato" (usado por todos os modos)
    metrics        -> coleta de tempo, CPU e memoria
    cozinha        -> orquestracao: modos sequencial / threads / processos
    main           -> interface de linha de comando (CLI)
"""

__version__ = "1.0.0"
