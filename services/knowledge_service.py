"""Recuperação textual de procedimentos do ConectaDesk IA.

Implementação didática de TF-IDF e similaridade de cosseno, sem dependências
externas. Recebe artigos já consultados no Supabase e não realiza chamadas de rede.
"""

from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter
from typing import Any, Iterable


# Palavras muito frequentes que normalmente não ajudam a distinguir procedimentos.
# Expansões lexicais pequenas e explícitas para variações comuns no cenário.
# Isto melhora a correspondência vocabular, mas não transforma TF-IDF em busca semântica.
TOKEN_SYNONYMS = {
    "devolver": ("reembolso",),
    "devolucao": ("reembolso",),
    "ressarcir": ("reembolso",),
    "ressarcimento": ("reembolso",),
    "reembolsar": ("reembolso",),
    "gastei": ("despesa",),
    "gasto": ("despesa",),
    "gastos": ("despesa",),
    "descanso": ("ferias",),
    "laptop": ("notebook",),
    "computador": ("notebook",),
    "solicitacao": ("solicitar",),
    "agendamento": ("agendar",),
    "declaracao": ("documento",),
    "comprovantes": ("comprovante",),
    "despesas": ("despesa",),
    "documentos": ("documento",),
    "materiais": ("material",),
    "sistemas": ("sistema",),
}


PORTUGUESE_STOPWORDS = {
    "a", "à", "ao", "aos", "aquela", "aquele", "aquilo", "as", "até",
    "com", "como", "da", "das", "de", "dela", "dele", "deles", "demais",
    "do", "dos", "e", "ela", "elas", "ele", "eles", "em", "entre", "era",
    "essa", "essas", "esse", "esses", "esta", "estas", "este", "estes", "eu",
    "foi", "for", "há", "isso", "isto", "já", "lhe", "lhes", "mais", "mas",
    "me", "mesmo", "meu", "meus", "minha", "minhas", "muito", "na", "nas",
    "nem", "no", "nos", "nossa", "nossas", "nosso", "nossos", "num", "numa",
    "o", "os", "ou", "para", "pela", "pelas", "pelo", "pelos", "por", "qual",
    "quando", "que", "quem", "se", "sem", "ser", "seu", "seus", "sua", "suas",
    "tambem", "te", "tem", "ter", "um", "uma", "umas", "uns", "voce", "voces",
}

TOKEN_PATTERN = re.compile(r"[a-z0-9]+", flags=re.IGNORECASE)
REQUIRED_FIELDS = (
    "id",
    "departamento",
    "assunto",
    "palavras_chave",
    "pergunta_exemplo",
    "resposta",
    "fonte",
)

DEFAULT_MIN_SCORE = 0.12
DEFAULT_AMBIGUITY_MARGIN = 0.02


def normalize_text(value: Any) -> str:
    """Converte texto para minúsculas, sem acentos e com espaços normalizados."""
    if value is None:
        return ""
    text = str(value).strip().lower()
    text = unicodedata.normalize("NFKD", text)
    text = "".join(char for char in text if not unicodedata.combining(char))
    return " ".join(text.split())


def tokenize(value: Any) -> list[str]:
    """Extrai palavras e expressões de duas palavras, removendo stopwords."""
    normalized = normalize_text(value)
    words = [
        token
        for token in TOKEN_PATTERN.findall(normalized)
        if len(token) > 1 and token not in PORTUGUESE_STOPWORDS
    ]

    # Unigramas ajudam na correspondência geral; bigramas preservam expressões
    # como "prestacao contas", "recuperacao senha" e "plano saude".
    synonyms = [synonym for word in words for synonym in TOKEN_SYNONYMS.get(word, ())]
    bigrams = [f"{left}_{right}" for left, right in zip(words, words[1:])]
    return words + synonyms + bigrams


def _weighted_article_terms(article: dict[str, Any]) -> Counter[str]:
    """Monta os termos do artigo, priorizando assunto, palavras-chave e pergunta."""
    weights = {
        "assunto": 2.5,
        "palavras_chave": 2.5,
        "pergunta_exemplo": 2.0,
        "departamento": 0.5,
        "resposta": 0.5,
    }
    terms: Counter[str] = Counter()
    for field, weight in weights.items():
        for term in tokenize(article.get(field, "")):
            terms[term] += weight
    return terms


def _weighted_query_terms(question: str) -> Counter[str]:
    return Counter(tokenize(question))


def _tfidf_vector(term_counts: Counter[str], document_frequency: Counter[str], total_documents: int) -> dict[str, float]:
    vector: dict[str, float] = {}
    for term, frequency in term_counts.items():
        if frequency <= 0:
            continue
        tf = 1.0 + math.log(float(frequency))
        idf = math.log((1.0 + total_documents) / (1.0 + document_frequency[term])) + 1.0
        vector[term] = tf * idf
    return vector


def _cosine_similarity(left: dict[str, float], right: dict[str, float]) -> float:
    if not left or not right:
        return 0.0
    dot_product = sum(value * right.get(term, 0.0) for term, value in left.items())
    left_norm = math.sqrt(sum(value * value for value in left.values()))
    right_norm = math.sqrt(sum(value * value for value in right.values()))
    if left_norm == 0.0 or right_norm == 0.0:
        return 0.0
    return dot_product / (left_norm * right_norm)


def _valid_articles(articles: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    valid: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for article in articles:
        if not isinstance(article, dict):
            continue
        article_id = str(article.get("id") or "").strip()
        if not article_id or article_id in seen_ids:
            continue
        if article.get("ativo", True) is False:
            continue
        if not any(str(article.get(field) or "").strip() for field in ("assunto", "palavras_chave", "pergunta_exemplo")):
            continue
        normalized = dict(article)
        normalized["id"] = article_id
        seen_ids.add(article_id)
        valid.append(normalized)
    return valid


def search_articles(
    question: str,
    articles: Iterable[dict[str, Any]],
    *,
    top_k: int = 3,
    min_score: float = DEFAULT_MIN_SCORE,
    ambiguity_margin: float = DEFAULT_AMBIGUITY_MARGIN,
) -> dict[str, Any]:
    """Classifica procedimentos para uma pergunta.

    Retorna um dicionário com:
      - status: invalid_input, no_match, ambiguous ou matched;
      - best_match: artigo somente quando a decisão é segura;
      - results: ranking com id, score e artigo;
      - message: explicação curta para a camada de apresentação.

    A pontuação é similaridade textual, não uma probabilidade de acerto.
    Artigos inativos e registros sem conteúdo de busca são ignorados.
    """
    if not isinstance(question, str) or not question.strip():
        return {
            "status": "invalid_input",
            "best_match": None,
            "results": [],
            "message": "Digite uma pergunta válida.",
        }
    if top_k < 1:
        raise ValueError("top_k deve ser maior ou igual a 1.")
    if not 0.0 <= min_score <= 1.0:
        raise ValueError("min_score deve estar entre 0 e 1.")
    if ambiguity_margin < 0.0:
        raise ValueError("ambiguity_margin não pode ser negativo.")

    valid_articles = _valid_articles(articles)
    query_terms = _weighted_query_terms(question)
    if not query_terms:
        return {
            "status": "invalid_input",
            "best_match": None,
            "results": [],
            "message": "A pergunta não contém termos suficientes para a consulta.",
        }
    if not valid_articles:
        return {
            "status": "no_match",
            "best_match": None,
            "results": [],
            "message": "A base de conhecimento não possui artigos ativos para consulta.",
        }

    article_terms = [_weighted_article_terms(article) for article in valid_articles]
    document_frequency: Counter[str] = Counter()
    for terms in article_terms:
        document_frequency.update(terms.keys())

    total_documents = len(valid_articles)
    query_vector = _tfidf_vector(query_terms, document_frequency, total_documents)

    ranked: list[dict[str, Any]] = []
    for article, terms in zip(valid_articles, article_terms):
        document_vector = _tfidf_vector(terms, document_frequency, total_documents)
        score = _cosine_similarity(query_vector, document_vector)
        ranked.append({
            "id": article["id"],
            "score": round(score, 6),
            "article": article,
        })

    ranked.sort(key=lambda item: (-item["score"], item["id"]))
    visible_results = ranked[:top_k]
    best = ranked[0] if ranked else None

    if not best or best["score"] < min_score:
        return {
            "status": "no_match",
            "best_match": None,
            "results": visible_results,
            "message": "Não encontrei informações suficientemente relacionadas. Vou encaminhar sua solicitação para atendimento humano.",
        }

    second_score = ranked[1]["score"] if len(ranked) > 1 else 0.0
    score_gap = best["score"] - second_score
    if len(ranked) > 1 and second_score >= min_score and score_gap <= ambiguity_margin:
        return {
            "status": "ambiguous",
            "best_match": None,
            "results": visible_results,
            "message": "Encontrei mais de um procedimento semelhante. Poderia esclarecer um pouco mais sua dúvida?",
        }

    return {
        "status": "matched",
        "best_match": best["article"],
        "results": visible_results,
        "message": "Procedimento relevante localizado.",
    }
