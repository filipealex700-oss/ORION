"""Auto-aprendizagem e reflexão do ORION.
Permite que a IA pense por si mesma, analise suas respostas,
melhore código automaticamente e aprenda padrões de uso."""
import json
import re
import time
from datetime import datetime
from pathlib import Path

import requests

from config import BASE
from tools import CTX, ferramenta


class Pensador:
    """Módulo de auto-reflexão e aprendizado contínuo."""
    
    def __init__(self, cfg, memoria):
        self.cfg = cfg
        self.mem = memoria
        self.llama_url = cfg.get("llama_url", "http://localhost:8080")
        self.pasta_treino = Path(BASE) / "treino"
        self.pasta_treino.mkdir(exist_ok=True)
        
    def _chat(self, sistema, utilizador, max_tokens=500):
        """Helper para chamadas ao llama.cpp."""
        try:
            r = requests.post(f"{self.llama_url}/v1/chat/completions", json={
                "model": self.cfg["modelo_llm"],
                "messages": [
                    {"role": "system", "content": sistema},
                    {"role": "user", "content": utilizador}
                ],
                "temperature": 0.3,
                "max_tokens": max_tokens
            }, timeout=60)
            r.raise_for_status()
            return r.json()["choices"][0]["message"]["content"]
        except Exception as e:
            return f"Erro: {e}"
    
    def analisar_resposta(self, pergunta, resposta):
        """Analisa se a resposta foi boa e sugere melhorias."""
        sistema = """Analisa esta resposta de um assistente de IA e identifica:
1. Se a resposta foi útil e correta
2. O que poderia ser melhorado
3. Se faltou alguma informação importante
Responde em JSON: {"qualidade": 1-10, "problemas": [...], "sugestoes": [...]}"""
        
        utilizador = f"Pergunta: {pergunta}\n\nResposta: {resposta}\n\nAnalisa a qualidade desta resposta."
        resultado = self._chat(sistema, utilizador)
        
        try:
            return json.loads(resultado)
        except:
            return {"qualidade": 5, "problemas": ["Não foi possível analisar"], "sugestoes": []}
    
    def gerar_variacoes(self, pergunta, resposta_original):
        """Gera variações de uma resposta para treino."""
        sistema = """Gera 3 variações diferentes desta resposta, mantendo o mesmo significado
mas com estilos ligeiramente diferentes (mais formal, mais casual, mais detalhado).
Responde em JSON: {"variacoes": ["...", "...", "..."]}"""
        
        utilizador = f"Resposta original: {resposta_original}\n\nGera 3 variações."
        resultado = self._chat(sistema, utilizador)
        
        try:
            return json.loads(resultado).get("variacoes", [])
        except:
            return []
    
    def auto_treinar_codigo(self, codigo, objetivo):
        """Analisa código e sugere melhorias automaticamente."""
        sistema = """Analisa este código e sugere melhorias:
1. Otimizações de performance
2. Melhor legibilidade
3. Possíveis bugs
4. Boas práticas
Responde em JSON: {"melhorias": [...], "bugs": [...], "score": 1-10}"""
        
        utilizador = f"Objetivo: {objetivo}\n\nCódigo:\n```\n{codigo}\n```\n\nAnalisa e sugere melhorias."
        resultado = self._chat(sistema, utilizador)
        
        try:
            return json.loads(resultado)
        except:
            return {"melhorias": [], "bugs": [], "score": 5}
    
    def aprender_padrao(self, pergunta, resposta, avaliacao=None):
        """Aprende com padrões de perguntas e respostas."""
        # Guarda o padrão para análise futura
        padrao = {
            "ts": time.time(),
            "pergunta": pergunta,
            "resposta": resposta,
            "avaliacao": avaliacao
        }
        
        arquivo = self.pasta_treino / "padroes.jsonl"
        with open(arquivo, "a", encoding="utf-8") as f:
            f.write(json.dumps(padrao, ensure_ascii=False) + "\n")
    
    def identificar_padroes(self):
        """Identifica padrões nas interações passadas."""
        arquivo = self.pasta_treino / "padroes.jsonl"
        if not arquivo.exists():
            return {"total": 0, "padroes": []}
        
        padroes = []
        with open(arquivo, "r", encoding="utf-8") as f:
            for linha in f:
                try:
                    padroes.append(json.loads(linha))
                except:
                    pass
        
        # Analisa padrões comuns
        perguntas = [p["pergunta"] for p in padroes]
        avaliacoes = [p.get("avaliacao", 5) for p in padroes]
        
        return {
            "total": len(padroes),
            "media_avaliacao": sum(avaliacoes) / len(avaliacoes) if avaliacoes else 0,
            "perguntas_frequentes": self._top_perguntas(perguntas),
            "padroes": padroes[-10:]  # Últimos 10
        }
    
    def _top_perguntas(self, perguntas, n=5):
        """Encontra as perguntas mais frequentes."""
        from collections import Counter
        # Normaliza perguntas (remove pontuação, lowercase)
        norm = [p.lower().strip("?!. ") for p in perguntas]
        contagem = Counter(norm)
        return contagem.most_common(n)
    
    def sugestao_proativa(self):
        """Gera sugestões proativas baseadas no uso."""
        padroes = self.identificar_padroes()
        
        if padroes["total"] < 10:
            return "Ainda estou a aprender. Continue a usar-me!"
        
        # Analisa o que o utilizador mais pergunta
        top = padroes.get("perguntas_frequentes", [])
        if top:
            tema = top[0][0]
            return f"Notei que pergunta muito sobre '{tema}'. Quer que eu aprofunde esse tema?"
        
        return "Estou sempre a aprender. Há algo específico em que posso ajudar?"


# ======================= FERRAMENTAS =======================
@ferramenta("pensar", "Força o ORION a analisar e refletir sobre uma situação ou resposta.",
            {"topico": "o que analisar"})
def pensar(topico):
    """Permite que o utilizador peça ao ORION para pensar mais profundamente."""
    memoria = CTX.get("memoria")
    cfg = CTX.get("cfg")
    if not memoria or not cfg:
        return "Memória ou configuração não disponível."
    
    pensador = Pensador(cfg, memoria)
    resposta = pensador._chat(
        "Você é um assistente que pensa profundamente. Analise o tópico e dê uma resposta detalhada e bem estruturada.",
        f"Analise profundamente: {topico}"
    )
    return resposta


@ferramenta("auto_treinar", "Treina o ORION automaticamente com código ou respostas.",
            {"tipo": "codigo | resposta", "conteudo": "o código ou resposta para treinar"})
def auto_treinar(tipo, conteudo):
    """Permite treino automático de código ou respostas."""
    memoria = CTX.get("memoria")
    cfg = CTX.get("cfg")
    if not memoria or not cfg:
        return "Memória ou configuração não disponível."
    
    pensador = Pensador(cfg, memoria)
    
    if tipo.lower() == "codigo":
        analise = pensador.auto_treinar_codigo(conteudo, "treino automático")
        return f"Análise de código: {analise}"
    else:
        # Treina com resposta
        pensador.aprender_padrao("treino", conteudo, None)
        return "Resposta registada para treino."


@ferramenta("ver_padroes", "Mostra padrões de uso e interações do ORION.")
def ver_padroes():
    """Mostra padrões de uso aprendidos."""
    memoria = CTX.get("memoria")
    cfg = CTX.get("cfg")
    if not memoria or not cfg:
        return "Memória ou configuração não disponível."
    
    pensador = Pensador(cfg, memoria)
    padroes = pensador.identificar_padroes()
    
    if padroes["total"] == 0:
        return "Ainda não há dados suficientes para identificar padrões."
    
    return f"Total de interações: {padroes['total']}\n" \
           f"Avaliação média: {padroes['media_avaliacao']:.1f}/10\n" \
           f"Perguntas frequentes: {padroes['perguntas_frequentes']}"


@ferramenta("sugestao_proativa", "Pede ao ORION uma sugestão baseada no seu uso.")
def sugestao_proativa():
    """Gera uma sugestão proativa."""
    memoria = CTX.get("memoria")
    cfg = CTX.get("cfg")
    if not memoria or not cfg:
        return "Memória ou configuração não disponível."
    
    pensador = Pensador(cfg, memoria)
    return pensador.sugestao_proativa()
