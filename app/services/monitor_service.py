import logging
from datetime import datetime, timezone

from app.database import get_connection
from app.repositories.confirmacao_repo import (
    buscar_confirmacoes_vencidas,
    buscar_confirmacoes_para_notificar,
    marcar_como_nao_confirmado,
)
from app.repositories.notificacao_repo import criar_notificacao, notificacao_ja_existe

logger = logging.getLogger("prismacare.monitor")


def varrer_e_notificar() -> dict:
    conn = get_connection()
    try:
        vencidas = buscar_confirmacoes_vencidas(conn)
        ids_vencidas = {v["confirmacao_id"] for v in vencidas}

        alvos_notificacao = buscar_confirmacoes_para_notificar(conn)
        notificacoes_criadas = 0

        agora = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

        for alvo in alvos_notificacao:
            confirmacao_id: int = alvo["confirmacao_id"]
            contato_id: int = alvo["contato_id"]

            if notificacao_ja_existe(conn, confirmacao_id, contato_id):
                continue

            criar_notificacao(
                conn,
                id_contato=contato_id,
                id_confirmacao=confirmacao_id,
                data_hora_envio=agora,
                tipo_mensagem="SMS_ALERTA",
                status_envio="pendente",
            )
            notificacoes_criadas += 1

        for confirmacao_id in ids_vencidas:
            marcar_como_nao_confirmado(conn, confirmacao_id)

        resultado = {
            "verificadas": len(vencidas),
            "notificacoes_criadas": notificacoes_criadas,
            "confirmacoes_atualizadas": len(ids_vencidas),
        }
        logger.info("Varredura concluída: %s", resultado)
        return resultado
    finally:
        conn.close()