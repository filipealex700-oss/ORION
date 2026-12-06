"""Aprendizagem não supervisionada do ORION.
O sistema aprende sozinho com o uso, sem precisar de feedback manual.
Analisa padrões, gera treino automático e melhora continuamente."""
import json
import re
import time
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path

import requests

from config import BASE
from tools import CTX, ferramenta


class AutoAprendizagem:
    """Sistema de auto-aprendizagem não supervisionada."""
    
    def __init__(self, cfg, memoria):
        self.cfg = cfg
        self.mem = memoria
        self.llama_url = cfg.get("llama_url", "http://localhost:8080")
        self.pasta_treino = Path(BASE) / "treino_auto"
        self.pasta_treino.mkdir(exist_ok=True)
        self.historico = self._carregar_historico()
        self.padroes = self._analisar_padroes()
        
    def _chat(self, sistema, utilizador, max_tokens=500, temperature=0.3):
        """Helper para chamadas ao llama.cpp."""
        try:
            r = requests.post(f"{self.llama_url}/v1/chat/completions", json={
                "model": self.cfg["modelo_llm"],
                "messages": [
                    {"role": "system", "content": sistema},
                    {"role": "user", "content": utilizador}
                ],
                "temperature": temperature,
                "max_tokens": max_tokens
            }, timeout=60)
            r.raise_for_status()
            return r.json()["choices"][0]["message"]["content"]
        except Exception as e:
            return f"Erro: {e}"
    
    def _carregar_historico(self):
        """Carrega histórico de interações."""
        arquivo = self.pasta_treino / "historico.jsonl"
        historico = []
        if arquivo.exists():
            with open(arquivo, "r", encoding="utf-8") as f:
                for linha in f:
                    try:
                        historico.append(json.loads(linha))
                    except:
                        pass
        return historico
    
    def _salvar_historico(self):
        """Salva histórico de interações."""
        arquivo = self.pasta_treino / "historico.jsonl"
        with open(arquivo, "w", encoding="utf-8") as f:
            for item in self.historico[-1000:]:  # Mantém últimos 1000
                f.write(json.dumps(item, ensure_ascii=False) + "\n")
    
    def registrar_interacao(self, pergunta, resposta, acao=None, latencia=None):
        """Registra uma interação para análise futura."""
        interacao = {
            "ts": time.time(),
            "pergunta": pergunta,
            "resposta": resposta,
            "acao": acao,
            "latencia": latencia,
            "hora": datetime.now().hour,
            "dia_semana": datetime.now().weekday()
        }
        self.historico.append(interacao)
        self._salvar_historico()
        self._atualizar_padroes()
    
    def _analisar_padroes(self):
        """Analisa padrões nas interações."""
        if not self.historico:
            return {}
        
        perguntas = [h["pergunta"] for h in self.historico]
        respostas = [h["resposta"] for h in self.historico]
        horas = [h["hora"] for h in self.historico]
        dias = [h["dia_semana"] for h in self.historico]
        
        return {
            "total_interacoes": len(self.historico),
            "perguntas_frequentes": self._top_itens(perguntas, 10),
            "respostas_longas": sum(1 for r in respostas if len(r) > 500),
            "respostas_curtas": sum(1 for r in respostas if len(r) < 100),
            "horas_mais_ativas": self._top_itens([str(h) for h in horas], 5),
            "dias_mais_ativos": self._top_itens([str(d) for d in dias], 5),
            "latencia_media": sum(h.get("latencia", 0) for h in self.historico) / len(self.historico) if self.historico else 0
        }
    
    def _atualizar_padroes(self):
        """Atualiza padrões de uso."""
        self.padroes = self._analisar_padroes()
    
    def _top_itens(self, itens, n=5):
        """Encontra os itens mais frequentes."""
        contagem = Counter(itens)
        return contagem.most_common(n)
    
    def gerar_treino_automatico(self, n_amostras=10):
        """Gera treino automático baseado nos padrões."""
        if not self.historico:
            return "Ainda não há dados suficientes para treino."
        
        # Seleciona interações recentes e diversas
        amostras = self.historico[-n_amostras:]
        
        treino = []
        for h in amostras:
            # Analisa a interação
            analise = self._analisar_interacao(h)
            treino.append(analise)
        
        # Salva treino gerado
        arquivo = self.pasta_treino / f"treino_{int(time.time())}.json"
        with open(arquivo, "w", encoding="utf-8") as f:
            json.dump(treino, f, ensure_ascii=False, indent=2)
        
        return f"Treino gerado com {len(treino)} amostras. Salvo em {arquivo.name}"
    
    def _analisar_interacao(self, interacao):
        """Analisa uma interação individual."""
        pergunta = interacao["pergunta"]
        resposta = interacao["resposta"]
        
        # Classifica o tipo de pergunta
        tipo = self._classificar_pergunta(pergunta)
        
        # Avalia a qualidade da resposta
        qualidade = self._avaliar_resposta(pergunta, resposta)
        
        # Gera variações para treino
        variacoes = self._gerar_variacoes(resposta)
        
        return {
            "pergunta": pergunta,
            "resposta": resposta,
            "tipo": tipo,
            "qualidade": qualidade,
            "variacoes": variacoes,
            "timestamp": interacao["ts"]
        }
    
    def _classificar_pergunta(self, pergunta):
        """Classifica o tipo de pergunta."""
        q = pergunta.lower()
        
        if any(w in q for w in ["como", "o que é", "explique", "descreva"]):
            return "informacional"
        elif any(w in q for w in ["crie", "faça", "escreva", "gere"]):
            return "criativo"
        elif any(w in q for w in ["calcule", "some", "conte"]):
            return "analítico"
        elif any(w in q for w in ["liste", "mostre", "diga"]):
            return "factual"
        else:
            return "geral"
    
    def _avaliar_resposta(self, pergunta, resposta):
        """Avalia a qualidade da resposta."""
        # Heurísticas simples
        score = 5.0
        
        # Comprimento adequado
        if 100 < len(resposta) < 1000:
            score += 1
        elif len(resposta) < 50:
            score -= 1
        
        # Contém informações úteis
        if any(w in resposta.lower() for w in ["porque", "exemplo", "por exemplo", "significa"]):
            score += 0.5
        
        # Estrutura clara
        if any(w in resposta for w in ["\n", "•", "-", "1.", "2."]):
            score += 0.5
        
        return min(10, max(1, score))
    
    def _gerar_variacoes(self, resposta, n=3):
        """Gera variações de uma resposta para treino."""
        sistema = """Gera variações desta resposta mantendo o significado:
- Uma versão mais formal
- Uma versão mais casual
- Uma versão mais detalhada
Responde em JSON: {"variacoes": ["...", "...", "..."]}"""
        
        utilizador = f"Resposta original: {resposta}\n\nGera {n} variações."
        resultado = self._chat(sistema, utilizador, max_tokens=800)
        
        try:
            return json.loads(resultado).get("variacoes", [])
        except:
            return []
    
    def melhorar_prompt(self):
        """Melhora o prompt do sistema baseado nos padrões."""
        if not self.padroes:
            return "Sem dados suficientes para melhorar o prompt."
        
        # Analisa o que funciona bem
        perguntas_frequentes = self.padroes.get("perguntas_frequentes", [])
        
        sugestoes = []
        if perguntas_frequentes:
            top_tema = perguntas_frequentes[0][0]
            sugestoes.append(f"O utilizador pergunta muito sobre '{top_tema}'. Considere adicionar mais contexto sobre este tema.")
        
        if self.padroes.get("respostas_curtas", 0) > self.padroes.get("respostas_longas", 0):
            sugestoes.append("As respostas tendem a ser curtas. Considere dar mais detalhes.")
        
        if self.padroes.get("latencia_media", 0) > 5:
            sugestoes.append("A latência média é alta. Considere otimizar o modelo ou reduzir o contexto.")
        
        return "Sugestões de melhoria:\n" + "\n".join(f"- {s}" for s in sugestoes) if sugestoes else "O prompt está bem otimizado."
    
    def ciclo_auto_aprendizagem(self):
        """Ciclo completo de auto-aprendizagem."""
        print("[Auto-Aprendizagem] Iniciando ciclo...")
        
        # 1. Analisar padrões
        self._atualizar_padroes()
        print(f"[Auto-Aprendizagem] {self.padroes.get('total_interacoes', 0)} interações analisadas")
        
        # 2. Gerar treino
        treino = self.gerar_treino_automatico(20)
        print(f"[Auto-Aprendizagem] {treino}")
        
        # 3. Melhorar prompt
        sugestoes = self.melhorar_prompt()
        print(f"[Auto-Aprendizagem] {sugestoes}")
        
        # 4. Salvar relatório
        relatorio = {
            "timestamp": time.time(),
            "padroes": self.padroes,
            "treino_gerado": treino,
            "sugestoes": sugestoes
        }
        
        arquivo = self.pasta_treino / f"relatorio_{int(time.time())}.json"
        with open(arquivo, "w", encoding="utf-8") as f:
            json.dump(relatorio, f, ensure_ascii=False, indent=2)
        
        print(f"[Auto-Aprendizagem] Relatório salvo em {arquivo.name}")
        return relatorio


# ======================= FERRAMENTAS =======================
@ferramenta("auto_aprender", "Força um ciclo de auto-aprendizagem.",
            {"tipo": "completo | treino | analise"})
def auto_aprender(tipo="completo"):
    """Executa auto-aprendizagem não supervisionada."""
    memoria = CTX.get("memoria")
    cfg = CTX.get("cfg")
    if not memoria or not cfg:
        return "Memória ou configuração não disponível."
    
    auto = AutoAprendizagem(cfg, memoria)
    
    if tipo == "treino":
        return auto.gerar_treino_automatico(30)
    elif tipo == "analise":
        return auto.melhorar_prompt()
    else:
        return auto.ciclo_auto_aprendizagem()


@ferramenta("ver_treino", "Mostra o treino gerado automaticamente.")
def ver_treino():
    """Mostra o treino gerado."""
    pasta = Path(BASE) / "treino_auto"
    if not pasta.exists():
        return "Nenhum treino gerado ainda."
    
    arquivos = list(pasta.glob("treino_*.json"))
    if not arquivos:
        return "Nenhum treino encontrado."
    
    # Mostra o mais recente
    mais_recente = max(arquivos, key=lambda p: p.stat().st_mtime)
    with open(mais_recente, "r", encoding="utf-8") as f:
        treino = json.load(f)
    
    return f"Treino mais recente: {mais_recente.name}\n" \
           f"Amostras: {len(treino)}\n" \
           f"Qualidade média: {sum(t.get('qualidade', 5) for t in treino) / len(treino):.1f}/10"


@ferramenta("melhorar_prompt", "Analisa e sugere melhorias para o prompt do sistema.")
def melhorar_prompt():
    """Sugere melhorias para o prompt."""
    memoria = CTX.get("memoria")
    cfg = CTX.get("cfg")
    if not memoria or not cfg:
        return "Memória ou configuração não disponível."
    
    auto = AutoAprendizagem(cfg, memoria)
    return auto.melhorar_prompt()
