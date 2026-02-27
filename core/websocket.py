import asyncio
import time
import numpy as np
from collections import deque

class QuotexSocket:
    def __init__(self, client):
        self.client = client
        self.historico_fixo = {}  # Armazena os deques de cada ativo
        self.ativos_monitorados = set()
        self.locks = {} # Evita múltiplas cargas simultâneas do mesmo ativo
        self.conectado = True

    async def carregar_ativo_sob_demanda(self, ativo, timeframe):
        """Ativa o monitoramento apenas quando um sinal para o ativo é detectado."""
        if ativo in self.ativos_monitorados:
            return 

        # Lock para evitar race conditions
        if ativo not in self.locks:
            self.locks[ativo] = asyncio.Lock()

        async with self.locks[ativo]:
            if ativo in self.ativos_monitorados: return

            tf_segundos = timeframe * 60
            self.historico_fixo[ativo] = deque(maxlen=500)
            print(f"📡 [SOCKET] Sincronizando {ativo} M{timeframe}...")

            try:
                # Busca histórico inicial
                res = self.client.get_candles(ativo, int(time.time()), 500, tf_segundos)
                candles = await res if asyncio.iscoroutine(res) else res
                
                if candles:
                    candles_ordenados = sorted(candles, key=lambda x: x['time'])
                    for c in candles_ordenados:
                        self.historico_fixo[ativo].append(c)
                    
                    self.ativos_monitorados.add(ativo)
                    print(f"✅ [SOCKET] {ativo} alimentado com sucesso.")

                # Inicia monitoramento de ticks
                asyncio.create_task(self._monitorar_ativo(ativo, tf_segundos))

            except Exception as e:
                print(f"❌ [SOCKET] Erro ao carregar {ativo}: {e}")

    async def _monitorar_ativo(self, ativo, tf_segundos):
        """Atualiza o deque de candles conforme os ticks chegam."""
        while self.conectado and ativo in self.ativos_monitorados:
            try:
                res = self.client.get_realtime_price(ativo)
                ticks = await res if asyncio.iscoroutine(res) else res
                
                if ticks and len(ticks) > 0:
                    t = ticks[-1]
                    preco = float(t['price'])
                    ts_candle = (int(t['time']) // tf_segundos) * tf_segundos

                    if len(self.historico_fixo[ativo]) > 0:
                        ultimo = self.historico_fixo[ativo][-1]
                        
                        if ts_candle > ultimo['time']:
                            # Fechou a anterior, abre nova
                            nova_vela = {
                                'time': ts_candle, 'open': preco, 
                                'high': preco, 'low': preco, 'close': preco
                            }
                            self.historico_fixo[ativo].append(nova_vela)
                        else:
                            # Atualiza OHLC da vela atual
                            ultimo['close'] = preco
                            if preco > ultimo['high']: ultimo['high'] = preco
                            if preco < ultimo['low']: ultimo['low'] = preco
                
            except Exception:
                await asyncio.sleep(1) # Espera um pouco em caso de erro de rede
                continue

            await asyncio.sleep(0.1) 

    def fechar(self):
        self.conectado = False
        self.ativos_monitorados.clear()