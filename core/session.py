import asyncio
from pyquotex.stable_api import Quotex

async def autenticar(email, senha):
    print('🚀 Iniciando Conexão com a Quotex...')
    client = Quotex(email=email, password=senha, lang="pt")

    try:
        check, reason = await client.connect()
        if not check:
            print(f'❌ Erro ao conectar: {reason}')
            return None
    except Exception as e:
        print(f'❌ Falha na autenticação: {e}')
        return None

    print('✅ Conectado com sucesso!')
    loop = asyncio.get_event_loop()
    
    def inputs_usuario():
        """Captura as configurações iniciais do trade via terminal."""
        try:
            print("\n" + "-"*30)
            conta = input("👉 Escolha a conta [DEMO/REAL] (Padrão DEMO): ").strip().upper()
            if conta not in ['REAL', 'DEMO']:
                conta = 'DEMO'
                
            valor_str = input("👉 Escolha o valor da operação (Padrão $5.0): ").strip()
            valor = float(valor_str) if valor_str else 5.0
            print("-"*30 + "\n")
            
            return conta, valor
        except ValueError:
            print("⚠️ Entrada inválida! Usando padrão: DEMO, $5.0")
            return 'DEMO', 5.0

    # Executa os inputs de forma que não trave o loop de eventos assíncronos
    escolha_conta, valor_entrada = await loop.run_in_executor(None, inputs_usuario)

    if escolha_conta == 'REAL':
        client.set_account_mode('REAL')
    else:
        client.set_account_mode('PRACTICE')

    print(f'💰 Configurado: [{escolha_conta}] | Valor Base: ${valor_entrada:.2f}')

    return {
        "client": client,
        "valor": valor_entrada
    }