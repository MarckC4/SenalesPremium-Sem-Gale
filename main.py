import asyncio
import sys
import os
from configobj import ConfigObj
import pytz
from datetime import datetime

# Importações dos seus módulos
from core.session import autenticar
from core.websocket import QuotexSocket
from core.executor import monitorar_e_executar
from modules.receive_message import TelegramMonitor

fuso_brasil = pytz.timezone('America/Sao_Paulo')

async def manter_conexao_viva(client, intervalo=300):
    """Verifica a conexão a cada X segundos e reconecta se necessário."""
    while True:
        try:
            await asyncio.sleep(intervalo)
            if not await client.check_connect():
                print("\n🔄 [MANUTENÇÃO] Conexão perdida. Tentando reconectar...")
                check, _ = await client.connect()
                if check:
                    print("✅ [MANUTENÇÃO] Reconectado com sucesso.")
            else:
                pass
        except Exception as e:
            print(f"⚠️ [MANUTENÇÃO] Erro na verificação: {e}")

async def main():
    os.system('cls' if os.name == 'nt' else 'clear')
    agora_br = datetime.now(fuso_brasil).strftime('%H:%M:%S')
    
    print(f"🚀 SISTEMA QUOTEX PRO ATIVADO | Horário: {agora_br}")
    print(f"📈 Filtro: SMA 15 (Numpy) | Memória: Async Queue")
    print("-" * 55)

    # 1. Carregamento de Credenciais
    try:
        if not os.path.exists('credenciais.txt'):
            print("❌ ERRO: Arquivo 'credenciais.txt' não encontrado!")
            return
        config = ConfigObj('credenciais.txt')
        api_id = int(config['TELEGRAM']['api_id'])
        api_hash = config['TELEGRAM']['api_hash']
        email_qtx = config['QUOTEX']['email']
        senha_qtx = config['QUOTEX']['senha']
    except Exception as e:
        print(f"❌ ERRO nas configurações: {e}")
        return

    # 2. Conexão com a Quotex
    dados_conexao = await autenticar(email_qtx, senha_qtx)
    if not dados_conexao:
        return

    qtx_client = dados_conexao['client']
    valor_entrada = dados_conexao['valor']

    # 3. Inicialização de Comunicação Interna (Fila em Memória)
    fila_sinais = asyncio.Queue()
    qtx_socket = QuotexSocket(qtx_client)

    # 4. Configuração do Telegram
    monitor = TelegramMonitor(api_id, api_hash)
    print("\n📱 Conectando ao Telegram...")
    try:
        chats = await monitor.listar_chats()
    except Exception as e:
        print(f"❌ ERRO no Telegram: {e}")
        return

    print("\n" + "="*45)
    print(f"{'CANAIS DE SINAIS':^45}")
    print("="*45)
    for i, chat in enumerate(chats):
        print(f"[{i:2}] - {chat['nome'][:35]}")
    print("="*45)

    try:
        escolha = int(input("\n🔢 Digite o número do canal: "))
        id_canal = chats[escolha]['id']
        nome_canal = chats[escolha]['nome']
    except (ValueError, IndexError):
        print("❌ Escolha inválida!")
        return

    print(f"\n✅ AGUARDANDO SINAIS EM: {nome_canal}")
    print("-" * 55)

    # 5. Execução Paralela
    try:
        await asyncio.gather(
            monitor.iniciar(id_canal, fila_sinais), # Agora envia para a fila
            monitorar_e_executar(qtx_client, valor_entrada, fila_sinais, socket_ctrl=qtx_socket),
            manter_conexao_viva(qtx_client, intervalo=300)
        )
    except Exception as e:
        print(f"❌ ERRO CRÍTICO: {e}")
    finally:
        qtx_socket.fechar()

if __name__ == "__main__":
    if sys.platform == 'win32':
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        sys.exit()