import requests
from datetime import datetime, timedelta
from typing import Any


class SinirApiError(Exception):
    pass


class SinirApi:
    def __init__(self, base_url: str, cpf_cnpj: str, senha: str, unidade: str):
        self.base_url = base_url.rstrip("/")
        self.cpf_cnpj = "".join(filter(str.isdigit, cpf_cnpj or ""))
        self.senha = senha
        self.unidade = str(unidade)
        self.token = None
        self.token_expira_em = None

    def autenticar(self) -> str:
        url = f"{self.base_url}/autenticar"

        payload = {
            "cpfCnpj": self.cpf_cnpj,
            "senha": self.senha,
            "unidade": self.unidade,
        }

        resp = requests.post(url, json=payload, timeout=60)

        if resp.status_code not in (200, 201):
            raise SinirApiError(f"Erro HTTP {resp.status_code}: {resp.text}")

        try:
            data = resp.json()
        except Exception:
            raise SinirApiError(f"Resposta não é JSON válido: {resp.text}")

        if not isinstance(data, dict):
            raise SinirApiError(f"Resposta inesperada na autenticação: {data}")

        if data.get("erro") is True:
            raise SinirApiError(data.get("mensagem") or str(data))

        objeto = (
            data.get("objeto")
            or data.get("objetoResposta")
            or data.get("object")
            or data.get("data")
            or data.get("token")
        )

        expira_em = 3600

        if isinstance(objeto, str):
            token = objeto
        elif isinstance(objeto, dict):
            token = (
                objeto.get("token")
                or objeto.get("access_token")
                or objeto.get("bearerToken")
                or objeto.get("jwt")
            )
            expira_em = (
                objeto.get("expiraEm")
                or objeto.get("expires_in")
                or objeto.get("expiresIn")
                or 3600
            )
        else:
            token = (
                data.get("token")
                or data.get("access_token")
                or data.get("bearerToken")
                or data.get("jwt")
            )
            expira_em = (
                data.get("expiraEm")
                or data.get("expires_in")
                or data.get("expiresIn")
                or 3600
            )

        if not token:
            raise SinirApiError(f"Token não encontrado na resposta: {data}")

        token = str(token).strip()
        if token.lower().startswith("bearer "):
            token = token.split(" ", 1)[1].strip()

        try:
            segundos = int(expira_em)
        except Exception:
            segundos = 3600

        self.token = token
        self.token_expira_em = datetime.now() + timedelta(seconds=max(segundos - 60, 60))

        return token

    def _headers(self) -> dict[str, str]:
        if not self.token or not self.token_expira_em or datetime.now() >= self.token_expira_em:
            self.autenticar()

        return {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    def get(self, endpoint: str) -> Any:
        url = f"{self.base_url}/{endpoint.lstrip('/')}"
        resp = requests.get(url, headers=self._headers(), timeout=60)

        if resp.status_code not in (200, 201):
            raise SinirApiError(f"Erro HTTP {resp.status_code}: {resp.text}")

        return resp.json()

    def post(self, endpoint: str, payload: Any | None = None) -> Any:
        url = f"{self.base_url}/{endpoint.lstrip('/')}"
        resp = requests.post(url, json=payload, headers=self._headers(), timeout=120)

        if resp.status_code not in (200, 201):
            raise SinirApiError(f"Erro HTTP {resp.status_code}: {resp.text}")

        return resp.json()

    def retorna_lista_unidade(self):
        return self.get("/retornaListaUnidade")

    def retorna_lista_estado_fisico(self):
        return self.get("/retornaListaEstadoFisico")

    def retorna_lista_classe(self):
        return self.get("/retornaListaClasse")

    def retorna_lista_acondicionamento(self):
        return self.get("/retornaListaAcondicionamento")

    def retorna_lista_tratamento(self):
        return self.get("/retornaListaTratamento")

    def retorna_lista_residuo(self):
        return self.get("/retornaListaResiduo")

    def salvar_manifesto_lote(self, lista_manifesto: list[dict]):
        return self.post("/salvarManifestoLote", lista_manifesto)

    def download_manifesto(self, numero_mtr: str) -> bytes:
        url = f"{self.base_url}/downloadManifesto/{str(numero_mtr).strip()}"
        headers = self._headers()
        headers["Accept"] = "application/pdf"
        resp = requests.post(url, headers=headers, timeout=180)

        if resp.status_code not in (200, 201):
            raise SinirApiError(f"Erro HTTP {resp.status_code}: {resp.text}")

        content_type = (resp.headers.get("Content-Type") or "").lower()
        if "json" in content_type:
            try:
                raise SinirApiError(f"API retornou JSON no download do PDF: {resp.json()}")
            except ValueError:
                raise SinirApiError(f"API retornou JSON no download do PDF: {resp.text}")

        return resp.content
