import pandas as pd
from src.database import normalizar_cnpj, buscar_empresa_sinir


class ExcelLoaderError(Exception):
    pass


def normalizar_oc(valor) -> str:
    return "".join(filter(str.isdigit, str(valor or "")))


def localizar_coluna(colunas, termos):
    for col in colunas:
        nome = str(col).strip().lower()
        if any(t in nome for t in termos):
            return col
    return None


def carregar_planilha_lote(caminho_arquivo: str) -> list[dict]:
    try:
        df = pd.read_excel(caminho_arquivo, dtype=str)
    except Exception as e:
        raise ExcelLoaderError(f"Erro ao ler planilha: {e}")

    if df.empty:
        raise ExcelLoaderError("A planilha está vazia.")

    colunas = list(df.columns)

    col_cnpj = localizar_coluna(colunas, ["cnpj"])
    col_oc = localizar_coluna(colunas, ["ordem", "coleta", "oc", "documento", "numero", "número"])

    if not col_cnpj:
        raise ExcelLoaderError("Coluna de CNPJ não encontrada.")

    if not col_oc:
        raise ExcelLoaderError("Coluna de Ordem de Coleta não encontrada.")

    registros = []

    for idx, row in df.iterrows():
        cnpj = normalizar_cnpj(row.get(col_cnpj, ""))
        ordem_coleta = normalizar_oc(row.get(col_oc, ""))

        if not cnpj and not ordem_coleta:
            continue

        if not cnpj:
            registros.append({
                "linha": idx + 2,
                "cnpj": "",
                "ordem_coleta": ordem_coleta,
                "razao_social": "",
                "unidade_sinir": "",
                "gerador_encontrado": False,
                "valido": False,
                "erro": "CNPJ vazio",
            })
            continue

        if not ordem_coleta:
            registros.append({
                "linha": idx + 2,
                "cnpj": cnpj,
                "ordem_coleta": "",
                "razao_social": "",
                "unidade_sinir": "",
                "gerador_encontrado": False,
                "valido": False,
                "erro": "Ordem de Coleta vazia",
            })
            continue

        empresa = buscar_empresa_sinir(cnpj)
        papeis = set()

        if empresa and empresa.get("papeis"):
            papeis = {
                p.strip().upper()
                for p in str(empresa.get("papeis")).split(",")
                if p.strip()
            }

        if not empresa:
            registros.append({
                "linha": idx + 2,
                "cnpj": cnpj,
                "ordem_coleta": ordem_coleta,
                "razao_social": "",
                "unidade_sinir": "",
                "gerador_encontrado": False,
                "valido": False,
                "erro": "Gerador não encontrado no cadastro local",
            })
            continue

        if "GERADOR" not in papeis:
            registros.append({
                "linha": idx + 2,
                "cnpj": cnpj,
                "ordem_coleta": ordem_coleta,
                "razao_social": empresa.get("razao_social", ""),
                "unidade_sinir": empresa.get("codigo_unidade", ""),
                "gerador_encontrado": False,
                "valido": False,
                "erro": "Empresa encontrada, mas sem papel GERADOR",
            })
            continue

        registros.append({
            "linha": idx + 2,
            "cnpj": cnpj,
            "ordem_coleta": ordem_coleta,
            "razao_social": empresa.get("razao_social", ""),
            "unidade_sinir": empresa.get("codigo_unidade", ""),
            "gerador_encontrado": True,
            "valido": True,
            "erro": "",
        })

    if not registros:
        raise ExcelLoaderError("Nenhum registro válido ou inválido encontrado na planilha.")

    return registros