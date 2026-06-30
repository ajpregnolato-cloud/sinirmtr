import json
from pathlib import Path

import pandas as pd

from src.database import normalizar_cnpj, salvar_empresa_sinir


class EmpresaImporterError(Exception):
    pass


def localizar_coluna(colunas, termos):
    for col in colunas:
        nome = str(col).strip().lower()
        if any(t in nome for t in termos):
            return col
    return None


def normalizar_papeis(valor):
    texto = str(valor or "").upper()

    papeis = []

    if "GERADOR" in texto:
        papeis.append("GERADOR")

    if "TRANSPORTADOR" in texto:
        papeis.append("TRANSPORTADOR")

    if "DESTINADOR" in texto:
        papeis.append("DESTINADOR")

    if "ARMAZENADOR" in texto:
        papeis.append("ARMAZENADOR_TEMPORARIO")

    if not papeis:
        papeis.append("GERADOR")

    return papeis


def importar_empresas(caminho_arquivo: str) -> dict:
    caminho = Path(caminho_arquivo)
    extensao = caminho.suffix.lower()

    if extensao in [".xlsx", ".xls"]:
        return importar_empresas_excel(caminho_arquivo)

    if extensao == ".json":
        return importar_empresas_json(caminho_arquivo)

    raise EmpresaImporterError(
        "Formato não suportado. Use .xlsx, .xls ou .json."
    )


def importar_empresas_json(caminho_arquivo: str) -> dict:
    try:
        with open(caminho_arquivo, "r", encoding="utf-8") as f:
            dados = json.load(f)
    except Exception as e:
        raise EmpresaImporterError(f"Erro ao ler JSON: {e}")

    if isinstance(dados, dict):
        for chave in ["dados", "empresas", "items", "registros", "lista"]:
            if isinstance(dados.get(chave), list):
                dados = dados[chave]
                break

    if not isinstance(dados, list):
        raise EmpresaImporterError("JSON inválido. Esperado array/lista de empresas.")

    total = 0
    importados = 0
    erros = []

    for idx, item in enumerate(dados):
        total += 1

        if not isinstance(item, dict):
            erros.append(f"Item {idx + 1}: registro inválido.")
            continue

        cnpj = normalizar_cnpj(
            item.get("cnpj")
            or item.get("cpfCnpj")
            or item.get("cpf_cnpj")
            or item.get("documento")
            or ""
        )

        codigo = str(
            item.get("codigo")
            or item.get("codigo_unidade")
            or item.get("unidade")
            or item.get("codigoUnidade")
            or ""
        ).strip()

        razao = str(
            item.get("razao")
            or item.get("razao_social")
            or item.get("razaoSocial")
            or item.get("nome")
            or ""
        ).strip()

        fantasia = str(
            item.get("fantasia")
            or item.get("nome_fantasia")
            or item.get("nomeFantasia")
            or ""
        ).strip()

        papeis = normalizar_papeis(
            item.get("papeis")
            or item.get("papel")
            or item.get("tipo")
            or "GERADOR"
        )

        if not cnpj:
            erros.append(f"Item {idx + 1}: CNPJ vazio.")
            continue

        if not codigo:
            erros.append(f"Item {idx + 1}: Código Unidade SINIR vazio.")
            continue

        try:
            salvar_empresa_sinir(
                cnpj=cnpj,
                codigo_unidade=codigo,
                razao_social=razao,
                nome_fantasia=fantasia,
                papeis=papeis,
            )
            importados += 1
        except Exception as e:
            erros.append(f"Item {idx + 1}: {e}")

    return {
        "total": total,
        "importados": importados,
        "erros": erros,
    }


def importar_empresas_excel(caminho_arquivo: str) -> dict:
    try:
        df = pd.read_excel(caminho_arquivo, dtype=str)
    except Exception as e:
        raise EmpresaImporterError(f"Erro ao ler planilha: {e}")

    if df.empty:
        raise EmpresaImporterError("A planilha está vazia.")

    colunas = list(df.columns)

    col_cnpj = localizar_coluna(colunas, ["cnpj", "cpf"])
    col_codigo = localizar_coluna(colunas, ["codigo", "código", "unidade"])
    col_razao = localizar_coluna(colunas, ["razao", "razão", "nome"])
    col_fantasia = localizar_coluna(colunas, ["fantasia"])
    col_papeis = localizar_coluna(colunas, ["papel", "papeis", "papéis", "perfil", "tipo"])

    if not col_cnpj:
        raise EmpresaImporterError("Coluna de CNPJ não encontrada.")

    if not col_codigo:
        raise EmpresaImporterError("Coluna de Código Unidade SINIR não encontrada.")

    total = 0
    importados = 0
    erros = []

    for idx, row in df.iterrows():
        total += 1

        cnpj = normalizar_cnpj(row.get(col_cnpj, ""))
        codigo = str(row.get(col_codigo, "") or "").strip()
        razao = str(row.get(col_razao, "") or "").strip() if col_razao else ""
        fantasia = str(row.get(col_fantasia, "") or "").strip() if col_fantasia else ""
        papeis = normalizar_papeis(row.get(col_papeis, "")) if col_papeis else ["GERADOR"]

        if not cnpj:
            erros.append(f"Linha {idx + 2}: CNPJ vazio.")
            continue

        if not codigo:
            erros.append(f"Linha {idx + 2}: Código Unidade SINIR vazio.")
            continue

        try:
            salvar_empresa_sinir(
                cnpj=cnpj,
                codigo_unidade=codigo,
                razao_social=razao,
                nome_fantasia=fantasia,
                papeis=papeis,
            )
            importados += 1
        except Exception as e:
            erros.append(f"Linha {idx + 2}: {e}")

    return {
        "total": total,
        "importados": importados,
        "erros": erros,
    }
