"""Teste básico do sistema ORION Core."""
import asyncio
import sys

# Adiciona o diretório atual ao path
sys.path.insert(0, '.')

from orion.app import OrionSystem, load_config


async def test_basic():
    """Teste básico do sistema."""
    print("A testar ORION Core...")
    
    try:
        # Carrega configuração
        config = load_config()
        print(f"Configuracao carregada: {config.engine.engine_type}")
        
        # Cria sistema
        orion = OrionSystem(config)
        print("Sistema ORION criado")
        
        # Inicia sistema
        await orion.start()
        print("Sistema iniciado")
        
        # Testa chat
        response = await orion.chat("Olá ORION, como estás?")
        print(f"Resposta: {response[:100]}...")
        
        # Mostra status
        status = orion.get_status()
        print(f"Status: {status}")
        
        # Para sistema
        await orion.stop()
        print("Sistema parado")
        
        print("\nTeste concluído com sucesso!")
        
    except Exception as e:
        print(f"Erro no teste: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(test_basic())
