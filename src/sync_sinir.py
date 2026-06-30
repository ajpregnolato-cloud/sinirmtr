from src.api_sinir import SinirApi
from src.database import (
    salvar_lista_sinir,
    salvar_residuos_api,
    contar_registros,
)


def extrair_lista(resposta):
    if isinstance(resposta, list):
        return resposta

    if isinstance(resposta, dict):
        for chave in ("objetoResposta", "objeto", "data", "lista", "content"):
            valor = resposta.get(chave)
            if isinstance(valor, list):
                return valor

    return []


class SinirSyncService:
    def __init__(self, api: SinirApi, log_callback=None):
        self.api = api
        self.log = log_callback or (lambda msg: None)

    def sincronizar_unidades_medida(self):
        self.log("Sincronizando unidades de medida...")
        dados = extrair_lista(self.api.retorna_lista_unidade())
        salvar_lista_sinir(
            "sinir_unidades_medida",
            dados,
            campo_codigo="uniCodigo",
            campo_descricao="uniDescricao",
        )
        total = contar_registros("sinir_unidades_medida")
        self.log(f"Unidades de medida sincronizadas: {total}")

    def sincronizar_estados_fisicos(self):
        self.log("Sincronizando estados físicos...")
        dados = extrair_lista(self.api.retorna_lista_estado_fisico())
        salvar_lista_sinir(
            "sinir_estados_fisicos",
            dados,
            campo_codigo="tieCodigo",
            campo_descricao="tieDescricao",
        )
        total = contar_registros("sinir_estados_fisicos")
        self.log(f"Estados físicos sincronizados: {total}")

    def sincronizar_classes(self):
        self.log("Sincronizando classes...")
        dados = extrair_lista(self.api.retorna_lista_classe())
        salvar_lista_sinir(
            "sinir_classes",
            dados,
            campo_codigo="claCodigo",
            campo_descricao="claDescricao",
        )
        total = contar_registros("sinir_classes")
        self.log(f"Classes sincronizadas: {total}")

    def sincronizar_acondicionamentos(self):
        self.log("Sincronizando acondicionamentos...")
        dados = extrair_lista(self.api.retorna_lista_acondicionamento())
        salvar_lista_sinir(
            "sinir_acondicionamentos",
            dados,
            campo_codigo="tiaCodigo",
            campo_descricao="tiaDescricao",
        )
        total = contar_registros("sinir_acondicionamentos")
        self.log(f"Acondicionamentos sincronizados: {total}")

    def sincronizar_tratamentos(self):
        self.log("Sincronizando tratamentos...")
        dados = extrair_lista(self.api.retorna_lista_tratamento())
        salvar_lista_sinir(
            "sinir_tratamentos",
            dados,
            campo_codigo="traCodigo",
            campo_descricao="traDescricao",
        )
        total = contar_registros("sinir_tratamentos")
        self.log(f"Tratamentos sincronizados: {total}")

    def sincronizar_residuos(self):
        self.log("Sincronizando resíduos...")
        dados = extrair_lista(self.api.retorna_lista_residuo())
        salvar_residuos_api(dados)
        total = contar_registros("sinir_residuos_api")
        self.log(f"Resíduos sincronizados: {total}")

    def sincronizar_tudo(self):
        self.sincronizar_unidades_medida()
        self.sincronizar_estados_fisicos()
        self.sincronizar_classes()
        self.sincronizar_acondicionamentos()
        self.sincronizar_tratamentos()
        self.sincronizar_residuos()
        self.log("Sincronização concluída.")