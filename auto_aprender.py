"""Script para executar auto-aprendizagem do ORION.
Corre o ciclo completo de aprendizagem não supervisionada."""
import sys
import time
from pathlib import Path

# Adiciona o diretório atual ao path
sys.path.insert(0, str(Path(__file__).parent))

from config import carregar, BASE
import auto_aprendizagem


def main():
    print("=" * 60)
    print("ORION - Auto-Aprendizagem Não Supervisionada")
    print("=" * 60)
    
    # Carrega configuração
    cfg = carregar()
    print(f"[Config] Modelo LLM: {cfg.get('modelo_llm', 'N/A')}")
    print(f"[Config] URL Llama: {cfg.get('llama_url', 'N/A')}")
    
    # Cria instância de auto-aprendizagem
    # Nota: memória=None para teste, mas pode ser ligado à memória real
    memoria = None  # TODO: ligar à memória real se necessário
    auto = auto_aprendizagem.AutoAprendizagem(cfg, memoria)
    
    print(f"\n[Pasta treino] {auto.pasta_treino}")
    
    # Mostra estatísticas atuais
    print("\n" + "-" * 40)
    print("ESTATÍSTICAS ATUAIS")
    print("-" * 40)
    print(f"Interações registadas: {len(auto.historico)}")
    
    if auto.historico:
        print(f"Última interação: {auto.historico[-1]['pergunta'][:50]}...")
        print(f"Padrões analisados: {len(auto.padroes)}")
    
    # Executa ciclo de auto-aprendizagem
    print("\n" + "-" * 40)
    print("EXECUTANDO CICLO DE AUTO-APRENDIZAGEM")
    print("-" * 40)
    
    try:
        relatorio = auto.ciclo_auto_aprendizagem()
        
        print("\n" + "=" * 60)
        print("RELATÓRIO DE AUTO-APRENDIZAGEM")
        print("=" * 60)
        
        # Mostra padrões
        print("\nPADRÕES DETETADOS:")
        padroes = relatorio.get("padroes", {})
        print(f"  Total interações: {padroes.get('total_interacoes', 0)}")
        print(f"  Respostas longas: {padroes.get('respostas_longas', 0)}")
        print(f"  Respostas curtas: {padroes.get('respostas_curtas', 0)}")
        print(f"  Latência média: {padroes.get('latencia_media', 0):.2f}s")
        
        if padroes.get("perguntas_frequentes"):
            print("\nPerguntas mais frequentes:")
            for pergunta, count in padroes["perguntas_frequentes"][:3]:
                print(f"  {count}x: {pergunta[:60]}...")
        
        # Mostra sugestões
        print("\nSUGESTÕES DE MELHORIA:")
        sugestoes = relatorio.get("sugestoes", "")
        print(sugestoes)
        
        # Mostra treino gerado
        print("\nTREINO GERADO:")
        treino = relatorio.get("treino_gerado", "")
        print(treino)
        
        print("\n" + "=" * 60)
        print("AUTO-APRENDIZAGEM CONCLUÍDA COM SUCESSO")
        print("=" * 60)
        
    except Exception as e:
        print(f"\n[ERRO] Falha na auto-aprendizagem: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
