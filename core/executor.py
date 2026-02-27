import asyncio
import os
import numpy as np
import pytz
import requests
from datetime import datetime, timezone

fuso_brasil = pytz.timezone('America/Sao_Paulo')

# --- CONFIGURAÇÃO TELEGRAM ---
# Recomendo preencher aqui ou passar via credenciais
TOKEN_BOT = "SEU_TOKEN_AQUI"
ID_USER = "SEU_ID_AQUI"

def enviar_telegram_sync(resultado, ativo, direcao, entrada, lucro):
    if "WIN" in resultado.upper():
        emoji, val_lucro = "🟢 WIN", f"+${lucro:.2f}"
    else:
        emoji, val_lucro = "🔴 LOSS", f"-${entrada:.2f}"

    mensagem = (
        f"<b>{emoji} CONFIRMADO!</b>\n"
        f"━━━━━━━━━━━━━━━\n"
        f"<b>📊 Ativo:</b> <code>{ativo}</code>\n"
        f"<b>🧭 Tipo:</b> {direcao.upper()}\n"
        f"<b>📈 Status:</b> {resultado}\n"
        f"<b>💰 Entrada:</b> ${entrada:.2f}\n"
        f"<b>💵 Lucro:</b> <b>{val_lucro}</b>\n"
        f"━━━━━━━━━━━━━━━"
    )
    url = f"https://api.telegram.org/bot{TOKEN_BOT}/sendMessage"
    payload = {"chat_id": ID_USER, "text": mensagem, "parse_mode": "HTML"}
    try: requests.post(url, data=payload, timeout=8)
    except: pass

async def notify(resultado, ativo, direcao, entrada, lucro):
    loop = asyncio.get_running_loop()
    loop.run_in_executor(None, enviar_telegram_sync, resultado, ativo, direcao, entrada, lucro)

# --- FUNÇÕES DE APOIO ---
def obter_horario_atual_br():
    return datetime.now(timezone.utc).astimezone(fuso_brasil)

def calcular_tendencia_sma(historico_deque, periodo=15):
    try:
        # Pega os fechamentos
        fechamentos = [c['close'] for c in historico_deque]
        if len(fechamentos) < (periodo + 1): 
            return None 
        
        arr = np.array(fechamentos)
        
        # Ignoramos o índice [-1] (vela atual incompleta)
        # Usamos o [-2] que é a última vela que REALMENTE fechou
        ultima_fechada = arr[-2]
        
        # Calculamos a média das 15 velas anteriores à última fechada
        fatia_sma = arr[-(periodo + 1):-1]
        valor_sma = np.mean(fatia_sma)
        
        # Log visual para conferência no console
        # print(f"DEBUG SMA: Preço {ultima_fechada:.5f} | Média {valor_sma:.5f}")
        
        return 'CALL' if ultima_fechada > valor_sma else 'PUT'
    except Exception as e:
        print(f"⚠️ [SMA] Erro: {e}")
        return None

# --- CORE DO EXECUTOR ---
async def disparar_ordem(client, sinal, valor, socket_ctrl=None, e_gale=False):
    try:
        ativo = sinal['ativo']
        direcao_original = sinal['direcao'].upper()
        tf = int(sinal['timeframe'])
        exp = tf * 60

        # 1. Filtro SMA (Tendência em Tempo Real)
        if socket_ctrl and ativo in socket_ctrl.historico_fixo:
            tendencia = calcular_tendencia_sma(socket_ctrl.historico_fixo[ativo])
            if tendencia and tendencia != direcao_original:
                print(f"🚫 [FILTRO] Abortado! Tendência ({tendencia}) contra Sinal em {ativo}.")
                return

        label = "[GALE 1]" if e_gale else "[ENTRADA]"
        
        # 2. Execução
        check, info = await client.buy(valor, ativo, direcao_original.lower(), exp)
        if not check:
            print(f"❌ [ERRO API] {info}")
            return

        taxa_abertura = float(info.get('openPrice') or info.get('price', 0))
        print(f"🚀 {label} {ativo} @ {taxa_abertura}")

        # 3. Aguarda Expirar (Otimizado)
        await asyncio.sleep(exp)

        # 4. Verificação de Resultado via Socket (Mais rápido que consultar histórico API)
        if socket_ctrl and ativo in socket_ctrl.historico_fixo:
            taxa_fechamento = socket_ctrl.historico_fixo[ativo][-1]['close']
            win = (direcao_original == 'CALL' and taxa_fechamento > taxa_abertura) or \
                  (direcao_original == 'PUT' and taxa_fechamento < taxa_abertura)

            if win:
                print(f"💰 WIN {label} em {ativo}!")
                await notify(f"WIN {label}", ativo, direcao_original, valor, (valor * 0.82))
            else:
                print(f"📉 LOSS {label} em {ativo}.")
                await notify(f"LOSS {label}", ativo, direcao_original, valor, 0)
                
                if not e_gale:
                    print(f"🔄 Iniciando GALE 1...")
                    await disparar_ordem(client, sinal, valor * 2, socket_ctrl, e_gale=True)

    except Exception as e:
        print(f"❌ Erro no disparo: {e}")

async def monitorar_e_executar(client, valor_entrada, fila_sinais, socket_ctrl=None):
    print("🤖 Executor em Memória (RAM) Ativo.")
    
    while True:
        # Fica em suspensão até que um sinal chegue na fila
        sinal = await fila_sinais.get()
        
        agora = obter_horario_atual_br()
        data_hora_sinal = fuso_brasil.localize(datetime.strptime(f"{sinal['data_entrada']} {sinal['hora_entrada']}", '%Y-%m-%d %H:%M:%S'))
        
        espera = (data_hora_sinal - agora).total_seconds()

        if espera < -5:
            print(f"⚠️ Sinal expirado: {sinal['ativo']} @ {sinal['hora_entrada']}")
            continue

        # Pré-carrega o ativo no socket antes da entrada
        if socket_ctrl:
            asyncio.create_task(socket_ctrl.carregar_ativo_sob_demanda(sinal['ativo'], sinal['timeframe']))

        print(f"📅 [AGENDADO] {sinal['ativo']} para às {sinal['hora_entrada']} (Espera: {int(espera)}s)")
        
        # Cria uma tarefa independente para não travar o loop de novos sinais
        asyncio.create_task(esperar_e_disparar(client, sinal, valor_entrada, espera, socket_ctrl))

async def esperar_e_disparar(client, sinal, valor, espera, socket_ctrl):
    if espera > 0:
        await asyncio.sleep(espera)
    await disparar_ordem(client, sinal, valor, socket_ctrl)