from pathlib import Path
import re
import unicodedata

from src.api_sinir import SinirApi, SinirApiError


class EmissaoServiceError(Exception):
    pass


def _somente_digitos(valor) -> str:
    return "".join(filter(str.isdigit, str(valor or "")))


def _limpar_nome_pasta(nome: str) -> str:
    nome = str(nome or "").strip()
    nome = unicodedata.normalize("NFKD", nome)
    nome = "".join(c for c in nome if not unicodedata.combining(c))
    nome = re.sub(r'[<>:"/\\|?*]', " ", nome)
    nome = re.sub(r"\s+", " ", nome).strip()
    return nome[:120] or "GERADOR"


def _formatar_cnpj(cnpj: str) -> str:
    cnpj = _somente_digitos(cnpj)
    if len(cnpj) == 14:
        return f"{cnpj[0:2]}.{cnpj[2:5]}.{cnpj[5:8]}/{cnpj[8:12]}-{cnpj[12:14]}"
    return cnpj


def _ordem_coleta_do_manifesto(manifesto: dict, registro: dict) -> str:
    oc = _somente_digitos(manifesto.get("observacoes") or registro.get("ordem_coleta"))
    return oc or "SEM_OC"


def _extrair_lista_retorno(resposta):
    if not isinstance(resposta, dict):
        raise EmissaoServiceError(f"Resposta da API não é objeto JSON: {resposta}")

    if resposta.get("erroNacional") is True:
        msg = resposta.get("mensagemErroNacional") or str(resposta)
        raise EmissaoServiceError(f"Erro nacional na emissão: {msg}")

    lista = (
        resposta.get("respostaApiwsManifestoDTO")
        or resposta.get("objetoResposta")
        or resposta.get("objeto")
        or resposta.get("data")
        or resposta.get("lista")
    )

    if isinstance(lista, list):
        return lista

    if isinstance(lista, dict):
        return [lista]

    # Algumas versões da API retornam o próprio manifesto como objeto.
    if any(k in resposta for k in ("manifestoNumeroNacional", "manNumero", "numero")):
        return [resposta]

    raise EmissaoServiceError(f"Resposta da API não trouxe lista de manifestos: {resposta}")


def _extrair_numero_mtr(item: dict) -> str:
    if not isinstance(item, dict):
        return ""

    return str(
        item.get("manifestoNumeroNacional")
        or item.get("manNumero")
        or item.get("numeroMTR")
        or item.get("numeroMtr")
        or item.get("numero")
        or item.get("codigoGerado")
        or ""
    ).strip()


def _mensagem_retorno(item: dict) -> str:
    if not isinstance(item, dict):
        return str(item)

    return str(
        item.get("restResponseMensagem")
        or item.get("mensagem")
        or item.get("mensagemErro")
        or item
    )


def _retorno_valido(item: dict) -> bool:
    if not isinstance(item, dict):
        return False

    if item.get("restResponseValido") is False:
        return False

    if item.get("erro") is True:
        return False

    return bool(_extrair_numero_mtr(item))


def _criar_api_para_gerador(api_base: SinirApi, unidade_gerador) -> SinirApi:
    """
    Importante:
    O SINIR usa a unidade autenticada como empreendimento ativo.
    Se autenticarmos sempre com a unidade da Supply, o PDF sai com a Supply como GERADOR,
    mesmo que o payload contenha outro gerador.

    Portanto, para cada MTR autenticamos na unidade do próprio gerador.
    """
    return SinirApi(
        base_url=api_base.base_url,
        cpf_cnpj=api_base.cpf_cnpj,
        senha=api_base.senha,
        unidade=str(unidade_gerador),
    )


def _salvar_pdf(pdf_bytes: bytes, pasta_destino, registro: dict, manifesto: dict, numero_mtr: str) -> str:
    if not pdf_bytes:
        raise EmissaoServiceError(f"PDF vazio para MTR {numero_mtr}")

    # A pasta escolhida pelo usuário já representa o lote/destinador/mês.
    # Portanto, não criamos subpastas por ano, CNPJ ou razão social.
    base = Path(pasta_destino)
    base.mkdir(parents=True, exist_ok=True)

    oc = _ordem_coleta_do_manifesto(manifesto, registro)
    caminho = base / f"{oc}.pdf"
    caminho.write_bytes(pdf_bytes)

    return str(caminho)


def emitir_lote_e_baixar_pdfs(api: SinirApi, payload: list[dict], registros: list[dict], pasta_destino, progress_callback=None):
    """
    Emite os MTRs sequencialmente, autenticando em cada unidade geradora.

    Motivo:
    /salvarManifestoLote aceita lista, mas no ambiente SINIR a unidade autenticada
    pode prevalecer como GERADOR do documento. Para evitar MTR com gerador errado,
    enviamos 1 manifesto por vez com autenticação na unidade do gerador.
    """
    progress_callback = progress_callback or (lambda evento: None)

    if not payload:
        raise EmissaoServiceError("Payload vazio.")

    registros_validos = [r for r in registros if r.get("valido")]
    if len(registros_validos) != len(payload):
        # Mantém compatibilidade, mas avisa no log.
        progress_callback({
            "tipo": "status",
            "mensagem": f"Atenção: payload={len(payload)} e registros válidos={len(registros_validos)}."
        })

    total = len(payload)
    concluidos = 0
    erros = 0
    pendentes_pdf = 0
    resultados = []

    for idx, manifesto in enumerate(payload):
        registro = registros_validos[idx] if idx < len(registros_validos) else {}
        oc = _ordem_coleta_do_manifesto(manifesto, registro)
        unidade_gerador = manifesto.get("gerador", {}).get("unidade")

        progress_callback({
            "tipo": "manifesto",
            "ordem_coleta": oc,
            "status": "Autenticando gerador",
            "mensagem": f"Autenticando unidade geradora {unidade_gerador}",
        })

        try:
            api_gerador = _criar_api_para_gerador(api, unidade_gerador)

            progress_callback({
                "tipo": "manifesto",
                "ordem_coleta": oc,
                "status": "Enviando",
                "mensagem": "Enviando manifesto ao SINIR",
            })

            resposta = api_gerador.salvar_manifesto_lote([manifesto])
            lista_retorno = _extrair_lista_retorno(resposta)
            item = lista_retorno[0] if lista_retorno else {}

            if not _retorno_valido(item):
                erros += 1
                msg = _mensagem_retorno(item)
                progress_callback({
                    "tipo": "manifesto",
                    "ordem_coleta": oc,
                    "status": "Erro",
                    "mensagem": msg,
                })
                resultados.append({
                    "ordem_coleta": oc,
                    "status": "erro",
                    "mensagem": msg,
                    "resposta": resposta,
                })
                continue

            numero_mtr = _extrair_numero_mtr(item)

            progress_callback({
                "tipo": "manifesto",
                "ordem_coleta": oc,
                "numero_mtr": numero_mtr,
                "status": "Baixando PDF",
                "mensagem": "MTR emitido. Baixando PDF.",
            })

            try:
                pdf = api_gerador.download_manifesto(numero_mtr)
                caminho_pdf = _salvar_pdf(pdf, pasta_destino, registro, manifesto, numero_mtr)

                concluidos += 1
                progress_callback({
                    "tipo": "manifesto",
                    "ordem_coleta": oc,
                    "numero_mtr": numero_mtr,
                    "status": "Concluído",
                    "pdf_path": caminho_pdf,
                    "mensagem": "PDF salvo.",
                })

                resultados.append({
                    "ordem_coleta": oc,
                    "numero_mtr": numero_mtr,
                    "status": "concluido",
                    "pdf_path": caminho_pdf,
                    "resposta": resposta,
                })

            except Exception as e_pdf:
                pendentes_pdf += 1
                progress_callback({
                    "tipo": "manifesto",
                    "ordem_coleta": oc,
                    "numero_mtr": numero_mtr,
                    "status": "Pendente PDF",
                    "mensagem": str(e_pdf),
                })
                resultados.append({
                    "ordem_coleta": oc,
                    "numero_mtr": numero_mtr,
                    "status": "pendente_pdf",
                    "mensagem": str(e_pdf),
                    "resposta": resposta,
                })

        except Exception as e:
            erros += 1
            progress_callback({
                "tipo": "manifesto",
                "ordem_coleta": oc,
                "status": "Erro",
                "mensagem": str(e),
            })
            resultados.append({
                "ordem_coleta": oc,
                "status": "erro",
                "mensagem": str(e),
            })

    return {
        "total": total,
        "concluidos": concluidos,
        "erros": erros,
        "pendentes_pdf": pendentes_pdf,
        "resultados": resultados,
    }
