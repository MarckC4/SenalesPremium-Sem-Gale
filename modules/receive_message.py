import asyncio
import re
import pytz
from datetime import datetime
from telethon import TelegramClient, events

# Configuração de Fuso Horário
fuso_brasil = pytz.timezone('America/Sao_Paulo')

def parse_sinal(mensagem):
    """
    Converte o layout da mensagem para um dicionário de sinal.
    """
    if not mensagem: return []
    
    # Regex para capturar os campos da imagem enviada
    padrao_ativo = re.search(r"Asset:\s*([A-Z]+(?:-OTC)?)", mensagem, re.IGNORECASE)
    padrao_tf = re.search(r"Timeframe:\s*M(\d+)", mensagem, re.IGNORECASE)
    padrao_hora = re.search(r"Signal Time:\s*(\d{2}:\d{2}:\d{2})", mensagem, re.IGNORECASE)
    padrao_action = re.search(r"Action:\s*(CALL|PUT)", mensagem, re.IGNORECASE)
    
    if padrao_ativo and padrao_tf and padrao_hora and padrao_action:
        ativo_bruto = padrao_ativo.group(1).upper()
        
        # Padronização para a API (Ex: USDBDT-OTC -> USDBDT_otc)
        ativo = ativo_bruto.replace('-OTC', '_otc') if '-OTC' in ativo_bruto else ativo_bruto
            
        timeframe = padrao_tf.group(1)
        hora = padrao_hora.group(1)
        direcao = padrao_action.group(1).upper()
        data_hoje = datetime.now(fuso_brasil).strftime('%Y-%m-%d')
        
        return [{
            'ativo': ativo,
            'timeframe': int(timeframe),
            'hora_entrada': hora,
            'data_entrada': data_hoje,
            'direcao': direcao
        }]
    return []

class TelegramMonitor:
    def __init__(self, api_id, api_hash):
        self.tg = TelegramClient('sessao_robo', api_id, api_hash)

    async def listar_chats(self):
        if not self.tg.is_connected():
            await self.tg.start()
        dialogs = await self.tg.get_dialogs(limit=25)
        return [{'id': d.id, 'nome': d.name} for d in dialogs]

    async def iniciar(self, chat_id, fila_sinais):
        """
        Monitora o chat e coloca novos sinais na fila assíncrona.
        """
        @self.tg.on(events.NewMessage(chats=chat_id))
        async def handler(event):
            sinais = parse_sinal(event.raw_text)
            for s in sinais:
                # Envia o dicionário direto para a memória (Executor)
                fila_sinais.put_nowait(s)
                print(f"🎯 Sinal Detectado e Enviado: {s['ativo']} @ {s['hora_entrada']}")

        print("🟢 Monitoramento Telegram via RAM ativo. Aguardando...")
        await self.tg.run_until_disconnected()