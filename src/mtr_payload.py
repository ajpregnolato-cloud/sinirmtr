from datetime import datetime


class MtrPayloadError(Exception):
    pass


def data_para_timestamp_ms(data_str: str) -> int:
    try:
        dt = datetime.strptime(str(data_str).strip(), "%d/%m/%Y")
        return int(dt.timestamp() * 1000)
    except Exception:
        raise MtrPayloadError("Data de expedição inválida. Use dd/mm/aaaa.")


def _limpar_numero(valor) -> str:
    return "".join(filter(str.isdigit, str(valor or "")))


def montar_residuo_payload(residuo: dict) -> dict:
    obrigatorios = [
        "resCodigoIbama",
        "marQuantidade",
        "uniCodigo",
        "tieCodigo",
        "claCodigo",
        "tiaCodigo",
        "traCodigo",
    ]

    for campo in obrigatorios:
        if residuo.get(campo) in (None, ""):
            raise MtrPayloadError(f"Campo obrigatório ausente no resíduo: {campo}")

    try:
        quantidade = float(str(residuo["marQuantidade"]).replace(",", "."))
    except Exception:
        raise MtrPayloadError("Quantidade do resíduo inválida.")

    payload = {
        "resCodigoIbama": str(residuo["resCodigoIbama"]).strip(),
        "marQuantidade": quantidade,
        "uniCodigo": int(residuo["uniCodigo"]),
        "tieCodigo": int(residuo["tieCodigo"]),
        "claCodigo": int(residuo["claCodigo"]),
        "tiaCodigo": int(residuo["tiaCodigo"]),
        "traCodigo": int(residuo["traCodigo"]),
    }

    # greCodigo é o código do Grupo de EmbalagemEntity do SINIR.
    # Deve ser enviado quando aplicável a resíduo Classe I/perigoso.
    valor_gre = residuo.get("greCodigo")
    if valor_gre not in (None, "", 0, "0"):
        payload["greCodigo"] = int(valor_gre)

    # Campos internos que podem vir do catálogo do SINIR.
    # Enviamos somente quando existirem para não poluir o payload.
    for campo_int in ["resCodigo", "codigoGerado"]:
        valor_int = residuo.get(campo_int)
        if valor_int not in (None, "", 0, "0"):
            payload[campo_int] = int(valor_int)

    opcionais_texto = [
        "marDescricaoInterna",
        "marCodigoInterno",
        "marNumeroONU",
        "marClasseRisco",
        "marNomeEmbarque",
        "marGrupoEmbalagem",
    ]

    for campo in opcionais_texto:
        valor = str(residuo.get(campo, "") or "").strip()
        if valor:
            payload[campo] = valor

    return payload


def montar_manifesto_payload(
    gerador: dict,
    transportador: dict,
    destinador: dict,
    residuos: list[dict],
    ordem_coleta: str,
    nome_responsavel: str,
    data_expedicao: str,
    nome_motorista: str = "",
    placa_veiculo: str = "",
    observacoes_extra: str = "",
    tipo_manifesto: int = 0,
) -> dict:
    if not residuos:
        raise MtrPayloadError("Informe ao menos um resíduo para o manifesto.")

    oc = _limpar_numero(ordem_coleta)
    if not oc:
        raise MtrPayloadError("Ordem de Coleta inválida. Use apenas números.")

    if not str(nome_responsavel or "").strip():
        raise MtrPayloadError("Nome do responsável é obrigatório.")

    manifesto = {
        "possuiArmazenamentoTemporario": False,
        "nomeResponsavel": str(nome_responsavel).strip(),
        "gerador": {
            "cpfCnpj": _limpar_numero(gerador.get("cnpj")),
            "unidade": int(gerador["unidade"]),
        },
        "transportador": {
            "cpfCnpj": _limpar_numero(transportador.get("cnpj")),
            "unidade": int(transportador["unidade"]),
        },
        "destinador": {
            "cpfCnpj": _limpar_numero(destinador.get("cnpj")),
            "unidade": int(destinador["unidade"]),
        },
        "dataExpedicao": data_para_timestamp_ms(data_expedicao),
        "observacoes": oc,
        "tipoManifesto": int(tipo_manifesto),
        "listaManifestoResiduos": [montar_residuo_payload(r) for r in residuos],
    }

    motorista = str(nome_motorista or "").strip()
    if motorista:
        manifesto["nomeMotorista"] = motorista

    placa = str(placa_veiculo or "").strip().upper()
    if placa:
        manifesto["placaVeiculo"] = placa

    return manifesto


def montar_lote_payload(
    registros: list[dict],
    transportador: dict,
    destinador: dict,
    residuos: list[dict],
    nome_responsavel: str,
    data_expedicao: str,
    nome_motorista: str = "",
    placa_veiculo: str = "",
    observacoes_extra: str = "",
) -> list[dict]:
    payloads = []

    for r in registros:
        if not r.get("valido"):
            continue

        gerador = {
            "cnpj": r["cnpj"],
            "unidade": r["unidade_sinir"],
        }

        payloads.append(
            montar_manifesto_payload(
                gerador=gerador,
                transportador=transportador,
                destinador=destinador,
                residuos=residuos,
                ordem_coleta=r["ordem_coleta"],
                nome_responsavel=nome_responsavel,
                data_expedicao=data_expedicao,
                nome_motorista=nome_motorista,
                placa_veiculo=placa_veiculo,
                observacoes_extra=observacoes_extra,
            )
        )

    if not payloads:
        raise MtrPayloadError("Nenhum manifesto válido para emissão.")

    return payloads
